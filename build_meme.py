#!/usr/bin/env python3
"""Build memecoin dashboard (meme.html + meme_data.json) for zupin.tech.
Data NYATA saja: state.json + equity_history.json dari ~/workspace/memecoin-paper-trading/.
- Verifikasi: cash + Σ size posisi open (harga entry) + Σ PNL trade tutup
  harus == $100 (identitas pembukuan). Equity tampil = state.equity (MTM
  harga live dari scan_meme.py). ABORT kalau pembukuan tidak cocok.
- Equity curve digambar dari equity_history.json (titik nyata saja).
  Dengan 0 trade, kurvanya 1 titik datar di $100 — itu yang benar, bukan proyeksi.
- Tidak ada trade palsu, tidak ada harga karangan.
Outputs: meme.html + meme_data.json di repo ini.
"""
import json
import os
import shutil
from datetime import datetime, timezone, timedelta

WIB = timezone(timedelta(hours=7))
BASE = os.path.dirname(os.path.abspath(__file__))
MEME = "/home/hatch/workspace/memecoin-paper-trading"
TARGET = 1000.0
START = 100.0

state = json.load(open(os.path.join(MEME, "state.json")))
eq_hist = json.load(open(os.path.join(MEME, "equity_history.json")))
closed = state.get("closed_trades", [])
positions = state.get("positions", [])

# --- verifikasi equity: pembukuan state harus konsisten (tanpa harga live) ---
# Identitas akuntansi, deterministik dan tidak butuh harga live:
#   cash + Σ size posisi open (di harga entry) == 100 + Σ PNL trade tutup
# PNL trade tutup SUDAH ada di dalam cash (hasil jualan masuk cash saat trade
# ditutup) — jadi jangan ditambah lagi ke cash. Rumus 22:59 WIB sempat salah
# di sini (cash + open + PNL) dan double-count PNL: BADEND TP 29 Nov 23:56
# WIB menghitung $119,47 + $19,47 = $138,94. Rumus yang benar di bawah ini.
# Equity TAMPIL diambil dari state.equity — itu sudah MTM dari harga live
# Dexscreener yang dihitung scan_meme.py tiap run.
book = float(state.get("cash", 0)) + sum(p.get("size_usd", 0) for p in positions)
book_target = START + sum(t.get("pnl", 0) for t in closed)
# Bandingkan nilai MENTAH dengan toleransi $0,01 — membulatkan dulu ke 2 desimal
# sebelum membandingkan justru menimbulkan false mismatch: 30 Nov 09:11 WIB
# selisih mentah cuma $0,0011 tapi hasil bulat $101,86 vs $101,87 (> toleransi
# $0,005). Toleransi 1 sen tidak mengubah apa pun yang tampil — equity yang
# ditampilkan tetap dari state.equity, cek ini hanya sanity pembukuan.
assert abs(book - book_target) < 0.01, f"bookkeeping mismatch: cash+open ${book:.2f} vs start+closed PNL ${book_target:.2f}"
if "equity" not in state:
    raise SystemExit("state.json tidak punya equity — abort, jangan tampilkan angka karangan")
eq = float(state["equity"])

def fmt_price(p):
    """Harga tampil sebagai desimal biasa ($0.00003999), bukan notasi ilmiah
    ($3.999e-05) — format `.8g` Python mengubah harga kecil jadi ilmiah dan
    tidak terbaca di dashboard. Maks 10 desimal, nol trailing dibuang."""
    if p is None:
        return "&ndash;"
    p = float(p)
    if p == 0:
        return "$0"
    s = f"{p:.10f}".rstrip("0").rstrip(".")
    if s in ("0", "-0", ""):
        s = f"{p:.2e}"
    return "$" + s
peak = float(state.get("peak_equity", eq))

# --- trades untuk dashboard (urut nomor) ---
rows_data = []
eq_run = START
for t in sorted(closed, key=lambda x: x.get("no", 0)):
    eq_run = round(eq_run + t.get("pnl", 0), 2)
    res = {"closed_tp": "TP", "closed_sl": "SL", "closed_timestop": "TIME", "closed_be": "BE"}.get(t.get("status", ""), t.get("status", ""))
    rows_data.append({
        "n": t.get("no"), "coin": t.get("symbol"), "mint": t.get("mint"),
        "entry": t.get("entry"), "exit": t.get("exit_price"),
        "size": t.get("size_usd"), "result": res, "pnl": round(t.get("pnl", 0), 2),
        "eq": eq_run, "date": t.get("exit_date", t.get("entry_date", "")),
        "url": f"https://dexscreener.com/solana/{t.get('pair', '')}" if t.get("pair") else "",
    })
