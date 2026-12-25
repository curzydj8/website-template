"""可选 OAuth2 登录模块(阶段3)。零第三方依赖, 配置全走环境变量。

默认关闭: 未配置任何 provider 时 oauth_status() 报 disabled, 密码登录照常,
本模块不假装可用、不发起任何网络请求。配置后为「可选」; 再打开
FORCE_OAUTH=1 则为「强制」: 密码登录应被 server 拒绝, 只走 OAuth。

Provider 配置(每个 provider 一组, 名字大写拼进变量名):
  OAUTH_GITHUB_CLIENT_ID / OAUTH_GITHUB_CLIENT_SECRET   GitHub
  OAUTH_GOOGLE_CLIENT_ID / OAUTH_GOOGLE_CLIENT_SECRET   Google
  OAUTH_<NAME>_CLIENT_ID / OAUTH_<NAME>_CLIENT_SECRET   任意通用 provider
  OAUTH_<NAME>_AUTHORIZE_URL / _TOKEN_URL / _USERINFO_URL  覆盖端点(通用
      provider 必填这三项; github/google 有内置默认值)
  OAUTH_<NAME>_SCOPE        覆盖默认 scope
  OAUTH_<NAME>_REDIRECT_URI 覆盖回调地址(默认 <OAUTH_REDIRECT_BASE>/auth/<name>/callback)
  OAUTH_REDIRECT_BASE       站点对外地址, 如 https://example.com(无尾斜杠)
  OAUTH_STATE_SECRET        state 签名密钥(可选; 不设则 state 只做随机串比对,
                            须由 server 存 session/cookie 后回比)
  FORCE_OAUTH=1             强制 OAuth(别名 OAUTH_FORCE=1); 强制但未配置任何
                            provider 时 login_gate_decision 返回 deny_unconfigured,
                            fail-closed 并明说配置错误, 不放行密码登录假装没事

流程(server 侧接线见 docs/OAUTH.md):
  begin_flow() -> 跳 authorize_url, 同时把 state + code_verifier 存 HttpOnly
  cookie/session -> 回调 verify_state() -> exchange_code() -> fetch_userinfo()
  -> 用 (provider, subject) 找/建本地用户并签发本站 session。
client_secret / access_token 只在内存与请求里出现, 永不落库/写日志/回接口。
"""
import base64
import hashlib
import hmac
import json
import os
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request

# 内置 provider 端点; 通用 provider 靠 OAUTH_<NAME>_*_URL 注入, 代码不写死厂商。
_BUILTIN = {
    "github": {
        "authorize_url": "https://github.com/login/oauth/authorize",
        "token_url": "https://github.com/login/oauth/access_token",
        "userinfo_url": "https://api.github.com/user",
        "scope": "read:user user:email",
    },
    "google": {
        "authorize_url": "https://accounts.google.com/o/oauth2/v2/auth",
        "token_url": "https://oauth2.googleapis.com/token",
        "userinfo_url": "https://openidconnect.googleapis.com/v1/userinfo",
        "scope": "openid email profile",
    },
}
# 扫描 env 时识别的 provider 名; 其余通用名用 OAUTH_PROVIDERS=foo,bar 声明。
_KNOWN = tuple(_BUILTIN)


class OAuthError(Exception):
    """OAuth 流程失败。消息不含 secret/code/token, 可安全回给前端/日志。"""


class OAuthNotConfigured(OAuthError):
    """provider 未配置或配置不全。调用方应据此禁用入口, 而不是假装登录成功。"""


class Provider:
    __slots__ = ("name", "client_id", "client_secret", "authorize_url",
                 "token_url", "userinfo_url", "scope", "redirect_uri")

    def __init__(self, name, client_id, client_secret, authorize_url,
                 token_url, userinfo_url, scope, redirect_uri=""):
        self.name = name
        self.client_id = client_id
        self.client_secret = client_secret
        self.authorize_url = authorize_url
        self.token_url = token_url
        self.userinfo_url = userinfo_url
        self.scope = scope
        self.redirect_uri = redirect_uri

    def public_dict(self):
        """给前端/状态接口看的形态: 只报名字与 scope, 不含 id/secret。"""
        return {"name": self.name, "scope": self.scope}


