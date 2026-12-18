#!/usr/bin/env python3
"""Sync zupin.tech dashboard with the paper-trading tracker.
- Parses TRACKER.md for newly CLOSED trades (v6 era), appends to trades.json.
- Recomputes equity; ABORTS (no push) if it disagrees with the tracker's latest equity.
- Derives open-position status + M4 cooldown from the latest scan entry.
- Rebuilds index.html + data.json (build.py) and pushes to GitHub when changed.
Run every 15 min via cron. Exits 0 on no-op, 1 on verification failure.
"""
import json, os, re, subprocess, sys
from datetime import datetime, timezone, timedelta

BASE = os.path.dirname(os.path.abspath(__file__))
TRACKER = "/home/hatch/workspace/btc-paper-trading/TRACKER.md"
WIB = timezone(timedelta(hours=7))

def run(cmd, **kw):
    return subprocess.run(cmd, shell=True, cwd=BASE, capture_output=True, text=True, **kw)

def close_date(text, m, n):
    """Date (WIB) a trade closed: from its close-candle time in the tracker.
    A close just happened (monitor runs every 15 min), so if the close-candle
    time is still ahead of now it must be yesterday."""
    now = datetime.now(WIB)
    tm = None
    paren_end = text.find(')', m.end())
    seg = text[m.end():paren_end if paren_end != -1 else m.end() + 200]
    tm = re.search(r'(\d{2}):(\d{2}) candle', seg)
    if not tm:
        seg2 = text[m.end():m.end() + 3000]
        tm = (re.search(rf'TRADE #{n}\s+CLOSED[^\n]{{0,200}}?(?:TP|SL) hit (?:on the )?(\d{{2}}):(\d{{2}})', seg2, re.IGNORECASE)
              or re.search(rf'TRADE #{n}\s+CLOSED[^\n]{{0,200}}?(\d{{2}}):(\d{{2}}) candle', seg2)
              or re.search(rf'TRADE #{n}\s+CLOSED[^\n]{{0,200}}?candle (\d{{2}}):(\d{{2}})', seg2))
    if tm:
        hh, mm = int(tm.group(1)), int(tm.group(2))
        if (hh, mm) > (now.hour, now.minute):
            return (now - timedelta(days=1)).strftime("%Y-%m-%d")
    return now.strftime("%Y-%m-%d")

trades = [tuple(t) for t in json.load(open(os.path.join(BASE, "trades.json")))]
max_n = max(t[0] for t in trades)
# Gap recovery: a partially-parsed batch (e.g. #114 written before an ABORT
# while #113 was missed, 18 Dec 2026) leaves a hole below max_n; accept any
# closed trade number not already recorded, not only numbers above max_n.
existing = {t[0] for t in trades}
text = open(TRACKER).read()

# --- find newly closed trades ---
# Current strategy version from the NEWEST scan header (tracker is newest-first),
# so a newly closed trade is tagged with the strategy that actually traded it
# (v5 segment 2 after the 1 Dec 2026 revert — NOT hardcoded v6).
_cur = re.search(r'STRATEGY (Hybrid-3R|v\d+)', text)
cur_ver = _cur.group(1) if _cur else "v6"
found = {}
for m in re.finditer(r'TRADE #(\d+)\s+CLOSED\s+(TP|SL)\s+([+-]\$[\d.]+)\s*\((\w+)\s+(LONG|SHORT)', text):
    n = int(m.group(1))
    if n not in existing and n not in found:
        found[n] = (n, cur_ver, m.group(4), m.group(5), m.group(2), float(m.group(3).replace("$", "").replace("+", "")), close_date(text, m, n))
for m in re.finditer(r'TRADE #(\d+)\s+CLOSED\s+(TP|SL)\s+([+-]\$[\d.]+)[^\n]{0,80}?(\w+)\s+(LONG|SHORT)\s+entry', text):
    n = int(m.group(1))
    if n not in existing and n not in found:
        found[n] = (n, cur_ver, m.group(4), m.group(5), m.group(2), float(m.group(3).replace("$", "").replace("+", "")), close_date(text, m, n))
# Fallback: newer verdict format "TRADE #N CLOSED TP +$6 — COIN LONG, trigger ..."
# (separator "—" / "***" between amount and coin, no "(" and no "entry" right
# after the direction). Without this, #52's TP close was never parsed and the
# sync kept ABORTing on the equity guard (16:26 WIB 1 Dec).
for m in re.finditer(r'TRADE #(\d+)\s+CLOSED\s+(TP|SL)\s+([+-]\$[\d.]+)[^\n]{0,80}?(\w+)\s+(LONG|SHORT)', text):
    n = int(m.group(1))
    if n not in existing and n not in found:
        found[n] = (n, cur_ver, m.group(4), m.group(5), m.group(2), float(m.group(3).replace("$", "").replace("+", "")), close_date(text, m, n))