wins = sum(1 for t in rows_data if t["result"] == "TP")
losses = sum(1 for t in rows_data if t["result"] in ("SL", "TIME"))
n_tr = len(rows_data)
avg_win = round(sum(t["pnl"] for t in rows_data if t["pnl"] > 0) / wins, 2) if wins else 0.0
avg_loss = round(sum(t["pnl"] for t in rows_data if t["pnl"] < 0) / losses, 2) if losses else 0.0
ev = round(sum(t["pnl"] for t in rows_data) / n_tr, 2) if n_tr else 0.0

# --- equity curve dari equity_history.json (titik nyata saja) ---
curve = [(p.get("timestamp", ""), float(p.get("equity", START))) for p in eq_hist]
if not curve:
    curve = [("", START)]
eqs = [e for _, e in curve]
emin = min(90.0, min(eqs) - 10)
emax = max(110.0, max(eqs) + 10)

# --- coins traded (distinct, dari trade tutup + posisi open) ---
coins = {}
for t in rows_data:
    c = coins.setdefault(t["coin"], {"coin": t["coin"], "mint": t.get("mint", ""), "n": 0, "w": 0, "l": 0, "pnl": 0.0})
    c["n"] += 1
    if t["result"] == "TP":
        c["w"] += 1
    else:
        c["l"] += 1
    c["pnl"] = round(c["pnl"] + t["pnl"], 2)
for p in positions:
    c = coins.setdefault(p.get("symbol"), {"coin": p.get("symbol"), "mint": p.get("mint", ""), "n": 0, "w": 0, "l": 0, "pnl": 0.0})
    c["n"] += 1
coins_list = sorted(coins.values(), key=lambda c: -c["pnl"])

now = datetime.now(WIB)
data = {
    "updatedAt": now.strftime("%Y-%m-%dT%H:%M:%S+07:00"),
    "updatedLabel": now.strftime("%d %b %Y, %H:%M WIB"),
    "equity": eq, "peak": peak, "target": TARGET, "start": START,
    "trades": rows_data,
    "wins": wins, "losses": losses,
    "avgWin": avg_win, "avgLoss": avg_loss, "ev": ev,
    "status": "FLAT" if not positions else f"OPEN {len(positions)} posisi",
    "openPositions": [{
        "n": p.get("no"), "coin": p.get("symbol"), "mint": p.get("mint"),
        "entry": p.get("entry"), "size": p.get("size_usd"),
        "sl": round(p["entry"] * 0.65, 10) if p.get("entry") else None,
        "tp": round(p["entry"] * 2.0, 10) if p.get("entry") else None,
        "openedAt": p.get("entry_date", ""),
    } for p in positions],
    "equityCurve": [{"t": t, "equity": e} for t, e in curve],
    "coinsTraded": coins_list,
    "deadline": "29 Des 2026",
    "strategy": "v3",
}
json.dump(data, open(os.path.join(BASE, "meme_data.json"), "w"), indent=1)

# ---- SVG equity curve ----
W, H, PL, PR, PT, PB = 960, 320, 52, 18, 22, 32
def X(i):
    if len(curve) <= 1:
        return PL + (W - PL - PR) / 2
    return PL + i / (len(curve) - 1) * (W - PL - PR)
def Y(e):
    return PT + (emax - e) / (emax - emin) * (H - PT - PB)
if len(curve) <= 1:
    e0 = curve[0][1]
    pts = f"{PL:.1f},{Y(e0):.1f} {W-PR:.1f},{Y(e0):.1f}"
    area = f"{PL:.1f},{Y(e0):.1f} {W-PR:.1f},{Y(e0):.1f} {W-PR:.1f},{Y(emin):.1f} {PL:.1f},{Y(emin):.1f}"
    peak_i, peak_e = 0, e0
else:
    pts = " ".join(f"{X(i):.1f},{Y(e):.1f}" for i, (_, e) in enumerate(curve))
    area = f"{X(0):.1f},{Y(curve[0][1]):.1f} " + pts + f" {X(len(curve)-1):.1f},{Y(emin):.1f} {X(0):.1f},{Y(emin):.1f}"
    peak_i, peak_e = max(enumerate(curve), key=lambda p: p[1][1])
    peak_i = peak_i
    peak_e = peak_e[1]
grid = ""
for gv in sorted(set([round(emin), 100, round((emin+emax)/2), round(emax)])):
    if emin <= gv <= emax:
        grid += (f'<line x1="{PL}" y1="{Y(gv):.1f}" x2="{W-PR}" y2="{Y(gv):.1f}" stroke="#1e242e" stroke-width="1"/>'
                 f'<text x="{PL-8}" y="{Y(gv)+4:.1f}" text-anchor="end" font-size="11" fill="#5c6675">${gv}</text>')
