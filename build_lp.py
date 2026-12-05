#!/usr/bin/env python3
"""Build LP journal (meme.html + lp_data.json) for zupin.tech.
Menggantikan dashboard memecoin lama di meme.html. Journal LP saja.

Sumber kebenaran: lp_data.json di repo ini.
- Data NYATA saja: tidak ada trade, fee, atau harga karangan.
  Dengan 0 posisi, semua panel menampilkan empty state yang jelas.
- Equity curve digambar dari equityCurve (titik nyata saja).
  Dengan 1 titik, kurvanya garis datar di $100 — itu yang benar.
- Semua angka tampil berasal dari lp_data.json, tidak ada hasil
  yang di-hardcode di template.
- Target $20/hari adalah KLAIM penulis artikel (@0xandoriginal),
  bukan target resmi eksperimen — jangan jadikan janji di halaman.
Outputs: meme.html + lp_data.json di repo ini.
"""
import json
import os
import shutil
from datetime import datetime, timezone, timedelta

WIB = timezone(timedelta(hours=7))
BASE = os.path.dirname(os.path.abspath(__file__))
START = 100.0

data = json.load(open(os.path.join(BASE, "lp_data.json")))

# --- validasi ringan: struktur harus lengkap, angka harus angka ---
for k in ("start", "equity", "peak"):
    assert isinstance(data.get(k), (int, float)), f"lp_data.json: {k} bukan angka"
for k in ("openPositions", "closedPositions", "daily", "equityCurve", "coinsLP"):
    assert isinstance(data.get(k), list), f"lp_data.json: {k} bukan list"
assert data.get("start") == START, "lp_data.json: start harus $100"
assert "totals" in data, "lp_data.json: totals hilang"

eq = float(data["equity"])
peak = float(data.get("peak", eq))
start = float(data["start"])
open_pos = data.get("openPositions", [])
closed = data.get("closedPositions", [])
daily = data.get("daily", [])
coins_lp = data.get("coinsLP", [])
curve = data.get("equityCurve", [])
totals = data.get("totals", {})
total_fees = float(totals.get("totalFees", 0))
total_flips = int(totals.get("totalFlips", 0))
total_gas = float(totals.get("totalGas", 0))
status = data.get("status", "")
period = data.get("period", {})
period_start = period.get("start", "2026-12-06")
period_end = period.get("end", "2026-12-13")
strategy = data.get("strategy", "Meteora DLMM Fast Flip BidAsk -8%")

# Tulis kembali lp_data.json apa adanya (tidak menambah angka karangan).
json.dump(data, open(os.path.join(BASE, "lp_data.json"), "w"), indent=1)

def fmt_price(p):
    """Harga tampil sebagai desimal biasa, bukan notasi ilmiah."""
    if p is None:
        return "&ndash;"
    p = float(p)
    if p == 0:
        return "$0"
    s = f"{p:.10f}".rstrip("0").rstrip(".")
    if s in ("0", "-0", ""):
        s = f"{p:.2e}"
    return "$" + s

def fmt_sol(p):
    """Harga dalam SOL (tanpa tanda $), desimal biasa."""
    if p is None:
        return "&ndash;"
    p = float(p)
    if p == 0:
        return "0 SOL"
    s = f"{p:.10f}".rstrip("0").rstrip(".")
    if s in ("0", "-0", ""):
        s = f"{p:.2e}"
    return s + " SOL"

def fmt_date(iso):
    if not iso:
        return "&ndash;"
    try:
        y, m, d = str(iso)[:10].split("-")
    except ValueError:
        return str(iso)
    return f"{int(d)} {['Jan','Feb','Mar','Apr','Mei','Jun','Jul','Agu','Sep','Okt','Nov','Des'][int(m)-1]}"

def short_addr(a):
    a = a or ""
    return (a[:6] + "&hellip;" + a[-4:]) if len(a) > 12 else (a or "&ndash;")