def _env(env):
    return os.environ if env is None else env


def _provider_names(env):
    names = list(_KNOWN)
    for extra in (env.get("OAUTH_PROVIDERS") or "").split(","):
        extra = extra.strip().lower()
        if extra and extra not in names:
            names.append(extra)
    return names


def get_provider(name, env=None):
    """按 env 组装一个 provider; 未配置/不全抛 OAuthNotConfigured 并列缺项。"""
    env = _env(env)
    name = (name or "").strip().lower()
    if not name:
        raise OAuthNotConfigured("provider name is empty")
    prefix = "OAUTH_" + name.upper().replace("-", "_") + "_"
    builtin = _BUILTIN.get(name, {})
    fields = {
        "client_id": env.get(prefix + "CLIENT_ID", ""),
        "client_secret": env.get(prefix + "CLIENT_SECRET", ""),
        "authorize_url": env.get(prefix + "AUTHORIZE_URL") or builtin.get("authorize_url", ""),
        "token_url": env.get(prefix + "TOKEN_URL") or builtin.get("token_url", ""),
        "userinfo_url": env.get(prefix + "USERINFO_URL") or builtin.get("userinfo_url", ""),
        "scope": env.get(prefix + "SCOPE") or builtin.get("scope", "openid email profile"),
    }
    missing = [k for k in ("client_id", "client_secret", "authorize_url",
                           "token_url", "userinfo_url") if not fields[k]]
    if missing:
        raise OAuthNotConfigured(
            "oauth provider %r not configured (missing: %s)" % (name, ", ".join(missing)))
    redirect_uri = env.get(prefix + "REDIRECT_URI") or ""
    if not redirect_uri and env.get("OAUTH_REDIRECT_BASE"):
        redirect_uri = env["OAUTH_REDIRECT_BASE"].rstrip("/") + "/auth/" + name + "/callback"
    return Provider(name, redirect_uri=redirect_uri, **fields)


def configured_providers(env=None):
    """所有配置完整的 provider 列表(未配置的直接跳过, 不抛错)。"""
    env = _env(env)
    out = []
    for name in _provider_names(env):
        try:
            out.append(get_provider(name, env))
        except OAuthNotConfigured:
            continue
    return out


def force_oauth_enabled(env=None):
    env = _env(env)
    return env.get("FORCE_OAUTH") == "1" or env.get("OAUTH_FORCE") == "1"


def oauth_status(env=None):
    """状态汇总(不含任何密钥): mode = disabled | optional | forced |
    forced-unconfigured(强制开关开了但没配 provider, 属配置错误)。"""
    env = _env(env)
    providers = configured_providers(env)
    forced = force_oauth_enabled(env)
    if providers:
        mode = "forced" if forced else "optional"
    else:
        mode = "forced-unconfigured" if forced else "disabled"
    return {"enabled": bool(providers), "forced": forced, "mode": mode,
            "providers": [p.public_dict() for p in providers]}


def password_login_allowed(env=None):
    """强制 OAuth 时密码登录不放行; 其余情况(含未配置)照常, 不破坏零依赖默认。"""
    return not force_oauth_enabled(env)


def login_gate_decision(env=None, authenticated=False):
    """登录闸门决策, server 在受保护路由/登录页据此分流:
    allow(已登录或无需强制) | redirect_oauth(强制且有 provider, 跳 OAuth) |
    deny_unconfigured(强制但无 provider: fail-closed, 页面应明说配置错误)。"""
    if authenticated:
        return {"action": "allow", "reason": "authenticated"}
    status = oauth_status(env)
    if status["mode"] == "forced":
        return {"action": "redirect_oauth", "reason": "force_oauth",
                "providers": [p["name"] for p in status["providers"]]}
    if status["mode"] == "forced-unconfigured":
        return {"action": "deny_unconfigured", "reason": "force_oauth_without_provider"}
    return {"action": "allow", "reason": status["mode"]}