svg = f'''<svg viewBox="0 0 {W} {H}" style="width:100%;height:auto;display:block" role="img" aria-label="Kurva equity memecoin">
<defs><linearGradient id="ag" x1="0" y1="0" x2="0" y2="1">
<stop offset="0%" stop-color="#0ecb81" stop-opacity="0.25"/><stop offset="100%" stop-color="#0ecb81" stop-opacity="0"/>
</linearGradient></defs>
{grid}
<line x1="{PL}" y1="{Y(100):.1f}" x2="{W-PR}" y2="{Y(100):.1f}" stroke="#3a4350" stroke-width="1" stroke-dasharray="4 4"/>
<polygon points="{area}" fill="url(#ag)"/>
<polyline points="{pts}" fill="none" stroke="#0ecb81" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>
<circle cx="{X(peak_i):.1f}" cy="{Y(peak_e):.1f}" r="4.5" fill="#0ecb81" stroke="#0b0e11" stroke-width="2"/>
<text x="{X(peak_i):.1f}" y="{Y(peak_e)-12:.1f}" text-anchor="middle" font-size="12" font-weight="600" fill="#0ecb81">${peak_e:.2f}</text>
<text x="{PL}" y="{H-8}" font-size="11" fill="#5c6675">29 Nov 2026 &middot; titik nol</text>
<text x="{W-PR}" y="{H-8}" font-size="11" fill="#5c6675" text-anchor="end">{n_tr} trade</text>
</svg>'''

def fmt_date(iso):
    if not iso:
        return "&ndash;"
    y, m, d = iso.split("-")
    return f"{int(d)} {['Jan','Feb','Mar','Apr','Mei','Jun','Jul','Agu','Sep','Okt','Nov','Des'][int(m)-1]}"

if rows_data:
    rows_html = ""
    for t in reversed(rows_data):
        cls = "win" if t["result"] == "TP" else ("neutral" if t["result"] == "BE" else "loss")
        sign = "+" if t["pnl"] > 0 else "-" if t["pnl"] < 0 else ""
        link = f'<a href="https://dexscreener.com/solana/{t["mint"]}" target="_blank" rel="noopener" style="color:var(--blu)">Dexscreener &nearr;</a>' if t.get("mint") else "&ndash;"
        rows_html += (f'<tr><td class="num">{t["n"]}</td><td class="mono">{fmt_date(t["date"])}</td><td>{t["coin"]}</td>'
                      f'<td class="num mono">{fmt_price(t["entry"])}</td><td class="num mono">{fmt_price(t["exit"])}</td>'
                      f'<td class="num">${t["size"]:.2f}</td>'
                      f'<td><span class="pill {cls}">{t["result"]}</span></td>'
                      f'<td class="num {cls}">{sign}${abs(t["pnl"]):.2f}</td><td class="num">${t["eq"]:.2f}</td><td>{link}</td></tr>\n')
else:
    rows_html = '<tr><td colspan="10" class="mut" style="text-align:center;padding:22px">Belum ada trade. Riwayat akan muncul di sini begitu trade pertama ditutup — dengan mint, harga entry/exit, dan link Dexscreener yang bisa dicek.</td></tr>\n'

if coins_list:
    coins_html = ""
    for c in coins_list:
        mint_short = (c["mint"] or "")[:6] + "&hellip;" + (c["mint"] or "")[-4:] if c.get("mint") else "&ndash;"
        link = f'<a href="https://dexscreener.com/solana/{c["mint"]}" target="_blank" rel="noopener" style="color:var(--blu)">Dexscreener &nearr;</a>' if c.get("mint") else "&ndash;"
        cls = "win" if c["pnl"] >= 0 else "loss"
        coins_html += (f'<tr><td><b>{c["coin"]}</b></td><td class="mono">{mint_short}</td><td class="num">{c["n"]}</td>'
                       f'<td class="num">{c["w"]}W / {c["l"]}L</td><td class="num {cls}">{"+" if c["pnl"]>0 else "-" if c["pnl"]<0 else ""}${abs(c["pnl"]):.2f}</td><td>{link}</td></tr>\n')
else:
    coins_html = '<tr><td colspan="6" class="mut" style="text-align:center;padding:22px">Belum ada coin yang diperdagangkan. Coin pertama akan muncul di sini begitu trade pertama dibuka.</td></tr>\n'

