#!/usr/bin/env python3
"""Check status.json before pushing. Prints OK, or the problems and exits 1."""
import json, re, sys
from datetime import datetime

path = sys.argv[1] if len(sys.argv) > 1 else "status.json"
problems = []

try:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
except Exception as e:
    print(f"FAIL: cannot read {path}: {e}")
    sys.exit(1)

def need_str(obj, key, where, allow_empty=False):
    v = obj.get(key)
    if not isinstance(v, str) or (not allow_empty and not v.strip()):
        problems.append(f"{where}: '{key}' missing or empty")
    return v if isinstance(v, str) else ""

def check_date(s, where):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", s or ""):
        problems.append(f"{where}: date must look like 2026-12-22")

allowed = set(data) - {"updated", "current", "results", "waiting", "queue"}
if allowed:
    problems.append(f"top level: unexpected keys {sorted(allowed)}")

try:
    datetime.fromisoformat(need_str(data, "updated", "top level"))
except ValueError:
    problems.append("top level: 'updated' is not an ISO date-time")

cur = data.get("current")
if not isinstance(cur, dict):
    problems.append("'current' missing")
else:
    need_str(cur, "title", "current")
    need_str(cur, "summary", "current")
    need_str(cur, "progress", "current", allow_empty=True)
    if cur.get("state") not in ("running", "checking", "planning", "paused"):
        problems.append("current: 'state' must be running, checking, planning or paused")
    if cur.get("started"):
        check_date(cur["started"], "current")

waiting = data.get("waiting", [])
if not isinstance(waiting, list):
    problems.append("'waiting' must be a list")
    waiting = []
for i, x in enumerate(waiting):
    w = f"waiting[{i}]"
    if not isinstance(x, dict):
        problems.append(f"{w}: must be an object")
        continue
    need_str(x, "title", w)
    need_str(x, "summary", w)
    check_date(x.get("date", ""), w)
    # Still private: no links, repository names or result values here.
    if set(x) - {"title", "summary", "date"}:
        problems.append(f"{w}: only title, summary and date are allowed")
    if "github.com" in json.dumps(x):
        problems.append(f"{w}: no links while the project is private")

queue = data.get("queue", [])
if not isinstance(queue, list):
    problems.append("'queue' must be a list")
    queue = []
for i, x in enumerate(queue):
    w = f"queue[{i}]"
    if not isinstance(x, dict):
        problems.append(f"{w}: must be an object")
        continue
    need_str(x, "title", w)
    need_str(x, "summary", w)
    if set(x) - {"title", "summary"}:
        problems.append(f"{w}: only title and summary are allowed")

res = data.get("results")
if not isinstance(res, list):
    problems.append("'results' must be a list")
    res = []
for i, r in enumerate(res):
    w = f"results[{i}]"
    for k in ("title", "value", "summary"):
        need_str(r, k, w)
    check_date(r.get("date", ""), w)
    for k in ("repo", "release"):
        u = need_str(r, k, w)
        if u and not u.startswith("https://github.com/capnrob97/"):
            problems.append(f"{w}: '{k}' must be a https://github.com/capnrob97/ link")
    if r.get("release") and "/releases/tag/" not in r["release"]:
        problems.append(f"{w}: 'release' must point to a /releases/tag/ page")

for i, r in enumerate(res):
    for k, site in (("paper", "https://hexagonmath.org/"), ("proofs", "https://prove2.me/")):
        if k in r and not (isinstance(r[k], str) and r[k].startswith(site)):
            problems.append(f"results[{i}]: '{k}' must be a {site} link")

# Optional: when the work on a result started and finished, both with their offset from UTC.
for i, r in enumerate(res):
    if "started" in r or "finished" in r:
        try:
            a, b = (datetime.fromisoformat(r[k]) for k in ("started", "finished"))
            if a.utcoffset() is None or b.utcoffset() is None or a > b:
                raise ValueError
        except (KeyError, TypeError, ValueError):
            problems.append(f"results[{i}]: 'started' and 'finished' must both be ISO date-times with an offset, in order")

text = json.dumps(data)
if re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text):
    problems.append("an email address appears in the file; remove it")
if len(text) > 50_000:
    problems.append("file is over 50 KB; keep summaries short")

if problems:
    print("FAIL")
    for p in problems:
        print(" -", p)
    sys.exit(1)
print(f"OK: {len(res)} results, current = {cur.get('title')!r} ({cur.get('state')})")