# ---- PKCE + state ----

def generate_code_verifier():
    return secrets.token_urlsafe(64)  # 86 字符, 在 RFC7636 的 43-128 内


def code_challenge(verifier):
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def generate_state():
    return secrets.token_urlsafe(32)


def verify_state(expected, provided):
    """常量时间比对; 任一为空都判失败(防空 state 绕过)。"""
    if not expected or not provided:
        return False
    return hmac.compare_digest(str(expected), str(provided))


def safe_next_path(path, default="/"):
    """只放行站内相对路径, 防开放重定向(//evil.com、https://、反斜杠)。"""
    if not path or not isinstance(path, str):
        return default
    if not path.startswith("/") or path.startswith("//") or "\\" in path:
        return default
    return path


def sign_state(provider, next_path="/", env=None, ttl=600, now=None):
    """可选的无状态 state: HMAC 签名 payload(provider/next/exp/nonce)。
    需 OAUTH_STATE_SECRET; 没设则抛 OAuthNotConfigured, 改用随机 state+服务端存。
    注意 code_verifier 不能放进 state(会暴露给浏览器), 仍须 server 侧保存。"""
    env = _env(env)
    secret = env.get("OAUTH_STATE_SECRET") or ""
    if not secret:
        raise OAuthNotConfigured("OAUTH_STATE_SECRET not set")
    payload = {"p": provider, "n": safe_next_path(next_path),
               "exp": int(now if now is not None else time.time()) + int(ttl),
               "nonce": generate_state()}
    raw = base64.urlsafe_b64encode(
        json.dumps(payload, separators=(",", ":")).encode()).rstrip(b"=").decode()
    sig = hmac.new(secret.encode(), raw.encode(), hashlib.sha256).hexdigest()
    return raw + "." + sig


def verify_signed_state(state, env=None, now=None):
    """验签+过期; 成功返回 payload dict, 失败返回 None(不抛错给回调路由)。"""
    env = _env(env)
    secret = env.get("OAUTH_STATE_SECRET") or ""
    if not secret or not state or "." not in state:
        return None
    raw, _, sig = state.rpartition(".")
    expected = hmac.new(secret.encode(), raw.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, sig):
        return None
    try:
        payload = json.loads(base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)))
    except Exception:
        return None
    if int(payload.get("exp", 0)) < int(now if now is not None else time.time()):
        return None
    payload["n"] = safe_next_path(payload.get("n"))
    return payload


# ---- 授权码流程 ----

def authorize_url(provider, redirect_uri="", state="", verifier="", scope=None,
                  extra_params=None):
    """拼授权跳转 URL(response_type=code + PKCE S256)。"""
    redirect_uri = redirect_uri or provider.redirect_uri
    if not redirect_uri:
        raise OAuthNotConfigured(
            "redirect_uri missing: set OAUTH_REDIRECT_BASE or OAUTH_%s_REDIRECT_URI"
            % provider.name.upper())
    params = {
        "response_type": "code",
        "client_id": provider.client_id,
        "redirect_uri": redirect_uri,
        "scope": scope or provider.scope,
        "state": state or generate_state(),
    }
    if verifier:
        params["code_challenge"] = code_challenge(verifier)
        params["code_challenge_method"] = "S256"
    if extra_params:
        params.update({k: v for k, v in extra_params.items() if v is not None})
    sep = "&" if "?" in provider.authorize_url else "?"
    return provider.authorize_url + sep + urllib.parse.urlencode(params)


def begin_flow(provider, redirect_uri="", next_path="/", env=None):
    """一步生成跳转所需全部材料。server 须把 state 与 code_verifier 存入
    HttpOnly cookie/session, 回调时取出比对/交换; next_path 已做安全过滤。"""
    verifier = generate_code_verifier()
    env = _env(env)
    if env.get("OAUTH_STATE_SECRET"):
        state = sign_state(provider.name, next_path, env)
    else:
        state = generate_state()
    url = authorize_url(provider, redirect_uri=redirect_uri, state=state, verifier=verifier)
    return {"authorize_url": url, "state": state, "code_verifier": verifier,
            "next_path": safe_next_path(next_path), "provider": provider.name}


