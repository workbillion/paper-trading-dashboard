#!/usr/bin/env python3
"""Sync zupin.tech memecoin dashboard with the memecoin paper-trading state.
- Source of truth: ~/workspace/memecoin-paper-trading/state.json + equity_history.json.
- Rebuilds meme.html + meme_data.json (build_meme.py, aborts on equity mismatch)
  and pushes to GitHub when changed.
Run every 15 min via cron (bareng zupin-dashboard-sync). Exits 0 on no-op, 1 on failure.
"""
import json, os, subprocess, sys
from datetime import datetime, timezone, timedelta

BASE = os.path.dirname(os.path.abspath(__file__))
WIB = timezone(timedelta(hours=7))

def run(cmd, **kw):
    return subprocess.run(cmd, shell=True, cwd=BASE, capture_output=True, text=True, **kw)

r = run("python3 build_meme.py")
print(r.stdout.strip())
if r.returncode != 0:
    print("build failed:", r.stderr[-500:]); sys.exit(1)
r = run("git add -A && git diff --cached --quiet")
if r.returncode == 0:
    print("no changes — nothing to push")
    sys.exit(0)
now = datetime.now(WIB)
try:
    d = json.load(open(os.path.join(BASE, "meme_data.json")))
    msg = "meme dashboard sync: %d trades, equity $%.2f (%s)" % (len(d["trades"]), d["equity"], now.strftime("%H:%M WIB"))
except Exception:
    msg = "meme dashboard sync (%s)" % now.strftime("%H:%M WIB")
r = run("git commit -m '%s'" % msg)
print(r.stdout.strip().splitlines()[-1] if r.stdout.strip() else "")
run("git pull --rebase origin main")
r = run("git push origin main")
print(r.stdout.strip() or r.stderr.strip())
print("pushed OK" if r.returncode == 0 else "PUSH FAILED")
sys.exit(0 if r.returncode == 0 else 1)