# ---- open positions panel ----
if positions:
    op_rows = ""
    for op in data["openPositions"]:
        op_rows += f'''<div class="kv" data-mint="{op["mint"]}">
<div><span>Coin</span><b>{op["coin"]} / SOL</b></div>
<div><span>Entry</span><b class="mono">{fmt_price(op["entry"])}</b></div>
<div><span>Size</span><b class="mono">${op["size"]:.2f} (15% equity)</b></div>
<div><span>Stop Loss &middot; -35%</span><b class="mono">{fmt_price(op["sl"])}</b></div>
<div><span>Take Profit &middot; +100%</span><b class="mono">{fmt_price(op["tp"])}</b></div>
<div><span>Harga sekarang</span><b class="mono opPrice" data-mint="{op["mint"]}">&ndash;</b></div>
<div><span>PNL berjalan</span><b class="mono opPnl" data-mint="{op["mint"]}">&ndash;</b></div>
<div><span>Dexscreener</span><b><a href="https://dexscreener.com/solana/{op["mint"]}" target="_blank" rel="noopener" style="color:var(--blu)">Buka &nearr;</a></b></div>
</div>'''
    openpos_html = f'''<section class="panel"><h2>Posisi Open <span class="tag" style="color:var(--grn)">LIVE &middot; {len(positions)} posisi</span></h2>
{op_rows}
<p class="note" style="margin-top:10px">Harga live diambil langsung di browser kamu dari Dexscreener API, refresh tiap 30 detik. PNL dihitung dari harga mentah (float64), pembulatan hanya untuk tampilan.</p>
</section>'''
else:
    openpos_html = '''<section class="panel"><h2>Posisi Open <span class="tag">FLAT</span></h2>
<p class="note">Tidak ada posisi open. Panel ini muncul otomatis begitu ada trade baru dibuka, dan hilang saat trade ditutup (TP / SL / time-stop 12 jam).</p></section>'''

snap = json.dumps(data)
pnl_tot = eq - START
wr_txt = f"{wins / n_tr * 100:.1f}%" if n_tr else "&ndash;"
tprog = eq / TARGET * 100