def signed(n):
    n = float(n)
    return f"+${abs(n):.2f}" if n > 0 else (f"&minus;${abs(n):.2f}" if n < 0 else "$0.00")

def signed_cls(n):
    return "win" if float(n) > 0 else ("loss" if float(n) < 0 else "")

now = datetime.now(WIB)
try:
    upd_dt = datetime.fromisoformat(data.get("updatedAt", "").replace("Z", "+00:00"))
    upd_label = upd_dt.astimezone(WIB).strftime("%d %b %Y, %H:%M WIB")
except Exception:
    upd_label = data.get("updatedAt", "")

net_pnl = round(eq - start, 2)

# --- equity curve dari equityCurve (titik nyata saja) ---
curve_pts = [(p.get("t", ""), float(p.get("equity", START))) for p in curve]
if not curve_pts:
    curve_pts = [("", START)]
eqs = [e for _, e in curve_pts]
emin = min(90.0, min(eqs) - 10)
emax = max(110.0, max(eqs) + 10)

# ---- SVG equity curve (reuse pola build_meme.py) ----
W, H, PL, PR, PT, PB = 960, 320, 52, 18, 22, 32
def X(i):
    if len(curve_pts) <= 1:
        return PL + (W - PL - PR) / 2
    return PL + i / (len(curve_pts) - 1) * (W - PL - PR)
def Y(e):
    return PT + (emax - e) / (emax - emin) * (H - PT - PB)
if len(curve_pts) <= 1:
    e0 = curve_pts[0][1]
    pts = f"{PL:.1f},{Y(e0):.1f} {W-PR:.1f},{Y(e0):.1f}"
    area = f"{PL:.1f},{Y(e0):.1f} {W-PR:.1f},{Y(e0):.1f} {W-PR:.1f},{Y(emin):.1f} {PL:.1f},{Y(emin):.1f}"
    peak_i, peak_e = 0, e0
else:
    pts = " ".join(f"{X(i):.1f},{Y(e):.1f}" for i, (_, e) in enumerate(curve_pts))
    area = f"{X(0):.1f},{Y(curve_pts[0][1]):.1f} " + pts + f" {X(len(curve_pts)-1):.1f},{Y(emin):.1f} {X(0):.1f},{Y(emin):.1f}"
    peak_i, peak_e = max(enumerate(curve_pts), key=lambda p: p[1][1])
    peak_e = peak_e[1]
grid = ""
for gv in sorted(set([round(emin), 100, round((emin+emax)/2), round(emax)])):
    if emin <= gv <= emax:
        grid += (f'<line x1="{PL}" y1="{Y(gv):.1f}" x2="{W-PR}" y2="{Y(gv):.1f}" stroke="#1e242e" stroke-width="1"/>'
                 f'<text x="{PL-8}" y="{Y(gv)+4:.1f}" text-anchor="end" font-size="11" fill="#5c6675">${gv}</text>')
svg = f'''<svg viewBox="0 0 {W} {H}" style="width:100%;height:auto;display:block" role="img" aria-label="Kurva equity LP">
<defs><linearGradient id="ag" x1="0" y1="0" x2="0" y2="1">
<stop offset="0%" stop-color="#0ecb81" stop-opacity="0.25"/><stop offset="100%" stop-color="#0ecb81" stop-opacity="0"/>
</linearGradient></defs>
{grid}
<line x1="{PL}" y1="{Y(100):.1f}" x2="{W-PR}" y2="{Y(100):.1f}" stroke="#3a4350" stroke-width="1" stroke-dasharray="4 4"/>
<polygon points="{area}" fill="url(#ag)"/>
<polyline points="{pts}" fill="none" stroke="#0ecb81" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>
<circle cx="{X(peak_i):.1f}" cy="{Y(peak_e):.1f}" r="4.5" fill="#0ecb81" stroke="#0b0e11" stroke-width="2"/>
<text x="{X(peak_i):.1f}" y="{Y(peak_e)-12:.1f}" text-anchor="middle" font-size="12" font-weight="600" fill="#0ecb81">${peak_e:.2f}</text>
<text x="{PL}" y="{H-8}" font-size="11" fill="#5c6675">5 Des 2026 &middot; titik nol</text>
<text x="{W-PR}" y="{H-8}" font-size="11" fill="#5c6675" text-anchor="end">{len(closed)} LP di-close &middot; {len(curve_pts)} titik</text>
</svg>'''

