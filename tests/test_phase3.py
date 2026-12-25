"""阶段3: app/oauth.py 逻辑 mock 测试 + scripts/build_pages.py 构建校验。

全程不打真实网络: token/userinfo 用注入的 mock opener; 构建写临时目录,
不碰仓库 dist/ 与 DB。运行: python3 -m unittest tests.test_phase3 -v
"""
import io
import json
import os
import sys
import tempfile
import unittest
import urllib.error
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import oauth

GH_ENV = {
    "OAUTH_GITHUB_CLIENT_ID": "gh-id",
    "OAUTH_GITHUB_CLIENT_SECRET": "gh-secret",
    "OAUTH_REDIRECT_BASE": "https://example.com",
}
GOOGLE_ENV = {
    "OAUTH_GOOGLE_CLIENT_ID": "g-id",
    "OAUTH_GOOGLE_CLIENT_SECRET": "g-secret",
    "OAUTH_REDIRECT_BASE": "https://example.com/",
}


class FakeResponse:
    def __init__(self, payload, form=False):
        if form:
            self._body = urllib.parse.urlencode(payload).encode()
        elif isinstance(payload, (bytes, str)):
            self._body = payload.encode() if isinstance(payload, str) else payload
        else:
            self._body = json.dumps(payload).encode()

    def read(self):
        return self._body


def recording_opener(payload, form=False, capture=None):
    def opener(request, timeout):
        if capture is not None:
            capture["url"] = request.full_url
            capture["method"] = request.get_method()
            capture["headers"] = dict(request.header_items())
            capture["data"] = request.data
            capture["timeout"] = timeout
        return FakeResponse(payload, form=form)
    return opener


class TestConfigAndModes(unittest.TestCase):
    def test_unconfigured_is_disabled_not_fake(self):
        status = oauth.oauth_status({})
        self.assertEqual(status["mode"], "disabled")
        self.assertFalse(status["enabled"])
        self.assertEqual(status["providers"], [])
        self.assertTrue(oauth.password_login_allowed({}))
        self.assertEqual(oauth.login_gate_decision({})["action"], "allow")
        with self.assertRaises(oauth.OAuthNotConfigured):
            oauth.get_provider("github", {})

    def test_partial_config_still_disabled(self):
        env = {"OAUTH_GITHUB_CLIENT_ID": "only-id"}
        self.assertEqual(oauth.oauth_status(env)["mode"], "disabled")
        with self.assertRaises(oauth.OAuthNotConfigured) as ctx:
            oauth.get_provider("github", env)
        self.assertIn("client_secret", str(ctx.exception))

    def test_github_and_google_builtin_endpoints(self):
        gh = oauth.get_provider("github", GH_ENV)
        self.assertEqual(gh.authorize_url, "https://github.com/login/oauth/authorize")
        self.assertEqual(gh.redirect_uri, "https://example.com/auth/github/callback")
        g = oauth.get_provider("google", GOOGLE_ENV)
        self.assertIn("accounts.google.com", g.authorize_url)
        self.assertEqual(g.scope, "openid email profile")
        self.assertEqual(g.redirect_uri, "https://example.com/auth/google/callback")

    def test_generic_provider_via_env(self):
        env = {
            "OAUTH_PROVIDERS": "acme",
            "OAUTH_ACME_CLIENT_ID": "a-id",
            "OAUTH_ACME_CLIENT_SECRET": "a-secret",
            "OAUTH_ACME_AUTHORIZE_URL": "https://idp.example.com/authorize",
            "OAUTH_ACME_TOKEN_URL": "https://idp.example.com/token",
            "OAUTH_ACME_USERINFO_URL": "https://idp.example.com/me",
            "OAUTH_REDIRECT_BASE": "https://example.com",
        }
        status = oauth.oauth_status(env)
        self.assertEqual(status["mode"], "optional")
        self.assertEqual([p["name"] for p in status["providers"]], ["acme"])
        # 状态里绝不出现密钥
        self.assertNotIn("a-secret", json.dumps(status))
        self.assertNotIn("a-id", json.dumps(status))

    def test_generic_provider_missing_endpoints(self):
        env = {"OAUTH_PROVIDERS": "acme", "OAUTH_ACME_CLIENT_ID": "x",
               "OAUTH_ACME_CLIENT_SECRET": "y"}
        with self.assertRaises(oauth.OAuthNotConfigured) as ctx:
            oauth.get_provider("acme", env)
        self.assertIn("authorize_url", str(ctx.exception))

    def test_force_modes(self):
        forced = dict(GH_ENV, FORCE_OAUTH="1")
        self.assertEqual(oauth.oauth_status(forced)["mode"], "forced")
        self.assertFalse(oauth.password_login_allowed(forced))
        decision = oauth.login_gate_decision(forced, authenticated=False)
        self.assertEqual(decision["action"], "redirect_oauth")
        self.assertEqual(decision["providers"], ["github"])
        self.assertEqual(
            oauth.login_gate_decision(forced, authenticated=True)["action"], "allow")
        # 强制但未配置: fail-closed, 不放行
        broken = {"FORCE_OAUTH": "1"}
        self.assertEqual(oauth.oauth_status(broken)["mode"], "forced-unconfigured")
        self.assertEqual(oauth.login_gate_decision(broken)["action"],
                         "deny_unconfigured")
        self.assertFalse(oauth.password_login_allowed(broken))
        # 别名开关
        self.assertTrue(oauth.force_oauth_enabled({"OAUTH_FORCE": "1"}))
        self.assertFalse(oauth.force_oauth_enabled({"FORCE_OAUTH": "0"}))


