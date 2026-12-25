"""Analytics event store + aggregation (phase 1, optional).

Privacy by design:
- Raw IPs are never stored. visitor_hash = sha256(salt + ip + day), so the
  hash rotates daily and cannot be reversed or linked across days.
- Raw User-Agent is never stored; only a coarse family (chrome/firefox/...).
- props are sanitized: scalar values only, size-capped, and keys that look
  like PII/secrets (ip/email/password/token/name/...) are dropped.
- Nothing runs at import time. server.py opts in by calling these functions;
  the default zero-dependency server is unchanged until routes are wired.

Salt: env ANALYTICS_SALT if set, else a fixed app-level string. Set a real
secret salt in production so hashes cannot be brute-forced over the IPv4 space
within a single day.
"""
import hashlib
import json
import os
import re
import sqlite3
import time
from datetime import datetime, timedelta, timezone

__all__ = ["init_analytics", "record_event", "summary", "timeseries",
           "top_templates", "purge_old", "hash_visitor", "ua_family",
           "sanitize_props", "KNOWN_EVENTS"]

KNOWN_EVENTS = ("page_view", "template_view", "template_download", "search",
                "install", "favorite", "rating", "signup", "login")
_EVENT_RE = re.compile(r"^[a-z][a-z0-9_.\-]{0,63}$")
_SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_PII_KEY_RE = re.compile(
    r"ip|email|mail|password|passwd|pwd|token|secret|auth|cookie|session|"
    r"phone|mobile|name|address|idcard|ssn|card", re.I)
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _default_db_path():
    return os.environ.get("SITE_DB", os.path.join(_ROOT, "data", "site.db"))


def _connect(db):
    """Accept a sqlite3.Connection (caller owns it) or a path/None (we own it)."""
    if isinstance(db, sqlite3.Connection):
        return db, False
    path = db or _default_db_path()
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn, True