# ---- open positions panel ----
if open_pos:
    op_rows = ""
    for op in open_pos:
        coin = op.get("coin", "?")
        mint = op.get("mint", "")
        pool = op.get("pool", "")
        in_range = op.get("inRange")
        range_txt = "In range" if in_range is True else ("Out of range" if in_range is False else "&ndash;")
        range_cls = "win" if in_range is True else ("loss" if in_range is False else "")
        meteora = f"https://www.meteora.ag/dlmm/{pool}" if pool else "https://www.meteora.ag/"
        op_rows += f'''<div class="kv">
<div><span>Pair</span><b>{coin} / SOL</b></div>
<div><span>Pool</span><b class="mono">{short_addr(pool)}</b></div>
<div><span>Mint</span><b class="mono">{short_addr(mint)}</b></div>
<div><span>Bin step</span><b class="mono">{op.get("binStep", "&ndash;")}</b></div>
<div><span>Size</span><b class="mono">${float(op.get("sizeUsd", 0)):.2f} &middot; {float(op.get("sizeSol", 0)):.3f} SOL</b></div>
<div><span>Entry</span><b class="mono">{fmt_sol(op.get("entryPriceSol"))}</b></div>
<div><span>Top price</span><b class="mono">{fmt_sol(op.get("topPriceSol"))}</b></div>
<div><span>Fee terkumpul</span><b class="mono grn">+${float(op.get("feesEarned", 0)):.2f}</b></div>
<div><span>Flip -8%</span><b class="mono">{int(op.get("flips", 0))}x</b></div>
<div><span>Status range</span><b class="{range_cls}">{range_txt}</b></div>
<div><span>Dibuka</span><b>{fmt_date(op.get("openedAt", ""))}</b></div>
<div><span>Meteora</span><b><a href="{meteora}" target="_blank" rel="noopener" style="color:var(--blu)">Buka pool &nearr;</a></b></div>
</div>'''
    openpos_html = f'''<section class="panel"><h2>Posisi Open <span class="tag" style="color:var(--grn)">OPEN &middot; {len(open_pos)} posisi</span></h2>
{op_rows}
<p class="note" style="margin-top:10px">Fee dan harga dihitung dari data Meteora / Dexscreener yang tercatat di lp_data.json. Flip -8% dicatat tiap kali withdraw lalu add lagi di pool yang sama.</p>
</section>'''
else:
    openpos_html = '''<section class="panel"><h2>Posisi Open <span class="tag">BELUM MULAI</span></h2>
<p class="note">Belum ada posisi. Eksperimen mulai 6 Des 2026 pagi — token dikunci setelah screening filter Meteora + LpAgent, dan posisi pertama akan muncul di sini begitu dibuka.</p></section>'''

# ---- daily LP table ----
if daily:
    daily_html = ""
    for d in sorted(daily, key=lambda x: x.get("date", ""), reverse=True):
        coins = d.get("coins") or ([d.get("coin")] if d.get("coin") else [])
        coin_txt = ", ".join(c for c in coins if c) or "&ndash;"
        pool_txt = short_addr(d.get("pool", ""))
        fee = float(d.get("fee", 0))
        pnl = float(d.get("pnl", 0))
        cls = signed_cls(pnl)
        daily_html += (f'<tr><td class="mono">{fmt_date(d.get("date", ""))}</td><td>{coin_txt}</td>'
                       f'<td class="mono">{pool_txt}</td>'
                       f'<td class="num grn">+${fee:.2f}</td><td class="num">{int(d.get("flips", 0))}x</td>'
                       f'<td class="num {cls}">{signed(pnl)}</td><td class="num">${float(d.get("equity", eq)):.2f}</td></tr>\n')
