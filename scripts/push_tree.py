#!/usr/bin/env python3
"""Incremental push local dir to a GitHub branch via Git Trees API (one commit).

Usage: python3 scripts/push_tree.py
Pushes repo root -> main (excluding data/dist/releases/build/backups/uploads)
and dist/ -> gh-pages. Only changed blobs are uploaded.
Uses the user-connected `custom.github` credential through the surrogate
helper; the raw token is never printed, logged, or persisted.
"""
import base64, hashlib, json, os, sys, time, urllib.request, urllib.error
sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
from dynamic_credentials import add_surrogate_to_request, read_json_response
API = "https://api.github.com"; REPO = "curzydj8/website-template"
HEADERS = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "muse-gh-tree"}

def req(method, path, body=None):
    for attempt in range(4):
        data = json.dumps(body).encode() if body is not None else None
        r = urllib.request.Request(API + path, data=data, method=method)
        for k, v in HEADERS.items(): r.add_header(k, v)
        add_surrogate_to_request(r, "custom.github", allowed_hosts=["api.github.com"])
        try:
            with urllib.request.urlopen(r, timeout=90) as resp:
                return resp.status, read_json_response(resp)
        except urllib.error.HTTPError as e:
            try: payload = json.loads(e.read().decode() or "{}")
            except Exception: payload = {}
            if e.code in (500, 502, 503) and attempt < 3:
                time.sleep(5 * (attempt + 1)); continue
            return e.code, payload
        except Exception:
            if attempt == 3: raise
            time.sleep(5 * (attempt + 1))

def blob_sha(data):
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()

def collect(root, excludes):
    files = {}
    for cur, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in (".git", "__pycache__", "node_modules")]
        for n in names:
            full = os.path.join(cur, n)
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            if any(rel == e or rel.startswith(e + "/") for e in excludes): continue
            if rel.endswith((".pyc", ".db", ".db-wal", ".db-shm", ".sqlite", ".sqlite3")) or n in (".DS_Store", ".env"): continue
            files[rel] = full
    return files

def push(branch, root, excludes, message):
    st, ref = req("GET", f"/repos/{REPO}/git/ref/heads/{branch}")
    assert st == 200, (branch, st, ref)
    head = ref["object"]["sha"]
    st, commit = req("GET", f"/repos/{REPO}/git/commits/{head}")
    base_tree = commit["tree"]["sha"]
    st, tree = req("GET", f"/repos/{REPO}/git/trees/{base_tree}?recursive=1")
    remote = {t["path"]: t["sha"] for t in tree.get("tree", []) if t["type"] == "blob"}
    print(f"{branch}: remote {len(remote)} files, head {head[:8]}", flush=True)
    files = collect(root, excludes)
    changed = []
    for rel, full in sorted(files.items()):
        data = open(full, "rb").read()
        if remote.get(rel) == blob_sha(data): continue
        st, blob = req("POST", f"/repos/{REPO}/git/blobs",
                       {"content": base64.b64encode(data).decode(), "encoding": "base64"})
        assert st in (200, 201), (rel, st, blob)
        changed.append({"path": rel, "mode": "100644", "type": "blob", "sha": blob["sha"]})
    print(f"{branch}: local {len(files)} files, changed {len(changed)}", flush=True)
    if not changed:
        print(f"{branch}: nothing to push", flush=True); return head
    st, new_tree = req("POST", f"/repos/{REPO}/git/trees", {"base_tree": base_tree, "tree": changed})
    assert st in (200, 201), (st, new_tree)
    st, new_commit = req("POST", f"/repos/{REPO}/git/commits",
                         {"message": message, "tree": new_tree["sha"], "parents": [head]})
    assert st in (200, 201), (st, new_commit)
    st, out = req("PATCH", f"/repos/{REPO}/git/refs/heads/{branch}", {"sha": new_commit["sha"]})
    assert st == 200, (st, out)
    print(f"{branch}: pushed commit {new_commit['sha'][:8]} ({len(changed)} files)", flush=True)
    return new_commit["sha"]

if __name__ == "__main__":
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    msg = sys.argv[1] if len(sys.argv) > 1 else "templates: content completeness upgrade v2.1 for all 81 templates"
    push("main", ROOT, ["data", "dist", "releases", "build", "backups", "uploads"], msg)
    push("gh-pages", os.path.join(ROOT, "dist"), [], "pages: " + msg)