# Newest verdict format "TRADE #N COIN LONG|SHORT closed TP|SL +$X"
# (coin+direction BEFORE "closed", "closed" lowercase — #58, 3 Dec 2026).
# Without this, #58's SL close was never parsed and the sync kept ABORTing
# on the equity guard.
for m in re.finditer(r'TRADE #(\d+)\s+(\w+)\s+(LONG|SHORT)\s+closed\s+(TP|SL)\s+([+-]\$[\d.]+)', text, re.IGNORECASE):
    n = int(m.group(1))
    if n not in existing and n not in found:
        found[n] = (n, cur_ver, m.group(2), m.group(3), m.group(4), float(m.group(5).replace("$", "").replace("+", "")), close_date(text, m, n))
# Newest verdict format "LIVE TRADE #N COIN LONG|SHORT OPENED + CLOSED TP|SL -$X"
# (#64, 7 Dec 2026 — the monitor wrote OPENED + CLOSED in a single verdict
# line, so neither the "CLOSED right after #" patterns nor the #58 pattern
# matched). Without this, #64's SL close was never parsed and the sync kept
# ABORTing on the equity guard.
for m in re.finditer(r'TRADE #(\d+)\s+(\w+)\s+(LONG|SHORT)\s+OPENED\s*\+\s*CLOSED\s+(TP|SL)\s+([+-]\$[\d.]+)', text, re.IGNORECASE):
    n = int(m.group(1))
    if n not in existing and n not in found:
        found[n] = (n, cur_ver, m.group(2), m.group(3), m.group(4), float(m.group(5).replace("$", "").replace("+", "")), close_date(text, m, n))
# Newest verdict format "TRADE #N CLOSED SL on the HH:MM candle (H ... >= SL ...) -$X"
# (#68, 7 Dec 2026 — amount follows the parenthetical, not the TP/SL token, and
# no coin/direction in the close phrase; coin+direction recovered from the
# LIVE TRADE #N OPENED line or the SL POST-MORTEM #N line). Without this, #68's
# SL close was never parsed and the sync kept ABORTing on the equity guard.
for m in re.finditer(r'TRADE #(\d+)\s+CLOSED\s+(TP|SL)\s+on the (\d{2}):(\d{2}) candle[^$\n]{0,80}?([+-]\$[\d.]+)', text):
    n = int(m.group(1))
    if n not in existing and n not in found:
        cd = (re.search(rf'LIVE TRADE #{n}\s+OPENED\s+[—\-–]\s+(\w+)\s+(LONG|SHORT)', text)
              or re.search(rf'POST-MORTEM #{n}\s+\((\w+)\s+(LONG|SHORT)', text))
        if cd:
            _hh, _mm = int(m.group(3)), int(m.group(4))
            _now = datetime.now(WIB)
            _d = _now.strftime("%Y-%m-%d") if (_hh, _mm) <= (_now.hour, _now.minute) else (_now - timedelta(days=1)).strftime("%Y-%m-%d")
            found[n] = (n, cur_ver, cd.group(1), cd.group(2), m.group(2), float(m.group(5).replace("$", "").replace("+", "")), _d)
# Newest verdict format "TRADE #N CLOSED TP +$6 on the HH:MM candle (...)"
# (#76, 9 Dec 2026 — amount BEFORE "on the", no coin/direction in the close
# phrase; coin+direction recovered from the LIVE TRADE #N OPENED line, same
# as the #68 fix). Without this, #76's TP close was never parsed and the
# sync kept ABORTing on the equity guard.
for m in re.finditer(r'TRADE #(\d+)\s+CLOSED\s+(TP|SL)\s+([+-]\$[\d.]+)\s+on the (\d{2}):(\d{2}) candle', text):
    n = int(m.group(1))
    if n not in existing and n not in found:
        cd = (re.search(rf'LIVE TRADE #{n}\s+OPENED\s+[—\-–]\s+(\w+)\s+(LONG|SHORT)', text)
              or re.search(rf'POST-MORTEM #{n}\s+\((\w+)\s+(LONG|SHORT)', text))
        if cd:
            _hh, _mm = int(m.group(4)), int(m.group(5))
            _now = datetime.now(WIB)
            _d = _now.strftime("%Y-%m-%d") if (_hh, _mm) <= (_now.hour, _now.minute) else (_now - timedelta(days=1)).strftime("%Y-%m-%d")
            found[n] = (n, cur_ver, cd.group(1), cd.group(2), m.group(2), float(m.group(3).replace("$", "").replace("+", "")), _d)