else:
    daily_html = '<tr><td colspan="7" class="mut" style="text-align:center;padding:22px">Belum ada data LP harian. Baris pertama muncul setelah hari pertama eksperimen (6 Des 2026) — coin yang di-LP, fee hari itu, jumlah flip, dan PNL hari itu.</td></tr>\n'

# ---- coins LP table ----
if coins_lp:
    coins_html = ""
    for c in sorted(coins_lp, key=lambda x: -float(x.get("pnl", 0))):
        cls = signed_cls(c.get("pnl", 0))
        link = f'<a href="https://dexscreener.com/solana/{c["mint"]}" target="_blank" rel="noopener" style="color:var(--blu)">Dexscreener &nearr;</a>' if c.get("mint") else "&ndash;"
        coins_html += (f'<tr><td><b>{c.get("coin", "?")}</b></td><td class="mono">{short_addr(c.get("mint", ""))}</td>'
                       f'<td class="num">{int(c.get("n", 0))}</td>'
                       f'<td class="num grn">+${float(c.get("totalFee", 0)):.2f}</td>'
                       f'<td class="num {cls}">{signed(c.get("pnl", 0))}</td><td>{link}</td></tr>\n')
else:
    coins_html = '<tr><td colspan="6" class="mut" style="text-align:center;padding:22px">Belum ada coin yang di-LP. Coin pertama akan muncul di sini begitu posisi LP pertama dibuka.</td></tr>\n'

# ---- closed LP table ----
if closed:
    closed_html = ""
    for t in sorted(closed, key=lambda x: x.get("n", 0), reverse=True):
        pnl = float(t.get("pnl", 0))
        cls = signed_cls(pnl)
        il = t.get("il")
        il_txt = signed(il) if il is not None else "&ndash;"
        il_cls = signed_cls(il) if il is not None else ""
        closed_html += (f'<tr><td class="num">{t.get("n", "")}</td><td class="mono">{fmt_date(t.get("closedDate", ""))}</td>'
                        f'<td>{t.get("coin", "?")} / SOL</td>'
                        f'<td class="num mono">{fmt_sol(t.get("entry"))}</td><td class="num mono">{fmt_sol(t.get("exit"))}</td>'
                        f'<td>{t.get("duration", "&ndash;")}</td><td class="num">{int(t.get("flips", 0))}x</td>'
                        f'<td class="num grn">+${float(t.get("fee", 0)):.2f}</td>'
                        f'<td class="num {il_cls}">{il_txt}</td>'
                        f'<td class="num {cls}">{signed(pnl)}</td><td>{t.get("reason", "&ndash;")}</td></tr>\n')
else:
    closed_html = '<tr><td colspan="11" class="mut" style="text-align:center;padding:22px">Belum ada LP yang di-close. LP yang sudah ditutup akan muncul di sini — lengkap dengan fee, IL, dan alasan tutupnya.</td></tr>\n'

snap = json.dumps(data)

