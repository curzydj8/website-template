# 可选 OAuth 登录(阶段3)

`app/oauth.py` 是零第三方依赖的 OAuth2 授权码 + PKCE 模块。
**默认关闭**: 不配置任何环境变量时状态为 `disabled`, 密码登录照常,
不破坏零依赖默认; 配置后为可选登录; 再开 `FORCE_OAUTH=1` 为强制 OAuth。

## 环境变量

| 变量 | 说明 |
|---|---|
| `OAUTH_GITHUB_CLIENT_ID` / `OAUTH_GITHUB_CLIENT_SECRET` | GitHub OAuth App |
| `OAUTH_GOOGLE_CLIENT_ID` / `OAUTH_GOOGLE_CLIENT_SECRET` | Google OAuth 客户端 |
| `OAUTH_<NAME>_CLIENT_ID` / `_CLIENT_SECRET` | 任意通用 provider(名字自定) |
| `OAUTH_PROVIDERS=foo,bar` | 声明通用 provider 名(github/google 无需声明) |
| `OAUTH_<NAME>_AUTHORIZE_URL` / `_TOKEN_URL` / `_USERINFO_URL` | 端点; 通用 provider 必填, github/google 有内置默认, 也可覆盖 |
| `OAUTH_<NAME>_SCOPE` | 覆盖默认 scope(github: `read:user user:email`; google: `openid email profile`) |
| `OAUTH_REDIRECT_BASE` | 站点对外地址, 回调默认为 `<base>/auth/<name>/callback` |
| `OAUTH_<NAME>_REDIRECT_URI` | 单独覆盖某 provider 的回调地址 |
| `OAUTH_STATE_SECRET` | 可选: 开启 HMAC 签名 state(无状态校验); 不设则用随机 state + 服务端保存比对 |
| `FORCE_OAUTH=1` | 强制 OAuth(别名 `OAUTH_FORCE=1`) |

密钥只从环境变量读, 永不落库、写日志、回接口; `oauth_status()` 只报
provider 名与 scope。provider 处登记的回调地址必须与
`<OAUTH_REDIRECT_BASE>/auth/<name>/callback` 完全一致。

## 三种模式

- `disabled`(未配置): 入口不出现, 密码登录照常。本模块不假装可用。
- `optional`(已配置): OAuth 与密码登录并存。
- `forced`(`FORCE_OAUTH=1` 且已配置): `password_login_allowed()` 为假,
  server 应拒绝密码登录; 未登录访问受保护页时 `login_gate_decision()`
  返回 `redirect_oauth`。
- `forced-unconfigured`(强制开关开了但没配 provider): 配置错误。
  `login_gate_decision()` 返回 `deny_unconfigured` fail-closed,
  页面应明说配置错误, 不要悄悄放行密码登录。**先配好 provider 再开强制。**

## 流程(server 接线时)

1. `GET /auth/<provider>` 调 `begin_flow(provider, next_path=...)`,
   把返回的 `state` 与 `code_verifier` 存 HttpOnly cookie/session,
   302 跳 `authorize_url`。
2. `GET /auth/<provider>/callback?code&state`: 先 `verify_state()`
   (或 `verify_signed_state()`)校验 state, 失败直接拒绝;
   再 `exchange_code()` 换 token, `fetch_userinfo()` 取身份。
3. 用 `(provider, subject)` 查本地账号: 已绑定则签发本站 session;
   未绑定则建号(需新增绑定表, 见缺口)或走绑定流程。
4. `next_path` 已过 `safe_next_path()` 过滤, 只放行站内相对路径。

`exchange_code` / `fetch_userinfo` 的 `opener` 参数可注入,
测试里用 mock, 不打真实网络(`tests/test_phase3.py`)。

## 已知缺口

- server.py 路由尚未接线(本阶段只交模块 + 文档, 路由清单见阶段报告)。
- 无账号绑定表: 需新增 `oauth_identities(provider, subject, user_id, ...)`
  及迁移; email 可能为空(GitHub 未公开邮箱), 不能拿空 email 建号,
  需再查 GitHub `/user/emails` 或让用户补填。
- 不做 refresh token 续期与登出联动(revoke): 本站 session 独立,
  provider token 用完即弃, 不落库。
- Google id_token 未做签名校验: 当前只用 userinfo 接口结果,
  若改用 id_token 必须先验签(JWKS)。
