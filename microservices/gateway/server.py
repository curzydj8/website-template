#!/usr/bin/env python3
"""gateway — 微服务网关骨架（零依赖，标准库）。

路由（原样转发路径）:
  /api/auth/*      -> AUTH_URL（默认 http://127.0.0.1:9001）
  /api/catalog/*   -> CATALOG_URL（默认 http://127.0.0.1:9002）
  /api/analytics/* -> ANALYTICS_URL（默认 http://127.0.0.1:9003）
  /health          -> 聚合各服务 /api/health，任一不通如实标 down（不假装全绿）
  /                -> 网关信息
环境变量: PORT（默认 9000，0=随机） HOST AUTH_URL CATALOG_URL ANALYTICS_URL
下游不可达返回 502 + 明确原因，不吞错。
"""
import json
import os
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

SERVICES = {
    "/api/auth": ("auth", os.environ.get("AUTH_URL", "http://127.0.0.1:9001")),
    "/api/catalog": ("catalog",
                     os.environ.get("CATALOG_URL", "http://127.0.0.1:9002")),
    "/api/analytics": ("analytics",
                       os.environ.get("ANALYTICS_URL", "http://127.0.0.1:9003")),
}
MAX_BODY = 256 * 1024


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def send_json(self, status, obj):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _route(self, path):
        for prefix, (name, base) in SERVICES.items():
            if path == prefix or path.startswith(prefix + "/"):
                return name, base
        return None, None

    def _proxy(self, method):
        parsed = urlparse(self.path)
        name, base = self._route(parsed.path)
        if base is None:
            if parsed.path in ("/", "/health"):
                return self._health() if parsed.path == "/health" else \
                    self.send_json(200, {"ok": True, "service": "gateway",
                                         "routes": list(SERVICES)})
            return self.send_json(404, {"ok": False, "error": "no route",
                                        "routes": list(SERVICES)})
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            return self.send_json(413, {"ok": False, "error": "请求体过大"})
        body = self.rfile.read(length) if length else None
        url = base.rstrip("/") + self.path
        req = urllib.request.Request(url, data=body, method=method)
        for h in ("Content-Type", "Authorization", "Cookie", "X-Admin-Token"):
            if self.headers.get(h):
                req.add_header(h, self.headers[h])
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                data, status = resp.read(), resp.status
                ctype = resp.headers.get("Content-Type",
                                         "application/json; charset=utf-8")
                cookie = resp.headers.get("Set-Cookie")
        except urllib.error.HTTPError as e:  # 下游业务错误原样透传
            data, status = e.read(), e.code
            ctype = e.headers.get("Content-Type",
                                  "application/json; charset=utf-8")
            cookie = e.headers.get("Set-Cookie")
        except Exception as e:  # 下游不可达：502 + 原因
            return self.send_json(502, {
                "ok": False, "service": name,
                "error": f"下游 {name} 不可达: {type(e).__name__}: {e}"})
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(data)

    def _health(self):
        results, all_ok = {}, True
        for prefix, (name, base) in SERVICES.items():
            try:
                with urllib.request.urlopen(base.rstrip("/") + "/api/health",
                                            timeout=3) as resp:
                    results[name] = json.loads(resp.read())
                    all_ok = all_ok and results[name].get("ok", False)
            except Exception as e:
                results[name] = {"ok": False,
                                 "error": f"{type(e).__name__}: {e}"}
                all_ok = False
        self.send_json(200 if all_ok else 503,
                       {"ok": all_ok, "service": "gateway",
                        "services": results})

    def do_GET(self):
        self._proxy("GET")

    def do_POST(self):
        self._proxy("POST")

    def do_PUT(self):
        self._proxy("PUT")

    def do_DELETE(self):
        self._proxy("DELETE")


def main():
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "9000"))
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"gateway listening on http://{host}:{server.server_address[1]}",
          flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