html = r"""<!DOCTYPE html>
<html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Journal LP — Meteora DLMM | zupin.tech</title>
<link rel="icon" type="image/png" href="favicon-lp.png?v=2">
<link rel="icon" type="image/svg+xml" href="favicon-lp.svg?v=2">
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
<h1>Journal LP <span>/ Meteora DLMM &middot; Solana</span></h1>
<span class="live"><i></i>Data Nyata</span>
<a class="navlink" href="./">3D Office &rarr;</a>
<a class="navlink" href="trade.html">2D Trade &rarr;</a>
<span class="clock">WIB <b class="mono" id="clock">--:--:--</b> &nbsp;·&nbsp; Data: <b id="updLabel">__UPDLABEL__</b></span>
</header>

<section class="grid">
<div class="card"><div class="l">Equity</div><div class="v num" id="kEq">__EQ__</div><div class="s">dari $100.00 &middot; <span class="__PNLCLS__">__PNL__ (__PNLP__%)</span></div></div>
<div class="card"><div class="l">Peak Equity</div><div class="v num">__PEAK__</div><div class="s">periode __PERIOD__</div></div>
<div class="card"><div class="l">Total Fee Terkumpul</div><div class="v num grn">__FEES__</div><div class="s">__FLIPS__ flip &middot; gas $__GAS__</div></div>
<div class="card"><div class="l">Net PNL</div><div class="v num __PNLCLS__">__PNL__</div><div class="s">equity &minus; modal $100</div></div>
<div class="card"><div class="l">LP di-Close</div><div class="v num">__NCLOSED__</div><div class="s">__STATUS__</div></div>
<div class="card"><div class="l">Posisi Open</div><div class="v" style="font-size:19px">__NOPEN__</div><div class="s">__OPEN_SUB__</div></div>
</section>

__OPENPOS__

<section class="panel"><h2>Equity Curve <span class="tag">Data nyata &middot; __NCLOSED__ LP di-close</span></h2>
__SVG__
<div style="margin-top:12px"><div class="bar"><i style="width:__EQBAR__%"></i></div>
<p class="note" style="margin-top:8px">Periode eksperimen: <b style="color:var(--txt)">__PERIOD__</b> &middot; modal paper $100. Kurva ini hanya dari posisi LP nyata yang tercatat di lp_data.json — titik baru hanya muncul saat posisi dibuka/ditutup atau checkpoint harian. Garis putus-putus = modal awal $100.</p></div>
</section>

<section class="panel"><h2>LP Harian <span class="tag">__NDAILY__ hari</span></h2>
<div class="xscroll"><table><thead><tr><th>Tanggal</th><th>Coin</th><th>Pool</th><th class="num">Fee</th><th class="num">Flip</th><th class="num">PNL Hari Itu</th><th class="num">Equity Akhir Hari</th></tr></thead><tbody>
__DAILYROWS__
</tbody></table></div>
<p class="note" style="margin-top:10px">Satu baris per hari eksperimen: coin apa saja yang di-LP hari itu, fee yang terkumpul, berapa kali flip -8%, dan PNL hari itu (fee dikurangi IL / perubahan nilai dan gas).</p>
</section>

<section class="panel"><h2>Coin yang Di-LP <span class="tag">__NCOINS__ coin</span></h2>
<div class="xscroll"><table><thead><tr><th>Coin</th><th>Mint</th><th class="num">Posisi</th><th class="num">Total Fee</th><th class="num">Net PNL</th><th>Dexscreener</th></tr></thead><tbody>
__COINSROWS__
</tbody></table></div>
<p class="note" style="margin-top:10px">Setiap coin bisa dicek ulang lewat link Dexscreener-nya (mint, harga, mcap, likuiditas).</p>
</section>

<section class="panel"><h2>Strategi — Meteora DLMM Fast Flip BidAsk -8% <span class="tag">Paper $100 &middot; 7 hari</span></h2>
<div class="kv">
<div><span>Platform</span><b>Meteora DLMM, Solana</b></div>
<div><span>Posisi</span><b>Single-side SOL</b></div>
<div><span>Bin step</span><b>50&ndash;100</b></div>
<div><span>Flip</span><b>Tiap turun -8% dari top: withdraw lalu add lagi</b></div>
<div><span>Filter Meteora</span><b>MCap &ge; $250K, holder &ge; 500, pool age 4 jam</b></div>
<div><span>Filter Meteora</span><b>Volume 2.000, Active TVL 5.000, Fee/Active TVL 0,3</b></div>
<div><span>Filter LpAgent</span><b>MCap &ge; $250K, liquidity &ge; $5K, vol 24h &ge; $1K</b></div>
<div><span>Filter LpAgent</span><b>Fee/TVL 1h &ge; 1,0%, Fee/TVL chg 1h &ge; +1,0%</b></div>
<div><span>Safety</span><b>RugCheck wajib good + cek GMGN</b></div>
<div><span>Entry</span><b>Token harus lolos filter Meteora DAN LpAgent</b></div>
<div><span>Periode</span><b>__PERIOD__</b></div>
<div><span>Catatan</span><b>$20/hari adalah klaim penulis, bukan target resmi</b></div>
</div></section>

<section class="panel"><h2>Kalender PNL <span class="tag" id="calSummary"></span></h2>
<div class="calnav">
<button id="calPrev" onclick="calNav(-1)">&lsaquo; Sebelumnya</button>
<b id="calTitle">Desember 2026</b>
<button id="calNext" onclick="calNav(1)">Berikutnya &rsaquo;</button>
</div>
<div class="calgrid" id="calGrid"></div>
<div class="daydetail" id="calDetail"></div>
</section>

<section class="panel"><h2>LP yang Sudah Di-Close <span class="tag">__NCLOSED__ LP &middot; terbaru di atas</span></h2>
<div class="tscroll"><table><thead><tr><th class="num">#</th><th>Tanggal Tutup</th><th>Coin / Pool</th><th class="num">Entry</th><th class="num">Exit</th><th>Durasi</th><th class="num">Flip</th><th class="num">Fee</th><th class="num">IL</th><th class="num">Net PNL</th><th>Alasan Tutup</th></tr></thead>
<tbody>
__CLOSEDROWS__
</tbody></table></div></section>

<p class="foot">Sumber: lp_data.json di repo yang sama — semua angka di halaman ini berasal dari file itu &middot;
Journal memecoin lama (equity akhir $81.97, 4 trade, 1W/3L) diarsipkan di archive/memecoin-final-2026-12-05/ dan tidak dihapus &middot;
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
  (SNAPSHOT.daily||[]).forEach(function(d){
    if(!d.date) return;
    var e=m[d.date]||(m[d.date]={n:0,fee:0,flips:0,pnl:0,equity:0,list:[]});
    e.n++; e.fee+=+d.fee||0; e.flips+=+d.flips||0; e.pnl+=+d.pnl||0; e.equity=+d.equity||e.equity; e.list.push(d);
  });
  return m;
}
function calBounds(){
  var keys=Object.keys(dailyMap()).sort();
  var first=(SNAPSHOT.period&&SNAPSHOT.period.start)||(keys.length?keys[0]:"2026-12-06");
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
  var nd=0,mf=0,mp=0;
  Object.keys(dm).forEach(function(k){ if(k.slice(0,7)===prefix){ nd+=dm[k].n; mf+=dm[k].fee; mp+=dm[k].pnl; } });
  document.getElementById("calSummary").textContent=nd? (nd+" hari \u00b7 fee "+fmtSigned(mf)+" \u00b7 net "+fmtSigned(mp)) : "belum ada data LP";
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
        +'<div class="dc">fee '+fmtSigned(info.fee)+' \u00b7 '+info.flips+' flip</div>';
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
  if(!calSel){ el.innerHTML='<p class="note">Klik tanggal yang ada data LP-nya untuk melihat rincian.</p>'; return; }
  var dm=dailyMap(), info=dm[calSel];
  if(!info){ el.innerHTML='<p class="note">Tidak ada data LP pada tanggal ini.</p>'; return; }
  var parts=calSel.split("-");
  var label=parts[2].replace(/^0/,"")+" "+MONTHS_ID[+parts[1]-1]+" "+parts[0];
  var rows=info.list.map(function(d){
    var coins=(d.coins&&d.coins.length?d.coins.join(", "):(d.coin||"-"));
    var cls=(+d.pnl||0)>=0?"win":"loss";
    return '<tr><td>'+coins+'</td>'
      +'<td class="num grn">'+fmtSigned(+d.fee||0)+'</td>'
      +'<td class="num">'+(+d.flips||0)+'x</td>'
      +'<td class="num '+cls+'">'+fmtSigned(+d.pnl||0)+'</td>'
      +'<td class="num">$'+(+d.equity||0).toFixed(2)+'</td></tr>';
  }).join("");
  el.innerHTML='<p style="font-size:13px;margin-bottom:8px"><b>'+label+'</b> &middot; <span class="mut">'+info.n+' baris, fee <b class="grn">'+fmtSigned(info.fee)+'</b>, net <b class="'+(info.pnl>=0?"grn":"red")+'">'+fmtSigned(info.pnl)+'</b></span></p>'
    +'<div class="xscroll"><table><thead><tr><th>Coin</th><th class="num">Fee</th><th class="num">Flip</th><th class="num">PNL</th><th class="num">Equity</th></tr></thead><tbody>'+rows+'</tbody></table></div>';
}
function tick(){
  try{ document.getElementById("clock").textContent=new Intl.DateTimeFormat("id-ID",{timeZone:"Asia/Jakarta",hour:"2-digit",minute:"2-digit",second:"2-digit",hour12:false}).format(new Date()); }catch(e){}
}
async function loadData(){
  try{
    var r=await fetch("lp_data.json?t="+Date.now());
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
tick(); setInterval(tick,1000);
loadData();
</script>
</body></html>"""