# Newest verdict format "TRADE #N CLOSED SL — COIN LONG: trigger ..."
# (#81, 10 Dec 2026 — amount no longer follows the TP/SL token; it sits
# ~600 chars later as "SL HIT (...), -$3" at the end of the close-candle
# line, after "(risk $3 / reward +$6)" which must NOT be mistaken for it.
# Coin/direction come from the verdict itself; amount from the SL/TP HIT
# marker on the same line). Without this, #81's SL close was never parsed
# and the sync kept ABORTing on the equity guard.
for m in re.finditer(r'TRADE #(\d+)\s+CLOSED\s+(TP|SL)\s+[—\-–]\s+(\w+)\s+(LONG|SHORT)\s*:', text):
    n = int(m.group(1))
    if n not in existing and n not in found:
        _line_end = text.find('\n', m.start())
        _line = text[m.start():_line_end if _line_end != -1 else m.start() + 3000]
        _amt = re.search(rf'{m.group(2)} HIT[^$\n]{{0,80}}?([+-]\$[\d.]+)', _line)
        if _amt:
            found[n] = (n, cur_ver, m.group(3), m.group(4), m.group(2), float(_amt.group(1).replace("$", "").replace("+", "")), close_date(text, m, n))
# Newest verdict format "TRADE #N OPENED + CLOSED TP|SL -$X — COIN LONG|SHORT, trigger ..."
# (#82, 10 Dec 2026 — coin/direction now AFTER the amount, separated by "—",
# not before OPENED as in #64's form. The #64 pattern needs COIN DIR before
# OPENED, so this form matched nothing and the sync kept ABORTing on the
# equity guard). Amount is on the same line, right after TP|SL.
for m in re.finditer(r'TRADE #(\d+)\s+OPENED\s*\+\s*CLOSED\s+(TP|SL)\s+([+-]\$[\d.]+)\s*[—\-–]\s+(\w+)\s+(LONG|SHORT)', text):
    n = int(m.group(1))
    if n not in existing and n not in found:
        found[n] = (n, cur_ver, m.group(4), m.group(5), m.group(2), float(m.group(3).replace("$", "").replace("+", "")), close_date(text, m, n))
# Newest verdict format "TRADE #N CLOSED TP|SL ±$X: TP|SL HIT on entry candle
# HH:MM (...)" (#86, 11 Dec 2026, first Hybrid-3R trade — amount right after
# TP|SL then a colon, no coin/direction anywhere on the close line; coin+
# direction recovered from the "TRADE #N OPEN (...): COIN LONG|SHORT" line).
# Without this, #86's SL close was never parsed and the sync kept ABORTing
# on the equity guard.
for m in re.finditer(r'TRADE #(\d+)\s+CLOSED\s+(TP|SL)\s+([+-]\$[\d.]+)\s*:', text):
    n = int(m.group(1))
    if n not in existing and n not in found:
        cd = (re.search(rf'TRADE #{n}\s+OPEN\b[^\n]{{0,80}}?(\w+)\s+(LONG|SHORT)', text)
              or re.search(rf'TRADE #{n}\s+OPENED\b[^\n]{{0,80}}?(\w+)\s+(LONG|SHORT)', text)
              or re.search(rf'POST-MORTEM #{n}\s+\((\w+)\s+(LONG|SHORT)', text))
        if cd:
            found[n] = (n, cur_ver, cd.group(1), cd.group(2), m.group(2), float(m.group(3).replace("$", "").replace("+", "")), close_date(text, m, n))
# Newest verdict format "TRADE #N CLOSED TP|SL SIDE|BEAR|BULL COIN LONG|SHORT:
# trigger ... PNL ±$X, equity $Y" (#87, 11 Dec 2026 — Hybrid-3R regime word
# between TP|SL and coin, amount later on the line as "PNL -$3"). Without
# this, #87's SL close was never parsed; worse, the equity guard read the
# stale $101.50 from the 21:23 PNL report line prepended above the 21:41
# scan, so the sync pushed a dashboard missing #87 instead of aborting.
for m in re.finditer(r'TRADE #(\d+)\s+CLOSED\s+(TP|SL)\s+(?:SIDE|BEAR|BULL)\s+(\w+)\s+(LONG|SHORT)\s*:', text):
    n = int(m.group(1))
    if n not in existing and n not in found:
        _line_end = text.find('\n', m.start())
        _line = text[m.start():_line_end if _line_end != -1 else m.start() + 3000]
        _amt = re.search(r'PNL\s+([+-]\$[\d.]+)', _line)
        if _amt:
            found[n] = (n, cur_ver, m.group(3), m.group(4), m.group(2), float(_amt.group(1).replace("$", "").replace("+", "")), close_date(text, m, n))