class TestPkceAndState(unittest.TestCase):
    def test_pkce_rfc7636_vector(self):
        verifier = "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk"
        self.assertEqual(oauth.code_challenge(verifier),
                         "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM")

    def test_verifier_length_and_uniqueness(self):
        vs = {oauth.generate_code_verifier() for _ in range(50)}
        self.assertEqual(len(vs), 50)
        self.assertTrue(all(43 <= len(v) <= 128 for v in vs))

    def test_verify_state(self):
        state = oauth.generate_state()
        self.assertTrue(oauth.verify_state(state, state))
        self.assertFalse(oauth.verify_state(state, state + "x"))
        self.assertFalse(oauth.verify_state("", ""))
        self.assertFalse(oauth.verify_state(state, ""))
        self.assertFalse(oauth.verify_state("", state))

    def test_signed_state_roundtrip_tamper_expiry(self):
        env = {"OAUTH_STATE_SECRET": "test-secret"}
        state = oauth.sign_state("github", "/admin", env, ttl=60, now=1000)
        payload = oauth.verify_signed_state(state, env, now=1030)
        self.assertEqual(payload["p"], "github")
        self.assertEqual(payload["n"], "/admin")
        self.assertIsNone(oauth.verify_signed_state(state, env, now=2000))  # 过期
        self.assertIsNone(oauth.verify_signed_state(state + "x", env, now=1030))
        self.assertIsNone(oauth.verify_signed_state(
            state, {"OAUTH_STATE_SECRET": "other"}, now=1030))
        self.assertIsNone(oauth.verify_signed_state(state, {}, now=1030))
        with self.assertRaises(oauth.OAuthNotConfigured):
            oauth.sign_state("github", "/", {})

    def test_safe_next_path(self):
        self.assertEqual(oauth.safe_next_path("/admin?x=1"), "/admin?x=1")
        for bad in ("https://evil.example.com", "//evil.example.com",
                    "/\\evil", "admin", "", None):
            self.assertEqual(oauth.safe_next_path(bad), "/")