def _default_opener(request, timeout):
    return urllib.request.urlopen(request, timeout=timeout)


def _read_json_or_form(resp):
    body = resp.read()
    if isinstance(body, bytes):
        body = body.decode("utf-8", "replace")
    body = body.strip()
    if not body:
        return {}
    try:
        data = json.loads(body)
        return data if isinstance(data, dict) else {"value": data}
    except ValueError:
        # GitHub 等在未带 Accept: application/json 时回 form 编码
        return {k: v[0] for k, v in urllib.parse.parse_qs(body).items()}


def _http(opener, request, timeout, what):
    try:
        resp = opener(request, timeout)
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            data = _read_json_or_form(e)
            detail = str(data.get("error_description") or data.get("error") or "")
        except Exception:
            pass
        raise OAuthError("%s failed: HTTP %s %s" % (what, e.code, detail[:200])) from None
    except Exception as e:  # 网络层失败: 只报类型, 不带 URL 里的参数
        raise OAuthError("%s failed: %s" % (what, type(e).__name__)) from None
    data = _read_json_or_form(resp)
    if data.get("error"):
        raise OAuthError("%s failed: %s" % (
            what, str(data.get("error_description") or data["error"])[:200]))
    return data


def exchange_code(provider, code, redirect_uri="", code_verifier="",
                  opener=None, timeout=15):
    """授权码换 token(urllib POST form)。opener 可注入以便 mock 测试:
    opener(request, timeout) -> 有 read() 的响应对象。
    返回归一化 dict, 不含 client_secret/code。"""
    if not code:
        raise OAuthError("exchange_code: empty code")
    redirect_uri = redirect_uri or provider.redirect_uri
    form = {
        "grant_type": "authorization_code",
        "code": code,
        "client_id": provider.client_id,
        "client_secret": provider.client_secret,
    }
    if redirect_uri:
        form["redirect_uri"] = redirect_uri
    if code_verifier:
        form["code_verifier"] = code_verifier
    request = urllib.request.Request(
        provider.token_url,
        data=urllib.parse.urlencode(form).encode(),
        headers={"Accept": "application/json",
                 "Content-Type": "application/x-www-form-urlencoded",
                 "User-Agent": "website-template-oauth"},
        method="POST")
    data = _http(opener or _default_opener, request, timeout, "token exchange")
    if not data.get("access_token"):
        raise OAuthError("token exchange failed: no access_token in response")
    return {
        "access_token": data["access_token"],
        "token_type": data.get("token_type", "Bearer"),
        "scope": data.get("scope", ""),
        "expires_in": data.get("expires_in"),
        "refresh_token": data.get("refresh_token"),
        "id_token": data.get("id_token"),
    }


def fetch_userinfo(provider, access_token, opener=None, timeout=15):
    """Bearer 拉 userinfo 并归一化身份。subject 是建本地账号的稳定键
    (GitHub id / Google sub); email 可能为 None(GitHub 未公开邮箱时),
    调用方不得拿空 email 建号, 应提示用户或再查 provider 的 emails 接口。"""
    if not access_token:
        raise OAuthError("fetch_userinfo: empty access_token")
    request = urllib.request.Request(
        provider.userinfo_url,
        headers={"Accept": "application/json",
                 "Authorization": "Bearer " + access_token,
                 "User-Agent": "website-template-oauth"},
        method="GET")
    data = _http(opener or _default_opener, request, timeout, "userinfo")
    subject = data.get("sub") or data.get("id")
    if subject is None:
        raise OAuthError("userinfo failed: no subject (sub/id) in response")
    return {
        "provider": provider.name,
        "subject": str(subject),
        "email": data.get("email"),
        "email_verified": bool(data.get("email_verified")) if "email_verified" in data else None,
        "name": data.get("name") or data.get("login"),
        "login": data.get("login"),
        "avatar_url": data.get("avatar_url") or data.get("picture"),
    }