def init_analytics(db=None):
    """Create the analytics_events table + indexes if absent (idempotent)."""
    conn, owned = _connect(db)
    try:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS analytics_events(
            id INTEGER PRIMARY KEY,
            event TEXT NOT NULL,
            slug TEXT,
            path TEXT,
            referrer_host TEXT,
            ua_family TEXT,
            visitor_hash TEXT,
            props_json TEXT NOT NULL DEFAULT '{}',
            created_at INTEGER NOT NULL,
            day TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_analytics_day ON analytics_events(day);
        CREATE INDEX IF NOT EXISTS idx_analytics_event_day
            ON analytics_events(event, day);
        CREATE INDEX IF NOT EXISTS idx_analytics_slug
            ON analytics_events(slug, day);
        """)
        conn.commit()
    finally:
        if owned:
            conn.close()


def hash_visitor(ip, day, salt=None):
    """Daily-rotating visitor hash; raw IP is never persisted."""
    if not ip:
        return None
    salt = salt or os.environ.get("ANALYTICS_SALT", "website-template-analytics")
    return hashlib.sha256(f"{salt}|{ip}|{day}".encode()).hexdigest()


def ua_family(user_agent):
    ua = (user_agent or "").lower()
    for name, needle in (("edge", "edg/"), ("chrome", "chrome/"),
                         ("firefox", "firefox/"), ("safari", "safari/"),
                         ("bot", "bot"), ("curl", "curl")):
        if needle in ua:
            return name
    return "other" if ua else None


def sanitize_props(props):
    """Keep small scalar props; drop PII-looking keys and nested values."""
    if not isinstance(props, dict):
        return {}
    out = {}
    for key, value in list(props.items())[:20]:
        key = str(key)[:64]
        if _PII_KEY_RE.search(key):
            continue
        if isinstance(value, bool) or value is None:
            out[key] = value
        elif isinstance(value, (int, float)):
            out[key] = value
        elif isinstance(value, str):
            out[key] = value[:200]
    if len(json.dumps(out, ensure_ascii=False)) > 2048:
        return {}
    return out


def _referrer_host(referrer):
    if not referrer:
        return None
    m = re.match(r"https?://([^/]+)", str(referrer))
    return m.group(1)[:128] if m else None


def record_event(event, slug=None, path=None, referrer=None, ip=None,
                 user_agent=None, props=None, db=None, ts=None):
    """Store one event. Returns the row id. Raises ValueError on bad event name.

    ip/user_agent are used only to derive visitor_hash/ua_family, then dropped.
    """
    if not _EVENT_RE.match(event or ""):
        raise ValueError(f"invalid event name: {event!r}")
    if slug is not None and not _SLUG_RE.match(str(slug)):
        slug = None
    ts = int(ts if ts is not None else time.time())
    day = datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")
    conn, owned = _connect(db)
    try:
        init_analytics(conn)
        cur = conn.execute(
            "INSERT INTO analytics_events(event,slug,path,referrer_host,"
            "ua_family,visitor_hash,props_json,created_at,day) "
            "VALUES(?,?,?,?,?,?,?,?,?)",
            (event, slug, str(path)[:256] if path else None,
             _referrer_host(referrer), ua_family(user_agent),
             hash_visitor(ip, day),
             json.dumps(sanitize_props(props), ensure_ascii=False), ts, day))
        conn.commit()
        return cur.lastrowid
    finally:
        if owned:
            conn.close()


def _since_day(days, now=None):
    now = now or datetime.now(timezone.utc)
    return (now - timedelta(days=max(1, int(days)) - 1)).strftime("%Y-%m-%d")


def timeseries(days=30, event=None, db=None):
    """Per-day counts for the last `days` days, zero-filled, oldest first."""
    conn, owned = _connect(db)
    try:
        init_analytics(conn)
        since = _since_day(days)
        sql = ("SELECT day, COUNT(*) AS n FROM analytics_events "
               "WHERE day >= ?")
        args = [since]
        if event:
            sql += " AND event = ?"
            args.append(event)
        rows = {r["day"]: r["n"] for r in conn.execute(sql + " GROUP BY day", args)}
        today = datetime.now(timezone.utc).date()
        return [{"day": (today - timedelta(days=i)).isoformat(),
                 "count": rows.get((today - timedelta(days=i)).isoformat(), 0)}
                for i in range(max(1, int(days)) - 1, -1, -1)]
    finally:
        if owned:
            conn.close()


def top_templates(days=30, limit=10, db=None):
    conn, owned = _connect(db)
    try:
        init_analytics(conn)
        rows = conn.execute(
            "SELECT slug, COUNT(*) AS n, "
            "SUM(event='template_view') AS views, "
            "SUM(event='template_download') AS downloads "
            "FROM analytics_events WHERE day >= ? AND slug IS NOT NULL "
            "GROUP BY slug ORDER BY n DESC, slug LIMIT ?",
            (_since_day(days), int(limit))).fetchall()
        return [{"slug": r["slug"], "count": r["n"], "views": r["views"] or 0,
                 "downloads": r["downloads"] or 0} for r in rows]
    finally:
        if owned:
            conn.close()


def summary(days=30, db=None):
    """Dashboard payload for GET /api/analytics/summary?days=N."""
    conn, owned = _connect(db)
    try:
        init_analytics(conn)
        since = _since_day(days)
        total = conn.execute(
            "SELECT COUNT(*) FROM analytics_events WHERE day >= ?",
            (since,)).fetchone()[0]
        visitors = conn.execute(
            "SELECT COUNT(DISTINCT visitor_hash) FROM analytics_events "
            "WHERE day >= ? AND visitor_hash IS NOT NULL", (since,)).fetchone()[0]
        by_event = [{"event": r["event"], "count": r["n"]} for r in conn.execute(
            "SELECT event, COUNT(*) AS n FROM analytics_events WHERE day >= ? "
            "GROUP BY event ORDER BY n DESC, event", (since,))]
        top_paths = [{"path": r["path"], "count": r["n"]} for r in conn.execute(
            "SELECT path, COUNT(*) AS n FROM analytics_events "
            "WHERE day >= ? AND path IS NOT NULL GROUP BY path "
            "ORDER BY n DESC, path LIMIT 10", (since,))]
        ua = [{"ua": r["ua_family"], "count": r["n"]} for r in conn.execute(
            "SELECT ua_family, COUNT(*) AS n FROM analytics_events "
            "WHERE day >= ? AND ua_family IS NOT NULL GROUP BY ua_family "
            "ORDER BY n DESC", (since,))]
        views = next((e["count"] for e in by_event
                      if e["event"] == "template_view"), 0)
        downloads = next((e["count"] for e in by_event
                          if e["event"] == "template_download"), 0)
        return {
            "days": int(days),
            "since": since,
            "totalEvents": total,
            "uniqueVisitors": visitors,
            "byEvent": by_event,
            "byDay": timeseries(days, db=conn),
            "topTemplates": top_templates(days, db=conn),
            "topPaths": top_paths,
            "uaFamilies": ua,
            "funnel": {"templateViews": views, "templateDownloads": downloads,
                       "downloadRate": round(downloads / views, 4) if views else None},
            "privacy": "visitor ids are daily-rotating salted hashes; "
                       "raw IP/UA are never stored",
        }
    finally:
        if owned:
            conn.close()


def purge_old(retention_days=180, db=None):
    """Delete events older than retention_days. Returns rows deleted."""
    conn, owned = _connect(db)
    try:
        init_analytics(conn)
        cutoff = _since_day(retention_days)
        cur = conn.execute("DELETE FROM analytics_events WHERE day < ?", (cutoff,))
        conn.commit()
        return cur.rowcount
    finally:
        if owned:
            conn.close()