class TestFlow(unittest.TestCase):
    def test_begin_flow_authorize_url(self):
        provider = oauth.get_provider("github", GH_ENV)
        flow = oauth.begin_flow(provider, next_path="/admin", env=GH_ENV)
        parsed = urllib.parse.urlparse(flow["authorize_url"])
        params = dict(urllib.parse.parse_qsl(parsed.query))
        self.assertEqual(params["response_type"], "code")
        self.assertEqual(params["client_id"], "gh-id")
        self.assertEqual(params["redirect_uri"],
                         "https://example.com/auth/github/callback")
        self.assertEqual(params["state"], flow["state"])
        self.assertEqual(params["code_challenge_method"], "S256")
        self.assertEqual(params["code_challenge"],
                         oauth.code_challenge(flow["code_verifier"]))
        self.assertNotIn("gh-secret", flow["authorize_url"])

    def test_authorize_url_without_redirect_uri_raises(self):
        env = {"OAUTH_GITHUB_CLIENT_ID": "i", "OAUTH_GITHUB_CLIENT_SECRET": "s"}
        provider = oauth.get_provider("github", env)
        with self.assertRaises(oauth.OAuthNotConfigured):
            oauth.authorize_url(provider)

    def test_exchange_code_json(self):
        provider = oauth.get_provider("github", GH_ENV)
        capture = {}
        opener = recording_opener(
            {"access_token": "tok-123", "token_type": "bearer",
             "scope": "read:user"}, capture=capture)
        token = oauth.exchange_code(provider, "code-abc",
                                    code_verifier="verifier-xyz", opener=opener)
        self.assertEqual(token["access_token"], "tok-123")
        self.assertEqual(capture["method"], "POST")
        form = dict(urllib.parse.parse_qsl(capture["data"].decode()))
        self.assertEqual(form["grant_type"], "authorization_code")
        self.assertEqual(form["code"], "code-abc")
        self.assertEqual(form["code_verifier"], "verifier-xyz")
        self.assertEqual(form["redirect_uri"],
                         "https://example.com/auth/github/callback")

    def test_exchange_code_form_encoded_response(self):
        provider = oauth.get_provider("github", GH_ENV)
        opener = recording_opener(
            {"access_token": "tok-form", "token_type": "bearer"}, form=True)
        token = oauth.exchange_code(provider, "c", opener=opener)
        self.assertEqual(token["access_token"], "tok-form")

    def test_exchange_code_error_payload(self):
        provider = oauth.get_provider("github", GH_ENV)
        opener = recording_opener(
            {"error": "bad_verification_code",
             "error_description": "The code passed is incorrect or expired."})
        with self.assertRaises(oauth.OAuthError) as ctx:
            oauth.exchange_code(provider, "bad", opener=opener)
        self.assertIn("incorrect or expired", str(ctx.exception))
        self.assertNotIn("gh-secret", str(ctx.exception))

    def test_exchange_code_http_error_and_empty_code(self):
        provider = oauth.get_provider("github", GH_ENV)

        def opener(request, timeout):
            raise urllib.error.HTTPError(
                request.full_url, 401, "Unauthorized", {},
                io.BytesIO(json.dumps({"error": "invalid_client"}).encode()))

        with self.assertRaises(oauth.OAuthError) as ctx:
            oauth.exchange_code(provider, "c", opener=opener)
        self.assertIn("HTTP 401", str(ctx.exception))
        with self.assertRaises(oauth.OAuthError):
            oauth.exchange_code(provider, "", opener=opener)

    def test_fetch_userinfo_github(self):
        provider = oauth.get_provider("github", GH_ENV)
        capture = {}
        opener = recording_opener(
            {"id": 4242, "login": "octo", "name": "Octo Cat",
             "email": None, "avatar_url": "https://example.com/a.png"},
            capture=capture)
        ident = oauth.fetch_userinfo(provider, "tok-123", opener=opener)
        self.assertEqual(ident["provider"], "github")
        self.assertEqual(ident["subject"], "4242")
        self.assertIsNone(ident["email"])  # 未公开邮箱: 如实为 None, 不编造
        headers = {k.lower(): v for k, v in capture["headers"].items()}
        self.assertEqual(headers["authorization"], "Bearer tok-123")

    def test_fetch_userinfo_google(self):
        provider = oauth.get_provider("google", GOOGLE_ENV)
        opener = recording_opener(
            {"sub": "109876543210", "email": "u@example.com",
             "email_verified": True, "name": "U Ser",
             "picture": "https://example.com/p.png"})
        ident = oauth.fetch_userinfo(provider, "tok", opener=opener)
        self.assertEqual(ident["subject"], "109876543210")
        self.assertEqual(ident["email"], "u@example.com")
        self.assertTrue(ident["email_verified"])
        self.assertEqual(ident["avatar_url"], "https://example.com/p.png")

    def test_fetch_userinfo_no_subject(self):
        provider = oauth.get_provider("google", GOOGLE_ENV)
        opener = recording_opener({"email": "u@example.com"})
        with self.assertRaises(oauth.OAuthError):
            oauth.fetch_userinfo(provider, "tok", opener=opener)


class TestBuildPages(unittest.TestCase):
    def test_build_to_temp_and_verify(self):
        sys.path.insert(0, os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
        import build_pages
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "dist")
            manifest = build_pages.build(out, "https://example.com/site")
            self.assertEqual(build_pages.verify(out), [])
            self.assertGreater(manifest["templates"], 0)
            for rel in ("index.html", "dashboard.html", "404.html",
                        "templates/index.html", "docs/index.html",
                        "docs/oauth.html", "sitemap.xml"):
                self.assertTrue(os.path.isfile(os.path.join(out, rel)), rel)
            with open(os.path.join(out, "index.html"), encoding="utf-8") as fh:
                index = fh.read()
            self.assertIn('href="templates/index.html"', index)
            self.assertNotIn('href="/', index)
            with open(os.path.join(out, "sitemap.xml"), encoding="utf-8") as fh:
                self.assertIn("https://example.com/site/templates/", fh.read())


if __name__ == "__main__":
    unittest.main()
