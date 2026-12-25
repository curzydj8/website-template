"""Phase 1 self-tests: CLI / SDK / smart audit / analytics / dashboard.

Run: python3 -m unittest tests.test_phase1  (or python3 tests/test_phase1.py)
Uses temp dirs only; never writes into the repo or the real site DB.
"""
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "sdk", "python"))
from website_template_sdk import Catalog  # noqa: E402
from app import analytics  # noqa: E402

WT = os.path.join(ROOT, "tools", "wt.py")


def run_cli(*argv):
    return subprocess.run([sys.executable, WT, *argv], capture_output=True,
                          text=True, cwd=ROOT, timeout=60)


class TestSdkRealCatalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cat = Catalog(root=ROOT)

    def test_catalog_has_82(self):
        self.assertEqual(len(self.cat), 82)
        self.assertEqual(self.cat.stats()["count"], 82)

    def test_search_synonym_and_ranking(self):
        hits = self.cat.search("博客")
        self.assertTrue(hits)
        self.assertTrue(hits[0]["template"]["slug"].startswith("blog-"))
        self.assertEqual(hits, self.cat.search("博客"))  # deterministic
        self.assertTrue(self.cat.search("shop"))         # synonym group
        self.assertEqual(self.cat.search("不存在的词xyz"), [])

    def test_list_filters(self):
        self.assertEqual(len(self.cat.list(category="博客资讯")), 7)
        self.assertTrue(all((t["delivery"]["backendStatus"] == "spec-only")
                            for t in self.cat.list(backend="spec-only")))
        self.assertEqual(len(self.cat.list(limit=5, offset=5)), 5)

    def test_get_by_slug_and_id(self):
        t = self.cat.get("blog-personal")
        self.assertIsNotNone(t)
        self.assertIs(self.cat.get(t["id"]), t)
        self.assertIsNone(self.cat.get("no-such-template"))

    def test_validate_clean(self):
        result = self.cat.validate()
        self.assertTrue(result["ok"], result["errors"][:3])
        self.assertEqual(result["checked"], 82)

    def test_audit_all_scored_and_deterministic(self):
        a, b = self.cat.audit(), self.cat.audit()
        self.assertEqual(a, b)
        self.assertEqual(a["summary"]["checked"], 82)
        for r in a["results"]:
            self.assertGreaterEqual(r["score"], 0)
            self.assertLessEqual(r["score"], 100)
            self.assertEqual(set(r["dimensions"]),
                             {"files", "metadata", "external",
                              "security", "delivery"})

    def test_install_and_refuse_nonempty(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = os.path.join(tmp, "site")
            result = self.cat.install("blog-personal", dest)
            self.assertIn("index.html", result["files"])
            self.assertTrue(os.path.isfile(os.path.join(dest, "index.html")))
            with self.assertRaises(FileExistsError):
                self.cat.install("blog-personal", dest)
            self.cat.install("blog-personal", dest, force=True)
            with self.assertRaises(KeyError):
                self.cat.install("nope", os.path.join(tmp, "x"))


class TestAuditCatchesProblems(unittest.TestCase):
    """Synthetic broken template: audit/validate must flag, not pass."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        tpl = os.path.join(self.tmp, "templates", "bad-one")
        os.makedirs(tpl)
        with open(os.path.join(tpl, "index.html"), "w") as f:
            f.write('<html><head><title>x</title>'
                    '<script src="http://evil.example/x.js"></script></head>'
                    '<body onclick="go()"><script>eval(location.hash);'
                    'el.innerHTML=userInput;</script>'
                    '<a href="https://example.com" target="_blank">x</a>'
                    '</body></html>')
        entry = {"id": "tpl-bad-one", "slug": "bad-one", "name": "Bad",
                 "brand": "B", "tagline": "t", "description": "d",
                 "version": "1.0", "author": "a", "license": "MIT",
                 "category": {"primary": "x"},
                 "tags": ["only"], "features": [],
                 "preview": "bad-one/index.html",
                 "metaFile": "bad-one/template.json",
                 "delivery": {"backendStatus": "mystery"}}
        with open(os.path.join(tpl, "template.json"), "w") as f:
            json.dump(entry, f)
        with open(os.path.join(self.tmp, "templates", "catalog.json"), "w") as f:
            json.dump({"count": 1, "templates": [entry]}, f)
        self.cat = Catalog(root=self.tmp)

    def test_validate_flags(self):
        result = self.cat.validate()
        self.assertFalse(result["ok"])
        codes = {i["code"] for i in result["errors"] + result["warnings"]}
        self.assertIn("delivery-backend", codes)
        self.assertIn("bad-version", codes)

    def test_audit_scores_low_with_findings(self):
        r = self.cat.audit("bad-one")["results"][0]
        self.assertLess(r["score"], 70)
        codes = {f["code"] for f in r["findings"]}
        for expected in ("http-resource", "eval", "innerhtml-dynamic",
                         "inline-handler", "blank-noopener",
                         "backend-unlabeled"):
            self.assertIn(expected, codes)


class TestAnalytics(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.db = os.path.join(self.tmp, "a.db")
        analytics.init_analytics(self.db)
        analytics.init_analytics(self.db)  # idempotent
        now = int(time.time())
        for i in range(3):
            analytics.record_event("template_view", slug="blog-personal",
                                   path="/templates/blog-personal",
                                   ip="203.0.113.7",
                                   user_agent="Mozilla Chrome/120 Safari/537",
                                   props={"email": "a@b.c", "ref": "home"},
                                   db=self.db, ts=now - i * 86400)
        analytics.record_event("template_download", slug="blog-personal",
                               ip="198.51.100.9", user_agent="Firefox/121",
                               db=self.db, ts=now)
        analytics.record_event("page_view", path="/", db=self.db, ts=now)

    def test_privacy_no_raw_ip_or_pii(self):
        conn = sqlite3.connect(self.db)
        rows = conn.execute("SELECT * FROM analytics_events").fetchall()
        blob = json.dumps(rows)
        self.assertNotIn("203.0.113.7", blob)
        self.assertNotIn("198.51.100.9", blob)
        self.assertNotIn("a@b.c", blob)
        self.assertNotIn("Chrome/120", blob)
        hashes = {r[6] for r in rows if r[6]}
        # same IP on different days -> different hashes (daily rotation)
        self.assertEqual(len(hashes), 4)

    def test_summary_aggregation(self):
        s = analytics.summary(days=30, db=self.db)
        self.assertEqual(s["totalEvents"], 5)
        self.assertEqual(s["uniqueVisitors"], 4)
        self.assertEqual(len(s["byDay"]), 30)
        self.assertEqual(sum(d["count"] for d in s["byDay"]), 5)
        self.assertEqual(s["funnel"]["templateViews"], 3)
        self.assertEqual(s["funnel"]["templateDownloads"], 1)
        self.assertAlmostEqual(s["funnel"]["downloadRate"], 1 / 3, places=3)
        self.assertEqual(s["topTemplates"][0]["slug"], "blog-personal")
        self.assertEqual({u["ua"] for u in s["uaFamilies"]},
                         {"chrome", "firefox"})

    def test_bad_event_and_purge(self):
        with self.assertRaises(ValueError):
            analytics.record_event("Bad Event!", db=self.db)
        old = int(time.time()) - 400 * 86400
        analytics.record_event("page_view", db=self.db, ts=old)
        self.assertEqual(analytics.purge_old(180, db=self.db), 1)

    def test_connection_reuse(self):
        conn = sqlite3.connect(self.db)
        conn.row_factory = sqlite3.Row
        analytics.record_event("search", props={"q": "博客"}, db=conn)
        self.assertEqual(analytics.summary(30, db=conn)["totalEvents"], 6)
        conn.close()


class TestCli(unittest.TestCase):
    def test_search_json(self):
        r = run_cli("--json", "search", "博客", "--limit", "3")
        self.assertEqual(r.returncode, 0, r.stderr)
        hits = json.loads(r.stdout)
        self.assertTrue(hits and hits[0]["slug"].startswith("blog-"))

    def test_list_info_stats(self):
        r = run_cli("--json", "list", "--category", "博客资讯")
        self.assertEqual(len(json.loads(r.stdout)), 7)
        r = run_cli("info", "blog-personal")
        self.assertEqual(r.returncode, 0)
        self.assertIn("blog-personal", r.stdout)
        self.assertEqual(run_cli("info", "nope").returncode, 1)
        r = run_cli("--json", "stats")
        self.assertEqual(json.loads(r.stdout)["count"], 82)

    def test_install_validate_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = os.path.join(tmp, "site")
            r = run_cli("install", "blog-personal", dest)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue(os.path.isfile(os.path.join(dest, "index.html")))
            self.assertEqual(run_cli("install", "blog-personal", dest).returncode, 1)
        self.assertEqual(run_cli("validate").returncode, 0)
        r = run_cli("audit", "--min-score", "90")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(run_cli("audit", "--min-score", "101").returncode, 1)

    def test_smart_audit_reports_deterministic(self):
        script = os.path.join(ROOT, "scripts", "smart_audit.py")
        with tempfile.TemporaryDirectory() as tmp:
            outs = []
            for name in ("r1", "r2"):
                out = os.path.join(tmp, name)
                r = subprocess.run([sys.executable, script, "--out-dir", out],
                                   capture_output=True, text=True, cwd=ROOT,
                                   timeout=60)
                self.assertEqual(r.returncode, 0, r.stderr)
                with open(os.path.join(out, "smart-audit.json"), "rb") as f:
                    outs.append(f.read())
                with open(os.path.join(out, "smart-audit.md"),
                          encoding="utf-8") as f:
                    md = f.read()
                self.assertIn("智能审计报告", md)
                self.assertIn("blog-personal", md)
            self.assertEqual(outs[0], outs[1])  # byte-identical
            report = json.loads(outs[0])
            self.assertEqual(report["summary"]["checked"], 82)


class TestDashboardPage(unittest.TestCase):
    def test_page_wiring_and_no_external_resources(self):
        with open(os.path.join(ROOT, "public", "analytics.html"),
                  encoding="utf-8") as f:
            html = f.read()
        self.assertIn("/api/analytics/summary", html)
        self.assertIn("<svg", html)          # pure-SVG charts
        self.assertIn("演示数据", html)       # labeled fallback
        self.assertNotIn('src="http', html)  # zero external resources
        self.assertNotIn('href="http', html)


if __name__ == "__main__":
    unittest.main(verbosity=2)