# Newest verdict format "TRADE #N SIDE|BEAR|BULL COIN LONG|SHORT CLOSED TP|SL ±$X"
# (#89, 12 Dec 2026 — regime word right after the trade number, before
# coin/direction, "CLOSED" after direction. Without this, #89's SL close
# was never parsed and the sync kept ABORTing on the equity guard.)
for m in re.finditer(r'TRADE #(\d+)\s+(?:SIDE|BEAR|BULL)\s+(\w+)\s+(LONG|SHORT)\s+CLOSED\s+(TP|SL)\s+([+-]\$[\d.]+)', text):
    n = int(m.group(1))
    if n not in existing and n not in found:
        found[n] = (n, cur_ver, m.group(2), m.group(3), m.group(4), float(m.group(5).replace("$", "").replace("+", "")), close_date(text, m, n))
# Newest verdict format "TRADE #N COIN LONG|SHORT TP|SL HIT ±$X"
# (#94, 13 Dec 2026 — no "CLOSED" word; scan header writes TP HIT.
# Without this, #94's TP close was never parsed and the sync kept
# ABORTing on the equity guard.)
for m in re.finditer(r'TRADE #(\d+)\s+(\w+)\s+(LONG|SHORT)\s+(TP|SL)\s+HIT\s+([+-]\$[\d.]+)', text):
    n = int(m.group(1))
    if n not in existing and n not in found:
        found[n] = (n, cur_ver, m.group(2), m.group(3), m.group(4), float(m.group(5).replace("$", "").replace("+", "")), close_date(text, m, n))
# Newest verdict format "TRADE #N SIDE|BEAR|BULL COIN LONG|SHORT TP|SL HIT ±$X"
# (#95, 14 Dec 2026 — regime word between trade number and coin, as in #89,
# but TP HIT instead of CLOSED TP, as in #94. Without this, #95's TP close
# was never parsed and the sync kept ABORTing on the equity guard.)
for m in re.finditer(r'TRADE #(\d+)\s+(?:SIDE|BEAR|BULL)\s+(\w+)\s+(LONG|SHORT)\s+(TP|SL)\s+HIT\s+([+-]\$[\d.]+)', text):
    n = int(m.group(1))
    if n not in existing and n not in found:
        found[n] = (n, cur_ver, m.group(2), m.group(3), m.group(4), float(m.group(5).replace("$", "").replace("+", "")), close_date(text, m, n))
# Newest verdict format "#N SIDE|BEAR|BULL COIN LONG|SHORT (entry ...) TP|SL
# HIT on HH:MM candle (...), ±$X" and header "1 closed (#N SIDE COIN LONG|SHORT
# TP|SL ±$X)" (#102, 15 Dec 2026 — no "TRADE" prefix and no "CLOSED" word next
# to the trade number. Without this, #102's SL close was never parsed and the
# sync kept ABORTing on the equity guard.)
for m in re.finditer(r'#(\d+)\s+(?:SIDE|BEAR|BULL)\s+(\w+)\s+(LONG|SHORT)\s+\([^)]*\)\s+(TP|SL)\s+HIT\s+on\s+(\d{2}):(\d{2})\s+candle[^$\n]{0,120}?([+-]\$[\d.]+)', text):
    n = int(m.group(1))
    if n not in existing and n not in found:
        _hh, _mm = int(m.group(5)), int(m.group(6))
        _now = datetime.now(WIB)
        _d = _now.strftime("%Y-%m-%d") if (_hh, _mm) <= (_now.hour, _now.minute) else (_now - timedelta(days=1)).strftime("%Y-%m-%d")
        found[n] = (n, cur_ver, m.group(2), m.group(3), m.group(4), float(m.group(7).replace("$", "").replace("+", "")), _d)
for m in re.finditer(r'\d+\s+closed\s+\(#(\d+)\s+(?:SIDE|BEAR|BULL)\s+(\w+)\s+(LONG|SHORT)\s+(TP|SL)\s+([+-]\$[\d.]+)\)', text):
    n = int(m.group(1))
    if n not in existing and n not in found:
        found[n] = (n, cur_ver, m.group(2), m.group(3), m.group(4), float(m.group(5).replace("$", "").replace("+", "")), close_date(text, m, n))
# Newest format: header "1 closed (#N TP|SL ±$X)" with no coin/regime, body
# "OPEN #N COIN LONG|SHORT TP|SL HIT on HH:MM candle (...), ±$X", and the
# segment log "trade #N SIDE|BEAR|BULL COIN LONG|SHORT TP|SL ±$X (entry ...,
# TP|SL ... hit HH:MM ...)" (#103, 16 Dec 2026 — none of the earlier patterns
# matched, so the sync ABORTed on the equity guard). Parse the segment-log
# form (it carries coin/direction/result/amount; OPEN trades write "OPEN"
# instead of TP|SL there, so they cannot match), date from its hit time.
for m in re.finditer(r'trade #(\d+)\s+(?:SIDE|BEAR|BULL)\s+(\w+)\s+(LONG|SHORT)\s+(TP|SL)\s+([+-]\$[\d.]+)\s*\(entry', text):
    n = int(m.group(1))
    if n not in existing and n not in found:
        _hit = re.search(r'hit (\d{2}):(\d{2})', text[m.end():m.end() + 300])
        if _hit:
            _hh, _mm = int(_hit.group(1)), int(_hit.group(2))
            _now = datetime.now(WIB)
            _d = _now.strftime("%Y-%m-%d") if (_hh, _mm) <= (_now.hour, _now.minute) else (_now - timedelta(days=1)).strftime("%Y-%m-%d")
        else:
            _d = close_date(text, m, n)
        found[n] = (n, cur_ver, m.group(2), m.group(3), m.group(4), float(m.group(5).replace("$", "").replace("+", "")), _d)