html = r"""<!DOCTYPE html>
<html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Paper Trading — Memecoin Solana | zupin.tech</title>
<style>
:root{--bg:#0b0e11;--panel:#12161c;--panel2:#161b22;--line:#1f2630;--txt:#e6e9ec;--mut:#8a94a3;--dim:#5c6675;
--grn:#0ecb81;--red:#f6465d;--amb:#f0b90b;--blu:#2e86ff}
*{box-sizing:border-box;margin:0;padding:0}
body{background:var(--bg);color:var(--txt);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
font-size:14px;line-height:1.5;-webkit-font-smoothing:antialiased}
.num,.mono{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-variant-numeric:tabular-nums}
.wrap{max-width:1080px;margin:0 auto;padding:20px 16px 56px}
header{display:flex;flex-wrap:wrap;align-items:baseline;gap:8px 16px;padding:6px 2px 18px;border-bottom:1px solid var(--line);margin-bottom:18px}
h1{font-size:19px;font-weight:650;letter-spacing:.01em}
h1 span{color:var(--mut);font-weight:500}
.live{display:inline-flex;align-items:center;gap:6px;font-size:11px;font-weight:700;letter-spacing:.08em;color:var(--grn);
border:1px solid #123f31;background:#0d1f18;padding:3px 9px;border-radius:999px;text-transform:uppercase}
.live i{width:7px;height:7px;border-radius:50%;background:var(--grn);animation:pl 1.6s infinite}
@keyframes pl{0%,100%{opacity:1}50%{opacity:.25}}
.navlink{font-size:12px;font-weight:700;color:var(--grn);text-decoration:none;border:1px solid #123f31;background:#0d1f18;padding:4px 10px;border-radius:999px}
.clock{margin-left:auto;color:var(--mut);font-size:12.5px}
.clock b{color:var(--txt);font-weight:600}
.grid{display:grid;grid-template-columns:repeat(6,1fr);gap:10px;margin-bottom:12px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:13px 14px}
.card .l{font-size:10.5px;font-weight:700;letter-spacing:.09em;text-transform:uppercase;color:var(--mut)}
.card .v{font-size:24px;font-weight:650;margin-top:5px;letter-spacing:-.01em}
.card .s{font-size:11.5px;color:var(--mut);margin-top:2px}
.grn{color:var(--grn)} .red{color:var(--red)} .mut{color:var(--mut)}
.panel{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:16px 18px;margin-bottom:12px}
.panel h2{font-size:13px;font-weight:650;letter-spacing:.02em;margin-bottom:12px;display:flex;align-items:center;gap:10px}
.panel h2 .tag{margin-left:auto;font-size:10.5px;font-weight:700;letter-spacing:.07em;text-transform:uppercase;color:var(--mut)}
.bar{height:8px;background:#1a2029;border-radius:5px;overflow:hidden}
.bar>i{display:block;height:100%;background:var(--grn)}
table{width:100%;border-collapse:collapse;font-size:13px}
th{font-size:10.5px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--dim);text-align:left;
padding:6px 8px;border-bottom:1px solid var(--line)}
td{padding:7px 8px;border-bottom:1px solid #171c23;text-align:left}
td.num,th.num{text-align:right}
.tscroll{max-height:600px;overflow-y:auto;overflow-x:auto;scrollbar-width:thin;scrollbar-color:#2a3340 transparent}
.tscroll thead th{position:sticky;top:0;background:var(--panel);z-index:1}
.pill{display:inline-block;min-width:34px;text-align:center;font-size:11px;font-weight:700;padding:2px 7px;border-radius:5px}
.pill.win{color:var(--grn);background:rgba(14,203,129,.12)}
.pill.loss{color:var(--red);background:rgba(246,70,93,.12)}
.pill.neutral{color:var(--mut);background:rgba(128,128,128,.14)}
.kv{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:4px 24px;font-size:13px}
.kv div{display:flex;justify-content:space-between;padding:5px 0;border-bottom:1px solid #171c23}
.kv span{color:var(--mut)}
.note{font-size:12px;color:var(--mut);line-height:1.65}
.foot{margin-top:18px;padding-top:14px;border-top:1px solid var(--line);font-size:11.5px;color:var(--dim);line-height:1.6}
.calnav{display:flex;align-items:center;gap:8px;margin-bottom:10px}
.calnav button{background:var(--panel2);border:1px solid var(--line);color:var(--txt);border-radius:6px;padding:5px 11px;cursor:pointer;font-size:12.5px;font-weight:600}
.calnav button:disabled{opacity:.35;cursor:default}
.calnav b{flex:1;text-align:center;font-size:14px}
.calgrid{display:grid;grid-template-columns:repeat(7,1fr);gap:6px}
.calgrid .dow{font-size:10.5px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--dim);text-align:center;padding:3px 0}
.day{background:var(--panel2);border:1px solid var(--line);border-radius:8px;min-height:68px;padding:7px 8px;text-align:left}
.day.has{cursor:pointer}
.day.has:hover{border-color:var(--blu)}
.day.sel{border-color:var(--grn);box-shadow:0 0 0 1px var(--grn)}
.day.today{outline:1px solid var(--amb);outline-offset:-1px}
.day .dn{font-size:11px;color:var(--mut);font-weight:600}
.day .dp{font-size:13px;font-weight:700;margin-top:3px}
.day .dc{font-size:10.5px;color:var(--dim);margin-top:1px}
.day.future{opacity:.35}
.day.empty{background:transparent;border-color:transparent}
.daydetail{margin-top:12px;border-top:1px solid var(--line);padding-top:12px}
.xscroll{overflow-x:auto;-webkit-overflow-scrolling:touch}
@media(max-width:760px){
.wrap{padding:14px 10px 40px}
.panel{padding:13px 12px}
h1{font-size:17px}
.grid{grid-template-columns:repeat(2,1fr)}
.card{padding:11px 12px}.card .v{font-size:20px}
.clock{margin-left:0}
table{font-size:12px} th,td{padding:6px 6px}
.calnav button{padding:8px 12px}
.calgrid{gap:4px}
.day{min-height:56px;padding:5px 3px}
.day .dp{font-size:11px}
.day .dc{font-size:9px}
.calgrid .dow{font-size:9px}
}
@media(max-width:480px){
.day .dc{display:none}
.day{min-height:48px}
.day .dp{font-size:10.5px;letter-spacing:-.02em}
.panel h2{flex-wrap:wrap}
.panel h2 .tag{margin-left:0}
}
</style></head><body><div class="wrap">
<header>
<h1>Paper Trading <span>/ Memecoin Solana</span></h1>
<span class="live"><i></i>Data Nyata</span>
<a class="navlink" href="./">3D Office &rarr;</a>
<a class="navlink" href="trade.html">2D Trade &rarr;</a>
<span class="clock">WIB <b class="mono" id="clock">--:--:--</b> &nbsp;·&nbsp; Data: <b id="updLabel">__UPDLABEL__</b></span>
</header>

<section class="grid">
<div class="card"><div class="l">Equity</div><div class="v num" id="kEq">__EQ__</div><div class="s">dari $100.00 &middot; <span class="grn">__PNL__ (__PNLP__%)</span></div></div>
<div class="card"><div class="l">Peak Equity</div><div class="v num">__PEAK__</div><div class="s">target $1.000 &middot; stop $50</div></div>
<div class="card"><div class="l">Win Rate</div><div class="v num">__WR__</div><div class="s">__W__W / __L__L &middot; __N__ trade</div></div>
<div class="card"><div class="l">Avg Win / Loss</div><div class="v num" style="font-size:19px">__AW__ / __AL__</div><div class="s">EV __EV__/trade &middot; strategi v3</div></div>
<div class="card"><div class="l">Target $1.000</div><div class="v num">__TPROG__%</div><div class="s">sisa __TREMAIN__ &middot; deadline 29 Des 2026</div></div>
<div class="card"><div class="l">Posisi</div><div class="v" style="font-size:19px">__STATUS__</div><div class="s">__STATUS_SUB__</div></div>
</section>

__OPENPOS__

<section class="panel"><h2>Equity Curve <span class="tag">Data nyata &middot; __N__ trade</span></h2>
__SVG__
<div style="margin-top:12px"><div class="bar"><i style="width:__TPROG__%"></i></div>
<p class="note" style="margin-top:8px">Progress ke target $1.000: <b style="color:var(--txt)">__TPROG__%</b> &middot; __EQ__ dari $1.000. Kurva ini hanya dari trade nyata + harga live Dexscreener — titik baru hanya muncul saat trade buka/tutup atau checkpoint terjadwal. Garis putus-putus = modal awal $100.</p></div>
</section>

<section class="panel"><h2>Coin yang Diperdagangkan <span class="tag">__N__ trade</span></h2>
<div class="xscroll"><table><thead><tr><th>Coin</th><th>Mint</th><th class="num">Trade</th><th class="num">W / L</th><th class="num">Net PNL</th><th>Dexscreener</th></tr></thead><tbody>
__COINSROWS__
</tbody></table></div>
<p class="note" style="margin-top:10px">Setiap coin bisa dicek ulang lewat link Dexscreener-nya (mint, harga, mcap, likuiditas).</p>
</section>

<section class="panel"><h2>Strategi Aktif — v3 <span class="tag">Tanpa Moonbag &middot; Compounding</span></h2>
<div class="kv">
<div><span>Entry</span><b>Mcap $20k–$150k, graduated only</b></div>
<div><span>Size</span><b>15% equity per trade</b></div>
<div><span>Take Profit</span><b>+100% &rarr; jual semua</b></div>
<div><span>Stop Loss</span><b>&minus;35% &rarr; jual semua</b></div>
<div><span>Time-stop</span><b>12 jam tidak TP/SL &rarr; keluar</b></div>
<div><span>Guard harian</span><b>Maks 3 SL/hari, maks 5 trade/hari</b></div>
<div><span>Survival 3 hari</span><b>Worst-case 9 SL &rarr; equity $59,80, masih hidup</b></div>
<div><span>Screening</span><b>GMGN honeypot / bundle / rat / dev</b></div>
<div><span>Belajar</span><b>Pola gagal P-01 s.d. P-05 dilarang masuk</b></div>
<div><span>Target</span><b>$100 &rarr; $1.000, 30 hari</b></div>
<div><span>Deadline</span><b>29 Des 2026</b></div>
</div></section>

<section class="panel"><h2>Kalender PNL <span class="tag" id="calSummary"></span></h2>
<div class="calnav">
<button id="calPrev" onclick="calNav(-1)">&lsaquo; Sebelumnya</button>
<b id="calTitle">November 2026</b>
<button id="calNext" onclick="calNav(1)">Berikutnya &rsaquo;</button>
</div>
<div class="calgrid" id="calGrid"></div>
<div class="daydetail" id="calDetail"></div>
</section>

<section class="panel"><h2>Riwayat Trade <span class="tag">__N__ trade &middot; terbaru di atas</span></h2>
<div class="tscroll"><table><thead><tr><th class="num">#</th><th>Tanggal</th><th>Coin</th><th class="num">Entry</th><th class="num">Exit</th><th class="num">Size</th><th>Hasil</th><th class="num">PNL</th><th class="num">Equity</th><th>Dexscreener</th></tr></thead>
<tbody>
__ROWS__
</tbody></table></div></section>

<p class="foot">Sumber: tracker memecoin paper trading (data Dexscreener live) &middot; Harga live posisi open via Dexscreener API langsung dari browser &middot;
Equity curve &amp; riwayat hanya dari trade nyata — file meme_data.json di repo yang sama &middot;
Paper trading only. Bukan uang asli, bukan saran beli/jual. &middot; zupin.tech/meme.html</p>
</div>
<script>
var SNAPSHOT = __SNAPSHOT__;
var MONTHS_ID=["Januari","Februari","Maret","April","Mei","Juni","Juli","Agustus","September","Oktober","November","Desember"];
var calCur=null, calSel=null;
function isoDate(y,m,d){ return y+"-"+String(m+1).padStart(2,"0")+"-"+String(d).padStart(2,"0"); }
function fmtSigned(n){ return (n>0?"+":n<0?"-":"")+"$"+Math.abs(n).toFixed(2); }
function wibToday(){
  try{ return new Intl.DateTimeFormat("en-CA",{timeZone:"Asia/Jakarta",year:"numeric",month:"2-digit",day:"2-digit"}).format(new Date()); }
  catch(e){ var n=new Date(); return isoDate(n.getFullYear(),n.getMonth(),n.getDate()); }
}
function dailyMap(){
  var m={};
  (SNAPSHOT.trades||[]).forEach(function(t){
    if(!t.date) return;
    var d=m[t.date]||(m[t.date]={n:0,w:0,pnl:0,list:[]});
    d.n++; if(t.result==="TP") d.w++; d.pnl+=t.pnl; d.list.push(t);
  });
  return m;
}
function calBounds(){
  var keys=Object.keys(dailyMap()).sort();
  var first=keys.length?keys[0]:"2026-11-29";
  var t=wibToday();
  return {min:{y:+first.slice(0,4),m:+first.slice(5,7)-1}, max:{y:+t.slice(0,4),m:+t.slice(5,7)-1}, last:keys.length?keys[keys.length-1]:null};
}
function calInit(){
  var b=calBounds();
  calCur={y:b.max.y,m:b.max.m};
  if(b.last){ calCur={y:+b.last.slice(0,4),m:+b.last.slice(5,7)-1}; }
  calSel=b.last;
  renderCalendar();
}
function calNav(dir){
  var b=calBounds();
  var nm=calCur.m+dir, ny=calCur.y;
  if(nm<0){nm=11;ny--;} if(nm>11){nm=0;ny++;}
  if(ny<b.min.y||(ny===b.min.y&&nm<b.min.m)) return;
  if(ny>b.max.y||(ny===b.max.y&&nm>b.max.m)) return;
  calCur={y:ny,m:nm};
  var dm=dailyMap(), sel=null, prefix=isoDate(ny,nm,1).slice(0,7);
  Object.keys(dm).sort().forEach(function(k){ if(k.slice(0,7)===prefix) sel=k; });
  calSel=sel;
  renderCalendar();
}
function renderCalendar(){
  if(!calCur) return;
  var dm=dailyMap(), b=calBounds();
  var y=calCur.y, mo=calCur.m;
  document.getElementById("calTitle").textContent=MONTHS_ID[mo]+" "+y;
  document.getElementById("calPrev").disabled=(y===b.min.y&&mo===b.min.m);
  document.getElementById("calNext").disabled=(y===b.max.y&&mo===b.max.m);
  var prefix=isoDate(y,mo,1).slice(0,7);
  var mn=0,mw=0,mp=0;
  Object.keys(dm).forEach(function(k){ if(k.slice(0,7)===prefix){ mn+=dm[k].n; mw+=dm[k].w; mp+=dm[k].pnl; } });
  document.getElementById("calSummary").textContent=mn? (mn+" trade \u00b7 "+mw+"W/"+(mn-mw)+"L \u00b7 net "+fmtSigned(mp)) : "belum ada trade";
  var startDow=(new Date(y,mo,1).getDay()+6)%7;
  var daysInMonth=new Date(y,mo+1,0).getDate();
  var today=wibToday();
  var html=["Sen","Sel","Rab","Kam","Jum","Sab","Min"].map(function(d){return '<div class="dow">'+d+'</div>';}).join("");
  for(var i=0;i<startDow;i++) html+='<div class="day empty"></div>';
  for(var d=1;d<=daysInMonth;d++){
    var iso=isoDate(y,mo,d), info=dm[iso];
    var cls="day"+(info?" has":"")+(iso===today?" today":"")+(iso>today?" future":"")+(iso===calSel?" sel":"");
    var inner='<div class="dn">'+d+'</div>';
    if(info){
      inner+='<div class="dp '+(info.pnl>=0?"grn":"red")+'">'+fmtSigned(info.pnl)+'</div>'
        +'<div class="dc">'+info.n+' trade \u00b7 '+info.w+'W/'+(info.n-info.w)+'L</div>';
    }
    html+= info ? '<div class="'+cls+'" data-date="'+iso+'" onclick="calSelect(this.dataset.date)">'+inner+'</div>'
                : '<div class="'+cls+'">'+inner+'</div>';
  }
  document.getElementById("calGrid").innerHTML=html;
  renderDayDetail();
}
function calSelect(iso){ calSel=iso; renderCalendar(); }
function renderDayDetail(){
  var el=document.getElementById("calDetail");
  if(!calSel){ el.innerHTML='<p class="note">Klik tanggal yang ada tradenya untuk melihat rincian.</p>'; return; }
  var dm=dailyMap(), info=dm[calSel];
  if(!info){ el.innerHTML='<p class="note">Tidak ada trade pada tanggal ini.</p>'; return; }
  var parts=calSel.split("-");
  var label=parts[2].replace(/^0/,"")+" "+MONTHS_ID[+parts[1]-1]+" "+parts[0];
  var rows=info.list.map(function(t){
    var cls=t.result==="TP"?"win":(t.result==="BE"?"neutral":"loss");
    return '<tr><td class="num">#'+t.n+'</td><td>'+t.coin+'</td>'
      +'<td><span class="pill '+cls+'">'+t.result+'</span></td>'
      +'<td class="num '+cls+'">'+fmtSigned(t.pnl)+'</td>'
      +'<td class="num">$'+t.eq.toFixed(2)+'</td></tr>';
  }).join("");
  el.innerHTML='<p style="font-size:13px;margin-bottom:8px"><b>'+label+'</b> &middot; <span class="mut">'+info.n+' trade, '+info.w+'W/'+(info.n-info.w)+'L, net <b class="'+(info.pnl>=0?"grn":"red")+'">'+fmtSigned(info.pnl)+'</b></span></p>'
    +'<div class="xscroll"><table><thead><tr><th class="num">#</th><th>Coin</th><th>Hasil</th><th class="num">PNL</th><th class="num">Equity</th></tr></thead><tbody>'+rows+'</tbody></table></div>';
}
function fmtFull(p){ if(p==null||isNaN(p)) return "&ndash;"; var s=p.toFixed(8); s=s.replace(/0+$/,"").replace(/\.$/,""); return "$"+s; }
async function fetchLivePositions(){
  var ops=SNAPSHOT.openPositions||[];
  for(var i=0;i<ops.length;i++){
    var op=ops[i];
    try{
      var r=await fetch("https://api.dexscreener.com/tokens/v1/solana/"+op.mint);
      var pairs=await r.json();
      if(!pairs||!pairs.length) continue;
      var p=pairs.reduce(function(a,b){ return ((b.liquidity||{}).usd||0)>((a.liquidity||{}).usd||0)?b:a; });
      var price=parseFloat(p.priceUsd);
      if(isNaN(price)) continue;
      var pnl=(price-op.entry)/op.entry*op.size;
      document.querySelectorAll('.opPrice[data-mint="'+op.mint+'"]').forEach(function(el){ el.textContent=fmtFull(price); });
      document.querySelectorAll('.opPnl[data-mint="'+op.mint+'"]').forEach(function(el){
        el.textContent=(pnl>=0?"+":"\u2212")+"$"+Math.abs(pnl).toFixed(2);
        el.className="mono opPnl "+(pnl>=0?"grn":"red");
      });
    }catch(e){}
  }
}
function tick(){
  try{ document.getElementById("clock").textContent=new Intl.DateTimeFormat("id-ID",{timeZone:"Asia/Jakarta",hour:"2-digit",minute:"2-digit",second:"2-digit",hour12:false}).format(new Date()); }catch(e){}
}
async function loadData(){
  try{
    var r=await fetch("meme_data.json?t="+Date.now());
    if(!r.ok) return;
    var d=await r.json();
    if(d && d.updatedAt && d.updatedAt>SNAPSHOT.updatedAt){
      var oldEq=SNAPSHOT.equity, oldOp=JSON.stringify(SNAPSHOT.openPositions);
      SNAPSHOT=d;
      document.getElementById("kEq").textContent="$"+d.equity.toFixed(2);
      document.getElementById("updLabel").textContent=d.updatedLabel||d.updatedAt;
      if(JSON.stringify(d.openPositions)!==oldOp || d.equity!==oldEq){ location.reload(); return; }
    }
  }catch(e){}
}
calInit();
fetchLivePositions(); setInterval(fetchLivePositions,30000);
tick(); setInterval(tick,1000);
loadData();
</script>
</body></html>"""

