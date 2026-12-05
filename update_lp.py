#!/usr/bin/env python3
"""Sync zupin.tech LP journal with lp_data.json.
- Source of truth: lp_data.json di repo ini.
- Rebuilds meme.html + lp_data.json (build_lp.py) and pushes to
  GitHub when changed.
Run on LP updates (posisi dibuka/ditutup, checkpoint harian).
Exits 0 on no-op, 1 on failure. DO NOT run the push step blindly
without checking the LP numbers first — data di sini nyata saja.
"""
import json, os, subprocess, sys
from datetime import datetime, timezone, timedelta

BASE = os.path.dirname(os.path.abspath(__file__))
WIB = timezone(timedelta(hours=7))

def run(cmd, **kw):
    return subprocess.run(cmd, shell=True, cwd=BASE, capture_output=True, text=True, **kw)

r = run("python3 build_lp.py")
print(r.stdout.strip())
if r.returncode != 0:
    print("build failed:", r.stderr[-500:]); sys.exit(1)
r = run("git add -A && git diff --cached --quiet")
if r.returncode == 0:
    print("no changes — nothing to push")
    sys.exit(0)
now = datetime.now(WIB)
try:
    d = json.load(open(os.path.join(BASE, "lp_data.json")))
    msg = "lp journal sync: %d closed, %d open, equity $%.2f (%s)" % (
        len(d.get("closedPositions", [])), len(d.get("openPositions", [])),
        d.get("equity", 0), now.strftime("%H:%M WIB"))
except Exception:
    msg = "lp journal sync (%s)" % now.strftime("%H:%M WIB")
r = run("git commit -m '%s'" % msg)
print(r.stdout.strip().splitlines()[-1] if r.stdout.strip() else "")
run("git pull --rebase origin main")
r = run("git push origin main")
print(r.stdout.strip() or r.stderr.strip())
print("pushed OK" if r.returncode == 0 else "PUSH FAILED")
sys.exit(0 if r.returncode == 0 else 1)