# Newest format: segment log is now a single entry "#N SIDE|BEAR|BULL COIN
# LONG|SHORT TP|SL ±$X (trig HH:MM WIB ..., SL|TP hit HH:MM candle ...)"
# and header "CLOSE #N BEAR COIN LONG|SHORT TP|SL ±$X" (#109, 17 Dec 2026 —
# no "trade" prefix and "(trig" instead of "(entry", so the #103 segment
# pattern missed it and the sync ABORTed on the equity guard).
for m in re.finditer(r'#(\d+)\s+(?:SIDE|BEAR|BULL)\s+(\w+)\s+(LONG|SHORT)\s+(TP|SL)\s+([+-]\$[\d.]+)\s*\((?:trig|entry|closed)', text):
    n = int(m.group(1))
    if n not in existing and n not in found:
        _hit = re.search(r'hit (\d{2}):(\d{2})', text[m.end():m.end() + 300])
        if _hit:
            _hh, _mm = int(_hit.group(1)), int(_hit.group(2))
            _now = datetime.now(WIB)
            _d = _now.strftime("%Y-%m-%d") if (_hh, _mm) <= (_now.hour, _now.minute) else (_now - timedelta(days=1)).strftime("%Y-%m-%d")
        else:
            _d = close_date(text, m, n)
        found[n] = (n, cur_ver, m.group(2), m.group(3), m.group(4), float(m.group(5).replace("$", "").replace("+", "")), _d)
# Newest format: segment log "#N SIDE|BEAR|BULL COIN LONG|SHORT CLOSED TP|SL
# ±$X trig HH:MM ..." and header "CLOSED #N SIDE COIN LONG|SHORT TP|SL ±$X"
# (#115, 19 Dec 2026 — "CLOSED" between direction and TP|SL, no parenthesis,
# so the #109 segment pattern missed it and the sync ABORTed on the equity
# guard). Date from the "TP|SL hit HH:MM" later on the same segment line.
for m in re.finditer(r'#(\d+)\s+(?:SIDE|BEAR|BULL)\s+(\w+)\s+(LONG|SHORT)\s+CLOSED\s+(TP|SL)\s+([+-]\$[\d.]+)', text):
    n = int(m.group(1))
    if n not in existing and n not in found:
        _hit = re.search(r'hit (\d{2}):(\d{2})', text[m.end():m.end() + 400])
        if _hit:
            _hh, _mm = int(_hit.group(1)), int(_hit.group(2))
            _now = datetime.now(WIB)
            _d = _now.strftime("%Y-%m-%d") if (_hh, _mm) <= (_now.hour, _now.minute) else (_now - timedelta(days=1)).strftime("%Y-%m-%d")
        else:
            _d = close_date(text, m, n)
        found[n] = (n, cur_ver, m.group(2), m.group(3), m.group(4), float(m.group(5).replace("$", "").replace("+", "")), _d)
new = [found[k] for k in sorted(found)]
if new:
    trades.extend(new)
    trades.sort(key=lambda t: t[0])
    json.dump([list(t) for t in trades], open(os.path.join(BASE, "trades.json"), "w"), indent=1)

# --- verify equity against tracker ---
eq = 100.0
for t in trades:
    eq = round(eq + t[5], 2)
# Tracker trade-close lines read "Equity $X -> $Y" or "Equity $X → $Y"
# (X = before, Y = after); a plain "Equity $X" (verdict lines) means X is current.
# The tracker is newest-first, so the FIRST "Equity $" match in the file is
# the latest entry — but the old code tried the arrow pattern first across the
# WHOLE file, so a newer plain-equity verdict line (e.g. #51's close) was
# ignored in favour of an older arrow line (#50's close), aborting the sync.
# Fix: one combined search — first match in the file wins; use group 2 (Y)
# when the arrow form matched, else group 1 (plain current equity).
# Case-insensitive: newest scan headers write "EQUITY $X" in caps, and
# verdict lines write "equity $X" lowercase — a case-sensitive search
# skipped both and fell through to a stale "Equity $134.50" line in an
# older NEXT RUN block (21:56 WIB 3 Dec abort on trade #61).
m = re.search(r'Equity \$(\d+(?:\.\d+)?)(?: (?:->|→) \$(\d+(?:\.\d+)?))?', text, re.IGNORECASE)
if m:
    tracker_eq = float(m.group(2) if m.group(2) else m.group(1))