toks = {
    "__N__": str(n_tr), "__W__": str(wins), "__L__": str(losses),
    "__OPENPOS__": openpos_html, "__COINSROWS__": coins_html,
    "__STATUS__": "FLAT" if not positions else f"OPEN {len(positions)}",
    "__STATUS_SUB__": "tidak ada posisi open" if not positions else f"{len(positions)} posisi open &middot; live Dexscreener",
    "__EQ__": f"${eq:.2f}",
    "__PNL__": f"+${pnl_tot:.2f}" if pnl_tot >= 0 else f"${pnl_tot:.2f}",
    "__PNLP__": f"{pnl_tot:+.1f}",
    "__PEAK__": f"${peak:.2f}",
    "__WR__": wr_txt,
    "__AW__": f"+${avg_win:.2f}" if wins else "&ndash;",
    "__AL__": f"&minus;${abs(avg_loss):.2f}" if losses else "&ndash;",
    "__EV__": f"+${ev:.2f}" if n_tr else "&ndash;",
    "__TPROG__": f"{tprog:.1f}",
    "__TREMAIN__": f"${TARGET - eq:.2f}",
    "__UPDLABEL__": data["updatedLabel"],
}
html = html.replace("__SVG__", svg).replace("__ROWS__", rows_html).replace("__SNAPSHOT__", snap)
for _k, _v in toks.items():
    html = html.replace(_k, _v)
out = os.path.join(BASE, "meme.html")
open(out, "w").write(html)
print("written", out, "bytes:", len(html))
print(f"verified: {n_tr} trades, {wins}W/{losses}L, equity ${eq:.2f}, peak ${peak:.2f}, curve points {len(curve)}")

try:
    os.makedirs("/home/hatch/workspace/your_files/paper-trading-dashboard", exist_ok=True)
    shutil.copy(os.path.join(BASE, "meme.html"), "/home/hatch/workspace/your_files/paper-trading-dashboard/meme.html")
    shutil.copy(os.path.join(BASE, "meme_data.json"), "/home/hatch/workspace/your_files/paper-trading-dashboard/meme_data.json")
    print("copied to your_files")
except Exception as e:
    print("copy skipped:", e)