period_label = f"{fmt_date(period_start)} &ndash; {fmt_date(period_end)} 2026"
pnl_cls = "grn" if net_pnl > 0 else ("red" if net_pnl < 0 else "mut")
toks = {
    "__EQ__": f"${eq:.2f}",
    "__PNL__": f"+${net_pnl:.2f}" if net_pnl >= 0 else f"${net_pnl:.2f}",
    "__PNLP__": f"{(net_pnl / start * 100):+.1f}",
    "__PNLCLS__": pnl_cls,
    "__PEAK__": f"${peak:.2f}",
    "__PERIOD__": period_label,
    "__FEES__": f"${total_fees:.2f}",
    "__FLIPS__": str(total_flips),
    "__GAS__": f"{total_gas:.2f}",
    "__NCLOSED__": str(len(closed)),
    "__NOPEN__": str(len(open_pos)) if open_pos else "0",
    "__OPEN_SUB__": (f"{len(open_pos)} posisi LP aktif" if open_pos else "belum ada posisi"),
    "__STATUS__": status,
    "__NDAILY__": str(len(daily)),
    "__NCOINS__": str(len(coins_lp)),
    "__EQBAR__": f"{max(0.0, min(100.0, eq / 200.0 * 100)):.1f}",
    "__UPDLABEL__": upd_label,
    "__OPENPOS__": openpos_html,
    "__DAILYROWS__": daily_html,
    "__COINSROWS__": coins_html,
    "__CLOSEDROWS__": closed_html,
}
html = html.replace("__SVG__", svg).replace("__SNAPSHOT__", snap)
for _k, _v in toks.items():
    html = html.replace(_k, _v)
out = os.path.join(BASE, "meme.html")
open(out, "w").write(html)
print("written", out, "bytes:", len(html))
print(f"verified: {len(closed)} closed, {len(open_pos)} open, {len(daily)} daily rows, "
      f"{len(coins_lp)} coins, equity ${eq:.2f}, peak ${peak:.2f}, fees ${total_fees:.2f}, curve points {len(curve_pts)}")

try:
    os.makedirs("/home/hatch/workspace/your_files/paper-trading-dashboard", exist_ok=True)
    shutil.copy(os.path.join(BASE, "meme.html"), "/home/hatch/workspace/your_files/paper-trading-dashboard/meme.html")
    shutil.copy(os.path.join(BASE, "lp_data.json"), "/home/hatch/workspace/your_files/paper-trading-dashboard/lp_data.json")
    print("copied to your_files")
except Exception as e:
    print("copy skipped:", e)