else:
    tracker_eq = None
# The 4-hour PNL report line is prepended ABOVE newer scan entries, so the
# first "equity $" in the file can be stale (21:23 report $101.50 above the
# 21:41 scan closing #87 at $98.50 — guard passed and pushed wrong data).
# The scan's "Overall challenge: N trades closed, ..., equity $X" line is
# written by the monitor itself at each scan; prefer its first occurrence.
_oc = re.search(r'Overall challenge:\s*\d+ trades closed,[^\n]{0,80}?equity \$(\d+(?:\.\d+)?)', text, re.IGNORECASE)
if _oc:
    tracker_eq = float(_oc.group(1))
print(f"trades={len(trades)} new={len(new)} computed_equity=${eq:.2f} tracker_equity=${tracker_eq}")
if tracker_eq is not None and abs(eq - tracker_eq) > 0.005:
    print(f"ABORT: computed equity ${eq:.2f} != tracker ${tracker_eq:.2f} — not pushing")
    sys.exit(1)

# --- status: open position? cooldown? ---
now = datetime.now(WIB)
meta = {"updatedAt": now.strftime("%Y-%m-%dT%H:%M:%S+07:00"),
        "updatedLabel": now.strftime("%d %b %Y, %H:%M WIB")}
_open_all = list(re.finditer(r'TRADE #(\d+)\s+OPEN\b[^\n]{0,120}?(\w+)\s+(LONG|SHORT)', text))
# Monitor phrasings for an open trade (Dec 2026): "TRADE #70 STILL OPEN — DOGE LONG",
# "TRADE #70 DOGE LONG OPEN (...)" and "TRADE #70 OPENED — DOGE LONG". The old
# pattern only matched "TRADE #N OPEN <COIN> <DIR>" and missed #70 entirely,
# leaving the dashboard FLAT while #70 was open. (Fix 8 Dec 2026.)
_open_all += list(re.finditer(r'TRADE #(\d+)\s+STILL OPEN\b[^\n]{0,60}?(\w+)\s+(LONG|SHORT)', text))
_open_all += list(re.finditer(r'TRADE #(\d+)\s+(\w+)\s+(LONG|SHORT)\s+(?:STILL\s+)?OPEN\b', text))
_open_all += list(re.finditer(r'TRADE #(\d+)\s+OPENED\b[^\n]{0,60}?(\w+)\s+(LONG|SHORT)', text))
_close_all = [int(m.group(1)) for m in re.finditer(r'TRADE #(\d+)\s+CLOSED\s+(TP|SL)', text, re.IGNORECASE)]
# Same "OPENED + CLOSED" verdict form as above (#64) — otherwise the newest
# closed trade is invisible to the FLAT/OPEN decision.
_close_all += [int(m.group(1)) for m in re.finditer(r'TRADE #(\d+)\s+\w+\s+(?:LONG|SHORT)\s+OPENED\s*\+\s*CLOSED\s+(?:TP|SL)', text, re.IGNORECASE)]
# Newest verdict form "TRADE #N OPENED + CLOSED TP|SL" (#82, 10 Dec 2026 —
# coin/direction after the amount). Without this, the OPENED pattern above
# would mark #82 as still OPEN and the dashboard would show a phantom
# open position.
_close_all += [int(m.group(1)) for m in re.finditer(r'TRADE #(\d+)\s+OPENED\s*\+\s*CLOSED\s+(?:TP|SL)', text, re.IGNORECASE)]
# "TRADE #N SIDE|BEAR|BULL COIN LONG|SHORT CLOSED TP|SL" form (#89, 12 Dec
# 2026) — without this the OPENED line for #89 wins and the dashboard
# shows a phantom open position after the close.
_close_all += [int(m.group(1)) for m in re.finditer(r'TRADE #(\d+)\s+(?:SIDE|BEAR|BULL)\s+\w+\s+(?:LONG|SHORT)\s+CLOSED\s+(?:TP|SL)', text, re.IGNORECASE)]
# "TRADE #N COIN LONG|SHORT TP|SL HIT" form (#94, 13 Dec 2026) — without
# this the STILL OPEN line for #94 wins and the dashboard shows a phantom
# open position after the close.
_close_all += [int(m.group(1)) for m in re.finditer(r'TRADE #(\d+)\s+\w+\s+(?:LONG|SHORT)\s+(?:TP|SL)\s+HIT\b', text, re.IGNORECASE)]
# "TRADE #N SIDE|BEAR|BULL COIN LONG|SHORT TP|SL HIT" form (#95, 14 Dec 2026).
_close_all += [int(m.group(1)) for m in re.finditer(r'TRADE #(\d+)\s+(?:SIDE|BEAR|BULL)\s+\w+\s+(?:LONG|SHORT)\s+(?:TP|SL)\s+HIT\b', text, re.IGNORECASE)]
# "#N SIDE|BEAR|BULL COIN LONG|SHORT (...) TP|SL HIT on HH:MM candle" and
# header "1 closed (#N SIDE COIN LONG|SHORT TP|SL ±$X)" forms (#102, 15 Dec
# 2026) — without these the OPEN line for #102 wins and the dashboard shows a
# phantom open position after the close.
_close_all += [int(m.group(1)) for m in re.finditer(r'#(\d+)\s+(?:SIDE|BEAR|BULL)\s+\w+\s+(?:LONG|SHORT)\s+\([^)]*\)\s+(?:TP|SL)\s+HIT\s+on\s+\d{2}:\d{2}\s+candle', text)]
_close_all += [int(m.group(1)) for m in re.finditer(r'\d+\s+closed\s+\(#(\d+)\s+(?:SIDE|BEAR|BULL)\s+\w+\s+(?:LONG|SHORT)\s+(?:TP|SL)\s+[+-]\$[\d.]+\)', text)]
# "CLOSE #N SIDE|BEAR|BULL COIN LONG|SHORT TP|SL ±$X" header and segment-log
# "#N SIDE|BEAR|BULL COIN LONG|SHORT TP|SL ±$X (trig ...)" forms (#109,
# 17 Dec 2026) — without these the OPEN line for #109 wins and the dashboard
# shows a phantom open position after the close.
_close_all += [int(m.group(1)) for m in re.finditer(r'CLOSE #(\d+)\s+(?:SIDE|BEAR|BULL)\s+\w+\s+(?:LONG|SHORT)\s+(?:TP|SL)\s+[+-]\$[\d.]+', text)]
_close_all += [int(m.group(1)) for m in re.finditer(r'#(\d+)\s+(?:SIDE|BEAR|BULL)\s+\w+\s+(?:LONG|SHORT)\s+(?:TP|SL)\s+[+-]\$[\d.]+\s*\((?:trig|entry|closed)', text)]
# "#N SIDE|BEAR|BULL COIN LONG|SHORT CLOSED TP|SL ±$X" segment form (#115,
# 19 Dec 2026) — without this the OPEN line for #115 wins and the dashboard
# shows a phantom open position after the close.
_close_all += [int(m.group(1)) for m in re.finditer(r'#(\d+)\s+(?:SIDE|BEAR|BULL)\s+\w+\s+(?:LONG|SHORT)\s+CLOSED\s+(?:TP|SL)\s+[+-]\$[\d.]+', text)]
# Posisi open = trade OPEN bernomor tertinggi yang belum ada CLOSED bernomor >= itu.
# JANGAN pakai re.search pertama: baris log forward-test menulis trade kronologis
# #37..#45, jadi CLOSED pertama yang ketemu selalu #37 dan posisi tak pernah jadi FLAT.
open_m = max(_open_all, key=lambda m: int(m.group(1))) if _open_all else None
closed_n = max(_close_all) if _close_all else None
op = None
if open_m and (closed_n is None or int(open_m.group(1)) > closed_n):
    meta["status"] = f"OPEN #{open_m.group(1)} {open_m.group(2)} {open_m.group(3)}"
    _n, _coin, _dir = int(open_m.group(1)), open_m.group(2), open_m.group(3)
    # Detail entry/SL/TP — angka mentah float64, TANPA pembulatan (bar harus presisi,
    # coin kecil seperti DOGE punya 5-7 desimal; pembulatan merusak posisi bar).
    det = re.search(r'TRADE #%d\s+OPEN\b[^A-Z]{0,10}?%s\s+%s\s+entry\s+([\d.]+),\s*SL\s+([\d.]+),\s*TP\s+([\d.]+)' % (_n, _coin, _dir), text)
    if not det:
        # "TRADE #70 DOGE LONG OPEN (entry 0.04827, SL 0.0481252, TP 0.0485596)"
        det = re.search(r'TRADE #%d\s+%s\s+%s\s+(?:STILL\s+)?OPEN\s*\(entry\s+([\d.]+),\s*SL\s+([\d.]+),\s*TP\s+([\d.]+)' % (_n, _coin, _dir), text)
    if not det:
        # "LIVE TRADE #77 OPENED — XRP SHORT, trigger 14:20, entry 0.7986
        # (open of 14:25), SL 0.800996, TP 0.793808, STILL OPEN ..."
        # (9 Dec 2026 — the monitor's newest open-trade phrasing; without
        # this the dashboard showed OPEN #77 with no entry/SL/TP panel.)
        det = re.search(r'TRADE #%d\s+OPENED\b[^\n]{0,200}?%s\s+%s[^\n]{0,200}?entry\s+([\d.]+)\s*\(open of \d{2}:\d{2}\),\s*SL\s+([\d.]+),\s*TP\s+([\d.]+)' % (_n, _coin, _dir), text)
    if det:
        op = {"n": _n, "coin": _coin, "dir": _dir,
              "entry": float(det.group(1)), "sl": float(det.group(2)), "tp": float(det.group(3)),
              "openedAt": ""}
        _tm = re.search(r"OPEN_POSITION\s*\(\s*[\"']%sUSDT[\"'],\s*%d,\s*[\"']%s[\"'],\s*[\d.]+,\s*[\d.]+,\s*[\d.]+,\s*[\"'](\d{2}:\d{2})[\"']" % (_coin, _n, _dir), text)
        if _tm:
            op["openedAt"] = _tm.group(1) + " WIB"
        else:
            _tm2 = re.search(r'TRADE #%d\s+OPEN\s*\([^)]*?trigger\s+(\d{2}:\d{2})' % _n, text)
            if _tm2:
                op["openedAt"] = _tm2.group(1) + " WIB"
            else:
                # "TRADE #70 DOGE LONG OPEN (entry ..., entry candle 07:50)"
                _tm3 = re.search(r'TRADE #%d\s+%s\s+%s\s+(?:STILL\s+)?OPEN\s*\([^)]*?entry candle\s+(\d{2}:\d{2})' % (_n, _coin, _dir), text)
                if _tm3:
                    op["openedAt"] = _tm3.group(1) + " WIB"
