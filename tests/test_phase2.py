"""阶段2测试：82 套后端生成器 + ORM/PG/Redis 可选层 + 微服务骨架。

运行: python3 -m unittest tests.test_phase2 -v
抽测启动 3 套不同行业后端（电商/餐厅/博客）与 4 个微服务，均用
PORT=0 随机端口 + 临时 DB_PATH，不污染仓库数据。
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def http(method, url, data=None, headers=None):
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(url, data=body, method=method)
    req.add_header("Content-Type", "application/json")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


class ServerProc:
    """启动子进程服务，从启动行解析实际端口，退出时终止。"""

    def __init__(self, script, env_extra=None):
        self.tmp = tempfile.mkdtemp(prefix="phase2-")
        env = dict(os.environ, PORT="0", HOST="127.0.0.1",
                   DB_PATH=os.path.join(self.tmp, "test.db"),
                   ADMIN_TOKEN="test-token")
        env.update(env_extra or {})
        self.proc = subprocess.Popen(
            [sys.executable, script], env=env,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        line = self.proc.stdout.readline()
        m = re.search(r"http://127\.0\.0\.1:(\d+)", line)
        if not m:
            self.stop()
            raise RuntimeError(f"服务启动失败 {script}: {line}")
        self.base = f"http://127.0.0.1:{m.group(1)}"
        for _ in range(50):  # 等健康接口就绪
            try:
                status, _ = http("GET", self.base + "/api/health")
                if status == 200:
                    break
            except Exception:
                time.sleep(0.1)

    def stop(self):
        self.proc.terminate()
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
        if self.proc.stdout:
            self.proc.stdout.close()


# --------------------------------------------------------------------- ORM
class TestORM(unittest.TestCase):
    def setUp(self):
        from app.orm import (BoolField, CharField, Database, FloatField,
                             IntField, JSONField, Model)

        class Product(Model):
            table = "products"
            name = CharField(max_length=100)
            price = FloatField(default=0)
            stock = IntField(default=0, index=True)
            active = BoolField(default=True)
            meta = JSONField(null=True)

        self.db = Database.sqlite(":memory:")
        self.Product = Product.bind(self.db)
        Product.create_table()

    def tearDown(self):
        self.db.close()

    def test_crud_and_chain(self):
        P = self.Product
        a = P.objects.create(name="茶杯", price=39.0, stock=5,
                             meta={"color": "青"})
        P.objects.create(name="茶壶", price=199.0, stock=0)
        P.objects.create(name="停售品", price=9.0, stock=3, active=False)
        self.assertIsNotNone(a.id)
        self.assertEqual(a.meta, {"color": "青"})

        rows = (P.objects.filter(price__gte=10, active=True)
                .order_by("-price").limit(10).all())
        self.assertEqual([r.name for r in rows], ["茶壶", "茶杯"])
        self.assertEqual(P.objects.filter(stock=0).count(), 1)
        self.assertTrue(P.objects.filter(name__like="%茶%").exists())
        self.assertEqual(
            [r.name for r in P.objects.exclude(active=False)
             .order_by("price").all()], ["茶杯", "茶壶"])
        self.assertEqual(P.objects.get(name="茶杯").price, 39.0)
        with self.assertRaises(LookupError):
            P.objects.get(name="不存在")

        # 链式 update / 实例 save / delete
        self.assertEqual(P.objects.filter(stock=0).update(stock=10), 1)
        a.price = 45.0
        a.save()
        self.assertEqual(P.objects.get(id=a.id).price, 45.0)
        obj, created = P.objects.get_or_create(name="茶杯",
                                               defaults={"price": 1})
        self.assertFalse(created)
        obj2, created2 = P.objects.get_or_create(name="新品",
                                                 defaults={"price": 1})
        self.assertTrue(created2)
        self.assertEqual(obj2.delete(), 1)
        self.assertEqual(P.objects.count(), 3)

    def test_pg_dialect_sql(self):
        from app.orm import Database
        pg_db = Database.postgres("postgresql://u:p@127.0.0.1:5432/x")
        self.Product.bind(pg_db)
        try:
            sql, params = (self.Product.objects
                           .filter(price__gt=10, name="茶杯")
                           .order_by("-price").limit(5).sql())
            self.assertIn("%s", sql)
            self.assertNotIn("?", sql)
            self.assertEqual(params, [10, "茶杯"])
            # PG 建表 DDL 用 SERIAL 主键（只生成不执行，避免真连 PG）
            ddl = ", ".join(f.ddl("postgres")
                            for f in self.Product._fields.values())
            self.assertIn("SERIAL", ddl)
        finally:
            self.Product.bind(self.db)


class TestPgOptional(unittest.TestCase):
    def test_missing_dsn_and_bad_scheme(self):
        from app import pg
        with self.assertRaises(pg.PgConfigError):
            pg.resolve_dsn(None) if not os.environ.get("DATABASE_URL") \
                else pg.resolve_dsn("mysql://x")
        with self.assertRaises(pg.PgConfigError):
            pg.resolve_dsn("mysql://u:p@h/db")

    def test_no_driver_clear_error(self):
        # 本机可能装了驱动，用 mock 模拟无驱动环境，断言明确报错不静默回退
        from unittest import mock
        from app import pg
        with mock.patch.object(pg, "_load_driver", return_value=(None, None)):
            with self.assertRaises(pg.PgDriverMissing) as ctx:
                pg.connect("postgresql://u:p@127.0.0.1:5432/x")
            self.assertIn("pip install", str(ctx.exception))
            self.assertIn("不会静默回退", str(ctx.exception))
            health = pg.health("postgresql://u:p@127.0.0.1:5432/x")
            self.assertFalse(health["ok"])
            self.assertIn("驱动未安装", health["error"])


class TestCache(unittest.TestCase):
    def test_memory_ttl_and_ops(self):
        from app.cache import MemoryCache
        c = MemoryCache(max_items=3, default_ttl=60)
        c.set("a", {"x": 1})
        self.assertEqual(c.get("a"), {"x": 1})
        c.set("short", 1, ttl=0.05)
        time.sleep(0.08)
        self.assertIsNone(c.get("short"))
        self.assertEqual(c.incr("n"), 1)
        self.assertEqual(c.incr("n", 2), 3)
        self.assertEqual(c.get_or_set("lazy", lambda: 42), 42)
        self.assertEqual(c.delete("a"), 1)
        self.assertEqual(c.status()["backend"], "memory")

    def test_fallback_without_redis(self):
        from app.cache import get_cache
        cache = get_cache(redis_url="", force_new=True)
        self.assertEqual(cache.backend, "memory")
        self.assertIn("REDIS_URL", cache.status()["fallback_reason"])
        # 设了不可达 Redis 也回退且标注，不抛错、不假装连上
        cache2 = get_cache(redis_url="redis://127.0.0.1:6399/0",
                           force_new=True)
        self.assertEqual(cache2.backend, "memory")
        self.assertTrue(cache2.status()["fallback_reason"])


# ------------------------------------------------------------- 82 套后端
class TestBackends(unittest.TestCase):
    def test_all_82_generated(self):
        with open(os.path.join(ROOT, "templates", "catalog.json"),
                  encoding="utf-8") as f:
            slugs = [t["slug"] for t in json.load(f)["templates"]]
        self.assertEqual(len(slugs), 82)
        for slug in slugs:
            for fn in ("server.py", "README.md"):
                path = os.path.join(ROOT, "backends", slug, fn)
                self.assertTrue(os.path.isfile(path), f"缺失 {path}")
        # 生成器 --check 全量可编译
        r = subprocess.run([sys.executable,
                            os.path.join(ROOT, "scripts", "gen_backends.py"),
                            "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def _exercise_backend(self, slug, resource):
        srv = ServerProc(os.path.join(ROOT, "backends", slug, "server.py"))
        try:
            status, health = http("GET", srv.base + "/api/health")
            self.assertEqual((status, health["slug"]), (200, slug))
            status, info = http("GET", srv.base + "/api/info")
            self.assertEqual(info["resource"], resource)
            # 种子列表 + 详情
            status, listing = http("GET", f"{srv.base}/api/{resource}")
            self.assertEqual(status, 200)
            self.assertGreaterEqual(listing["total"], 4)
            first_id = listing["items"][0]["id"]
            status, detail = http("GET",
                                  f"{srv.base}/api/{resource}/{first_id}")
            self.assertEqual(detail["item"]["id"], first_id)
            # 无 token 写被拒，带 token 可写
            status, _ = http("POST", f"{srv.base}/api/{resource}",
                             {"title": "无权写入"})
            self.assertEqual(status, 401)
            status, created = http(
                "POST", f"{srv.base}/api/{resource}",
                {"title": "测试条目", "price": 12.5},
                {"X-Admin-Token": "test-token"})
            self.assertEqual(status, 201)
            # 询盘公开提交 + 管理员可看
            status, inq = http("POST", srv.base + "/api/inquiries",
                               {"name": "张三", "contact": "a@b.c",
                                "message": "想了解详情"})
            self.assertEqual(status, 201)
            status, inqs = http("GET", srv.base + "/api/inquiries",
                                headers={"X-Admin-Token": "test-token"})
            self.assertEqual(len(inqs["items"]), 1)
            # 注册/登录/me
            status, reg = http("POST", srv.base + "/api/auth/register",
                               {"name": "tester", "password": "password1"})
            self.assertEqual(status, 200)
            status, me = http("GET", srv.base + "/api/auth/me",
                              headers={"Authorization":
                                       f"Bearer {reg['token']}"})
            self.assertEqual(me["user"]["name"], "tester")
            status, _ = http("POST", srv.base + "/api/auth/login",
                             {"name": "tester", "password": "wrong-pass"})
            self.assertEqual(status, 401)
        finally:
            srv.stop()

    def test_sample_backends_start(self):
        # 抽测 3 套不同行业：电商 / 餐厅 / 博客
        self._exercise_backend("shop-fashion", "products")
        self._exercise_backend("restaurant-bistro", "menu_items")
        self._exercise_backend("blog-tech", "articles")


# ---------------------------------------------------------------- 微服务
class TestMicroservices(unittest.TestCase):
    def test_gateway_full_chain(self):
        procs = []
        try:
            auth = ServerProc(os.path.join(
                ROOT, "microservices", "auth", "server.py"))
            catalog = ServerProc(os.path.join(
                ROOT, "microservices", "catalog", "server.py"))
            analytics = ServerProc(os.path.join(
                ROOT, "microservices", "analytics", "server.py"))
            procs += [auth, catalog, analytics]
            gateway = ServerProc(
                os.path.join(ROOT, "microservices", "gateway", "server.py"),
                {"AUTH_URL": auth.base, "CATALOG_URL": catalog.base,
                 "ANALYTICS_URL": analytics.base})
            procs.append(gateway)
            g = gateway.base

            status, health = http("GET", g + "/health")
            self.assertEqual(status, 200)
            self.assertTrue(health["ok"])
            self.assertEqual(set(health["services"]),
                             {"auth", "catalog", "analytics"})

            # 经网关注册 + me
            status, reg = http("POST", g + "/api/auth/register",
                               {"name": "micro", "password": "password1"})
            self.assertEqual(status, 200)
            status, me = http("GET", g + "/api/auth/me",
                              headers={"Authorization":
                                       f"Bearer {reg['token']}"})
            self.assertEqual(me["user"]["name"], "micro")

            # catalog 首启导入 82 模板
            status, listing = http("GET", g + "/api/catalog/items?limit=5")
            self.assertEqual(listing["total"], 82)
            status, one = http("GET",
                               g + "/api/catalog/items/shop-fashion")
            self.assertEqual(one["item"]["slug"], "shop-fashion")

            # analytics 采集 + 聚合
            status, _ = http("POST", g + "/api/analytics/events",
                             {"type": "pageview", "path": "/"})
            self.assertEqual(status, 201)
            http("POST", g + "/api/analytics/events",
                 {"type": "pageview", "path": "/templates/"})
            status, stats = http("GET", g + "/api/analytics/stats")
            self.assertEqual(stats["total"], 2)
            self.assertEqual(stats["byType"][0],
                             {"type": "pageview", "n": 2})

            # 未知路由 404
            status, _ = http("GET", g + "/api/unknown")
            self.assertEqual(status, 404)
        finally:
            for p in reversed(procs):
                p.stop()

    def test_compose_file_present(self):
        path = os.path.join(ROOT, "microservices",
                            "docker-compose.micro.yml")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        for svc in ("gateway:", "auth:", "catalog:", "analytics:",
                    "postgres:", "redis:"):
            self.assertIn(svc, text)


if __name__ == "__main__":
    unittest.main()