else:
    meta["status"] = "FLAT"
meta["openPosition"] = op
# Cooldown: take the NEWEST cooldown statement (tracker is newest-first).
# Phrasings changed over time: "M4 COOLDOWN STARTS ... until HH:MM WIB"
# (7 Dec era), "M4 COOLDOWN ACTIVE HH:MM–HH:MM WIB" / "ACTIVE until HH:MM
# WIB", and "M4 COOLDOWN ENDED/EXPIRED HH:MM WIB" once it lapses. The old
# code took the first STARTS match anywhere in the file, which was a stale
# 7 Dec line (until 22:55 WIB) long after that cooldown had ended — the
# dashboard kept carrying a phantom cooldown. (Fix 9 Dec 2026.)
_cd_stmts = []
# Case-insensitive: newest scans write "M4 cooldown ACTIVE until HH:MM WIB"
# (lowercase "cooldown", #109, 17 Dec 2026) — a case-sensitive search fell
# through to the stale expired 04:50 WIB statement.
for _m in re.finditer(r'M4 COOLDOWN (?:STARTS[^\n]{0,80}?until|RE-ARMED[^\n]{0,40}?until|ACTIVE until|ACTIVE \d{2}:\d{2}[–\-])\s*(\d{2}:\d{2})\s*WIB', text, re.IGNORECASE):
    _cd_stmts.append((_m.start(), _m.group(1)))
for _m in re.finditer(r'M4 COOLDOWN (?:ENDED|EXPIRED)[^\n]{0,40}?(\d{2}:\d{2})\s*WIB', text, re.IGNORECASE):
    _cd_stmts.append((_m.start(), None))
if _cd_stmts:
    _cd_stmts.sort()
    if _cd_stmts[0][1]:
        meta["cooldownUntil"] = _cd_stmts[0][1] + " WIB"
# no-op if no new trades and status/cooldown unchanged (avoids timestamp-only commits)
try:
    prev = json.load(open(os.path.join(BASE, "meta.json")))
except Exception:
    prev = {}
if not new and prev.get("status") == meta["status"] and prev.get("cooldownUntil") == meta.get("cooldownUntil") and prev.get("openPosition") == meta.get("openPosition"):
    print("no changes — nothing to push")
    sys.exit(0)
json.dump(meta, open(os.path.join(BASE, "meta.json"), "w"), indent=1)

# --- rebuild + push if changed ---
r = run("python3 build.py")
print(r.stdout.strip())
if r.returncode != 0:
    print("build failed:", r.stderr[-500:]); sys.exit(1)
r = run("git add -A && git diff --cached --quiet")
if r.returncode == 0:
    print("no changes — nothing to push")
    sys.exit(0)
r = run("git commit -m 'dashboard sync: %d trades, equity $%.2f (%s)'" % (len(trades), eq, now.strftime("%H:%M WIB")))
print(r.stdout.strip().splitlines()[-1] if r.stdout.strip() else "")
run("git pull --rebase origin main")
r = run("git push origin main")
print(r.stdout.strip() or r.stderr.strip())
print("pushed OK" if r.returncode == 0 else "PUSH FAILED")
sys.exit(0 if r.returncode == 0 else 1)
