#!/usr/bin/env python3
"""Build dashboard v2 (professional dark terminal style + live market via Binance in-browser).
Data: verified trade list from TRACKER.md. Outputs index.html + data.json."""
import json
import os
from datetime import datetime, timezone, timedelta
WIB = timezone(timedelta(hours=7))
BASE = os.path.dirname(os.path.abspath(__file__))
trades = [tuple(t) for t in json.load(open(os.path.join(BASE, "trades.json")))]
eq = 100.0
rows_data = []
curve = [(0, 100.0)]
for n, v, coin, d, res, pnl, dt in trades:
    eq = round(eq + pnl, 2)
    curve.append((n, eq))
    rows_data.append({"n": n, "v": v, "coin": coin, "dir": d, "result": res, "pnl": pnl, "eq": eq, "date": dt})
wins = sum(1 for t in trades if t[4] == "TP")
losses = len(trades) - wins
peak = max(e for _, e in curve)
assert abs(eq - (100.0 + sum(t[5] for t in trades))) < 1e-9
avg_win = sum(t[5] for t in trades if t[4] == "TP") / wins

v6_tr = [t for t in trades if t[1] == "v6"]
v6_ev = sum(t[5] for t in v6_tr) / len(v6_tr) if v6_tr else 0.0
v6_w = sum(1 for t in v6_tr if t[4] == "TP")
v6_l = len(v6_tr) - v6_w
v6_net = sum(t[5] for t in v6_tr)

v5_tr = [t for t in trades if t[1] == "v5"]
v5_ev = sum(t[5] for t in v5_tr) / len(v5_tr) if v5_tr else 0.0
v5_w = sum(1 for t in v5_tr if t[4] == "TP")
v5_l = len(v5_tr) - v5_w
v5_net = sum(t[5] for t in v5_tr)

def _rng(ns):
    ns = sorted(ns)
    if not ns:
        return "-"
    parts, s, p = [], ns[0], ns[0]
    for n in ns[1:]:
        if n == p + 1:
            p = n
        else:
            parts.append(f"{s}–{p}" if s != p else f"{s}")
            s = p = n
    parts.append(f"{s}–{p}" if s != p else f"{s}")
    return ", ".join(parts)
v5_range = _rng([t[0] for t in v5_tr])
v6_range = _rng([t[0] for t in v6_tr])
all_range = _rng([t[0] for t in trades])
# segmen v5 ke-2: trade v5 setelah blok v6 terakhir (revert 1 Des 2026)
_v6max = max([t[0] for t in v6_tr]) if v6_tr else 0
v5_seg2 = [t for t in v5_tr if t[0] > _v6max]
v5_seg2_w = sum(1 for t in v5_seg2 if t[4] == "TP")
v5_seg2_l = len(v5_seg2) - v5_seg2_w
v5_seg2_ev = sum(t[5] for t in v5_seg2) / len(v5_seg2) if v5_seg2 else 0.0

data = {
    "updatedAt": __import__("datetime").datetime.now(__import__("datetime").timezone(__import__("datetime").timedelta(hours=7))).strftime("%Y-%m-%dT%H:%M:%S+07:00"),
    "updatedLabel": __import__("datetime").datetime.now(__import__("datetime").timezone(__import__("datetime").timedelta(hours=7))).strftime("%d %b %Y, %H:%M WIB"),
    "equity": eq, "peak": peak, "target": 500, "start": 100.0,
    "trades": rows_data,
    "wins": wins, "losses": losses,
    "avgWin": round(avg_win, 2), "avgLoss": -3.00,
    "v6": {"w": v6_w, "l": v6_l, "ev": round(v6_ev, 2)},
    "v5": {"w": v5_w, "l": v5_l, "ev": round(v5_ev, 2)},
    "status": "FLAT",
    "openPosition": None,
    "cooldownUntil": "",
    "deadline": "30 Des 2026 08:26 WIB",
    "marketSnapshot": {
        "BTC": {"price": 59678.29, "rsi": 44.3},
        "ENA": {"price": 0.1024, "rsi": 50.4},
        "DOGE": {"price": 0.05682, "rsi": 42.3},
        "SUI": {"price": 0.6689, "rsi": 50.9},
        "XRP": {"price": 0.9422, "rsi": 38.0},
        "LINK": {"price": 9.175, "rsi": 52.4},
    },
}
meta_p = os.path.join(BASE, "meta.json")
if os.path.exists(meta_p):
    data.update(json.load(open(meta_p)))
json.dump(data, open(os.path.join(BASE, "data.json"), "w"), indent=1)

# ---- SVG equity curve (dark) ----
W, H, PL, PR, PT, PB = 960, 320, 52, 18, 22, 32
emin, emax = 90, max(142, int(peak // 10 + 1) * 10)
def X(i): return PL + i / (len(curve) - 1) * (W - PL - PR)
def Y(e): return PT + (emax - e) / (emax - emin) * (H - PT - PB)
pts = " ".join(f"{X(i):.1f},{Y(e):.1f}" for i, e in curve)
area = f"{X(0):.1f},{Y(100):.1f} " + pts + f" {X(len(trades)):.1f},{Y(90):.1f} {X(0):.1f},{Y(90):.1f}"
grid = ""
for gv in range(100, emax + 1, 10):
    grid += (f'<line x1="{PL}" y1="{Y(gv):.1f}" x2="{W-PR}" y2="{Y(gv):.1f}" stroke="#1e242e" stroke-width="1"/>'
             f'<text x="{PL-8}" y="{Y(gv)+4:.1f}" text-anchor="end" font-size="11" fill="#5c6675">${gv}</text>')
peak_i, peak_e = max(curve, key=lambda p: p[1])
# kalau peak = trade terakhir, label peak & nilai akhir menumpuk — tampilkan satu saja
peak_text = "" if peak_i == len(trades) else f'<text x="{X(peak_i):.1f}" y="{Y(peak_e)-12:.1f}" text-anchor="middle" font-size="12" font-weight="600" fill="#0ecb81">Peak ${peak_e:.2f} &middot; #{peak_i}</text>'
svg = f'''<svg viewBox="0 0 {W} {H}" style="width:100%;height:auto;display:block" role="img" aria-label="Kurva equity">
<defs><linearGradient id="ag" x1="0" y1="0" x2="0" y2="1">
<stop offset="0%" stop-color="#0ecb81" stop-opacity="0.25"/><stop offset="100%" stop-color="#0ecb81" stop-opacity="0"/>
</linearGradient></defs>
{grid}
<line x1="{PL}" y1="{Y(100):.1f}" x2="{W-PR}" y2="{Y(100):.1f}" stroke="#3a4350" stroke-width="1" stroke-dasharray="4 4"/>
<polygon points="{area}" fill="url(#ag)"/>
<polyline points="{pts}" fill="none" stroke="#0ecb81" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>
<circle cx="{X(peak_i):.1f}" cy="{Y(peak_e):.1f}" r="4.5" fill="#0ecb81" stroke="#0b0e11" stroke-width="2"/>
{peak_text}
<circle cx="{X(len(trades)):.1f}" cy="{Y(eq):.1f}" r="4.5" fill="#e6e9ec" stroke="#0b0e11" stroke-width="2"/>
<text x="{X(len(trades)):.1f}" y="{Y(eq)-12:.1f}" text-anchor="end" font-size="12" font-weight="600" fill="#e6e9ec">${eq:.2f} &middot; #{len(trades)}</text>
<text x="{X(0):.1f}" y="{Y(100)-10:.1f}" font-size="12" font-weight="600" fill="#8a94a3">$100 awal</text>
<text x="{PL}" y="{H-8}" font-size="11" fill="#5c6675">Trade #0</text>
<text x="{W-PR}" y="{H-8}" font-size="11" fill="#5c6675" text-anchor="end">Trade #{len(trades)}</text>
</svg>'''

def fmt_date(iso):
    y, m, d = iso.split("-")
    return f"{int(d)} {['Jan','Feb','Mar','Apr','Mei','Jun','Jul','Agu','Sep','Okt','Nov','Des'][int(m)-1]}"

rows_html = ""
for t in reversed(rows_data):
    cls = "win" if t["result"] == "TP" else "loss"
    sign = "+" if t["pnl"] > 0 else "-" if t["pnl"] < 0 else ""
    rows_html += (f'<tr><td class="num">{t["n"]}</td><td class="mono">{fmt_date(t["date"])}</td><td>{t["v"]}</td><td>{t["coin"]}</td><td>{t["dir"]}</td>'
                  f'<td><span class="pill {cls}">{t["result"]}</span></td>'
                  f'<td class="num {cls}">{sign}${abs(t["pnl"]):.2f}</td><td class="num">${t["eq"]:.2f}</td></tr>\n')

snap = json.dumps(data)

# ---- open position panel (server-rendered first paint; JS live-updates price/PNL/bar) ----
# PRESISI: semua hitung (PNL, fraksi bar, jarak ke SL/TP) pakai angka mentah float64
# dari tracker/Binance — TIDAK ADA pembulatan sebelum hitung. Pembulatan hanya
# untuk TAMPILAN (harga 7 desimal, PNL $ 2 desimal, posisi bar 2 desimal persen).
def fmt_full(p):
    return "$" + f"{p:.7f}".rstrip("0").rstrip(".")
_op = data.get("openPosition")
if _op:
    _sp = (data.get("marketSnapshot") or {}).get(_op["coin"], {}).get("price")
    _frac = (_op["entry"] - _op["sl"]) / (_op["tp"] - _op["sl"])
    if _sp is not None:
        _pnl = ((_op["entry"] - _sp) / _op["entry"] if _op["dir"] == "SHORT" else (_sp - _op["entry"]) / _op["entry"]) * 500
        _frac = (_sp - _op["sl"]) / (_op["tp"] - _op["sl"])
        _dtp = abs(_sp - _op["tp"]) / _sp * 100
        _dsl = abs(_op["sl"] - _sp) / _sp * 100
        _pnl_txt = ("+" if _pnl >= 0 else "\u2212") + f"${abs(_pnl):.2f}"
        _pnl_cls = "grn" if _pnl >= 0 else "red"
        _dist_txt = f"Harga {fmt_full(_sp)} &middot; {_dtp:.2f}% lagi ke TP &middot; {_dsl:.2f}% ke SL &middot; update live tiap 30 dtk"
        _price_txt = fmt_full(_sp)
    else:
        _pnl_txt, _pnl_cls, _dist_txt, _price_txt = "&ndash;", "mut", "Menunggu harga live&hellip;", "&ndash;"
    _frac_c = max(0.0, min(1.0, _frac))
    _efrac = max(0.0, min(1.0, (_op["entry"] - _op["sl"]) / (_op["tp"] - _op["sl"])))
    _pill = "loss" if _op["dir"] == "SHORT" else "win"
    _opened_row = f'<div><span>Dibuka</span><b>{_op["openedAt"]}</b></div>' if _op.get("openedAt") else ""
    openpos_html = f'''<section class="panel"><h2>Posisi Open <span class="tag" style="color:var(--grn)">LIVE &middot; #{_op["n"]}</span></h2>
<div class="kv">
<div><span>Coin</span><b>{_op["coin"]} / USDT</b></div>
<div><span>Arah</span><b><span class="pill {_pill}">{_op["dir"]}</span></b></div>
<div><span>Entry</span><b class="mono">{fmt_full(_op["entry"])}</b></div>
<div><span>Stop Loss</span><b class="mono">{fmt_full(_op["sl"])} &middot; <span class="red">&minus;$3.00</span></b></div>
<div><span>Take Profit</span><b class="mono">{fmt_full(_op["tp"])} &middot; <span class="grn">+$6.00</span></b></div>
{_opened_row}<div><span>Harga sekarang</span><b class="mono" id="opPrice">{_price_txt}</b></div>
<div><span>PNL berjalan</span><b class="mono {_pnl_cls}" id="opPnl">{_pnl_txt}</b></div>
</div>
<div class="opbar"><i id="opEntryMark" style="left:{_efrac * 100:.2f}%" title="Entry"></i><b id="opMark" style="left:{_frac_c * 100:.2f}%" title="Harga sekarang"></b></div>
<div class="opbar-labels"><span>SL {fmt_full(_op["sl"])} &middot; &minus;$3.00</span><span>Entry {fmt_full(_op["entry"])}</span><span>TP {fmt_full(_op["tp"])} &middot; +$6.00</span></div>
<p class="note" id="opDist" style="margin-top:8px">{_dist_txt}</p>
</section>'''
else:
    openpos_html = '''<section class="panel"><h2>Posisi Open <span class="tag">FLAT</span></h2>
<p class="note">Tidak ada posisi open. Panel ini muncul otomatis begitu ada trade baru dibuka, dan hilang saat trade ditutup.</p></section>'''
html = """<!DOCTYPE html>
<html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Paper Trading — BTC Top-20 Futures | zupin.tech</title>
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
.opbar{position:relative;height:12px;border-radius:6px;background:linear-gradient(90deg,var(--red),#f0b90b 45%,var(--grn));margin:20px 4px 8px}
.opbar i{position:absolute;top:-4px;bottom:-4px;width:2px;background:#fff;opacity:.9}
.opbar b{position:absolute;top:50%;width:16px;height:16px;border-radius:50%;background:#fff;border:3px solid #0b0e11;transform:translate(-50%,-50%);box-shadow:0 0 0 1.5px #fff}
.opbar-labels{display:flex;justify-content:space-between;gap:8px;font-size:11.5px;color:var(--mut)}
.opbar-labels span:nth-child(2){text-align:center}
.opbar-labels span:last-child{text-align:right}
table{width:100%;border-collapse:collapse;font-size:13px}
th{font-size:10.5px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--dim);text-align:left;
padding:6px 8px;border-bottom:1px solid var(--line)}
td{padding:7px 8px;border-bottom:1px solid #171c23;text-align:left}
td.num,th.num{text-align:right}
.tscroll{max-height:1070px;overflow-y:auto;overflow-x:auto;scrollbar-width:thin;scrollbar-color:#2a3340 transparent}
.tscroll::-webkit-scrollbar{width:8px;height:8px}
.tscroll::-webkit-scrollbar-thumb{background:#2a3340;border-radius:4px}
.tscroll::-webkit-scrollbar-track{background:transparent}
.tscroll thead th{position:sticky;top:0;background:var(--panel);z-index:1}
.pill{display:inline-block;min-width:34px;text-align:center;font-size:11px;font-weight:700;padding:2px 7px;border-radius:5px}
.pill.win{color:var(--grn);background:rgba(14,203,129,.12)}
.pill.loss{color:var(--red);background:rgba(246,70,93,.12)}
.kv{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:4px 24px;font-size:13px}
.kv div{display:flex;justify-content:space-between;padding:5px 0;border-bottom:1px solid #171c23}
.kv span{color:var(--mut)}
.note{font-size:12px;color:var(--mut);line-height:1.65}
.foot{margin-top:18px;padding-top:14px;border-top:1px solid var(--line);font-size:11.5px;color:var(--dim);line-height:1.6}
#mkt td.up{color:var(--grn)} #mkt td.dn{color:var(--red)}
.dot{width:8px;height:8px;border-radius:50%;display:inline-block}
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
.daydetail table{font-size:12.5px}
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
<h1>Paper Trading <span>/ BTC Top-20 Futures</span></h1>
<span class="live"><i></i>Market Live</span>
<a href="./" style="font-size:12px;font-weight:700;color:var(--grn);text-decoration:none;border:1px solid #123f31;background:#0d1f18;padding:4px 10px;border-radius:999px">3D Office &rarr;</a>
<a href="meme.html" style="font-size:12px;font-weight:700;color:var(--grn);text-decoration:none;border:1px solid #123f31;background:#0d1f18;padding:4px 10px;border-radius:999px">Journal LP &rarr;</a>
<span class="clock">WIB <b class="mono" id="clock">--:--:--</b> &nbsp;·&nbsp; Data trade: <b id="updLabel">28 Nov 2026, 15:30 WIB</b></span>
</header>

<section class="grid">
<div class="card"><div class="l">Equity</div><div class="v num" id="kEq">__EQ__</div><div class="s">dari $100.00 &middot; <span class="grn">__PNL__ (__PNLP__%)</span></div></div>
<div class="card"><div class="l">Peak Equity</div><div class="v num">__PEAK__</div><div class="s">__PEAKDATE__ &middot; trade #__PEAKN__</div></div>
<div class="card"><div class="l">Win Rate</div><div class="v num">__WR__%</div><div class="s">__W__W / __L__L &middot; __N__ trade</div></div>
<div class="card"><div class="l">Avg Win / Loss</div><div class="v num" style="font-size:19px">__AW__ / &minus;$3.00</div><div class="s">EV __EV__/trade &middot; v5 EV __V5EV__</div></div>
<div class="card"><div class="l">Target $500</div><div class="v num">__TPROG__%</div><div class="s">sisa __TREMAIN__ &middot; stop $70</div></div>
<div class="card"><div class="l">Posisi</div><div class="v" style="font-size:19px">__STATUS__</div><div class="s">__STATUS_SUB__</div></div>
</section>

__OPENPOS__

<section class="panel"><h2>Equity Curve <span class="tag">Trade #0 &ndash; #__N__ &middot; __DATERANGE__</span></h2>
__SVG__
<div style="margin-top:12px"><div class="bar"><i style="width:__TPROG__%"></i></div>
<p class="note" style="margin-top:8px">Progress ke target $500: <b style="color:var(--txt)">__TPROG__%</b> &middot; __EQ__ dari $500. Target naik +$100 setiap tercapai. Garis putus-putus = modal awal $100.</p></div>
</section>

<section class="panel"><h2>Market — Live dari Binance <span class="tag" id="mktStatus">menghubungkan&hellip;</span></h2>
<div class="xscroll"><table id="mkt"><thead><tr><th>Coin</th><th class="num">Harga (USDT)</th><th class="num">24j</th><th class="num">RSI 5m</th><th>Rezim</th></tr></thead>
<tbody id="mktBody"><tr><td colspan="5" class="mut">Memuat harga live&hellip;</td></tr></tbody></table></div>
<p class="note" style="margin-top:10px">Harga &amp; RSI dihitung langsung di browser kamu dari Binance public API, refresh tiap 30 detik. Kalau koneksi ke Binance gagal, tampil nilai snapshot terakhir.</p>
</section>

<section class="panel"><h2>Strategi Aktif — v5 <span class="tag">Mean-Reversion &middot; MR murni</span></h2>
<div class="kv">
<div><span>Setup</span><b>MR RSI14 30 / 70 di range edge</b></div>
<div><span>Coin</span><b>ENA &middot; DOGE &middot; SUI &middot; XRP &middot; LINK</b></div>
<div><span>Entry / SL / TP</span><b class="mono">next open / 0.30% / 0.60%</b></div>
<div><span>Risiko / Reward</span><b class="mono">$3 / +$6 &middot; RR 1:2</b></div>
<div><span>MR-long</span><b>opsi C diperketat + flush filter</b></div>
<div><span>M1–M3</span><b>dihapus saat revert 1 Des</b></div>
<div><span>M4 — Cooldown</span><b>3 jam setelah SL + post-mortem</b></div>
<div><span>Checkpoint</span><b>__V5SEG2__</b></div>
<div><span>Deadline</span><b>30 Des 2026, 08:26 WIB</b></div>
</div></section>

<section class="panel"><h2>Per Strategi — Live <span class="tag">Forward Test</span></h2>
<div class="xscroll"><table><thead><tr><th>Strategi</th><th>Trade</th><th class="num">W</th><th class="num">L</th><th class="num">WR</th><th class="num">Net</th><th class="num">EV/trade</th></tr></thead><tbody>
<tr><td>v3 &middot; MR + breakout</td><td class="mono">#1&ndash;#5</td><td class="num">2</td><td class="num">3</td><td class="num">40.0%</td><td class="num">+$1.50</td><td class="num">+$0.30</td></tr>
<tr><td>v4 &middot; konfirmasi + swing SL</td><td class="mono">#6&ndash;#7</td><td class="num">0</td><td class="num">2</td><td class="num">0%</td><td class="num">&minus;$6.00</td><td class="num">&minus;$3.00</td></tr>
<tr><td><b>v5 &middot; aktif</b> — MR murni, SL 0.30% / TP 0.60%</td><td class="mono">#__V5RANGE__</td><td class="num">__V5W__</td><td class="num">__V5L__</td><td class="num">__V5WR__%</td><td class="num">__V5NET__</td><td class="num">__V5EV__</td></tr>
<tr><td>v6 &middot; beku — MR + M1&ndash;M4, SL 0.60% / TP 1.20%</td><td class="mono">#__V6RANGE__</td><td class="num">__V6W__</td><td class="num">__V6L__</td><td class="num">__V6WR__%</td><td class="num">__V6NET__</td><td class="num">__V6EV__</td></tr>
<tr><td><b>Total</b></td><td class="mono"><b>#__ALLRANGE__</b></td><td class="num"><b>__W__</b></td><td class="num"><b>__L__</b></td><td class="num"><b>__WR__%</b></td><td class="num"><b>__PNL__</b></td><td class="num"><b>__EV__</b></td></tr>
</tbody></table></div></section>

<section class="panel"><h2>Kalender PNL <span class="tag" id="calSummary"></span></h2>
<div class="calnav">
<button id="calPrev" onclick="calNav(-1)">&lsaquo; Sebelumnya</button>
<b id="calTitle">November 2026</b>
<button id="calNext" onclick="calNav(1)">Berikutnya &rsaquo;</button>
</div>
<div class="calgrid" id="calGrid"></div>
<div class="daydetail" id="calDetail"></div>
</section>

<section class="panel"><h2>Riwayat Trade <span class="tag">__N__ trade &middot; terbaru di atas &middot; scroll untuk riwayat lama</span></h2>
<div class="tscroll"><table><thead><tr><th class="num">#</th><th>Tanggal</th><th>Ver.</th><th>Coin</th><th>Arah</th><th>Hasil</th><th class="num">PNL</th><th class="num">Equity</th></tr></thead>
<tbody>
__ROWS__
</tbody></table></div></section>

<p class="foot">Sumber: tracker paper trading (data Binance) &middot; Harga live via Binance public API langsung dari browser &middot;
Riwayat trade &amp; equity diperbarui otomatis setiap ada trade baru — file data.json di repo yang sama &middot;
Paper trading only. Bukan uang asli, bukan saran beli/jual. &middot; zupin.tech</p>
</div>
<script>
var SNAPSHOT = __SNAPSHOT__;
var COINS = ["BTC","ENA","DOGE","SUI","XRP","LINK"];
function fmt(n,d){ if(n==null||isNaN(n)) return "&ndash;"; return n.toLocaleString("en-US",{minimumFractionDigits:(d==null?2:d),maximumFractionDigits:(d==null?2:d)}); }
function fmtPrice(sym,p){ if(p==null) return "&ndash;"; return sym==="BTC" ? "$"+fmt(p,2) : (p<1 ? "$"+fmt(p,5).replace(/0+$/,"").replace(/\.$/,"") : "$"+fmt(p,4)); }
function rsi(closes,period){ period=period||14; if(closes.length<period+1) return null;
  var g=0,l=0; for(var i=1;i<=period;i++){ var ch=closes[i]-closes[i-1]; if(ch>=0) g+=ch; else l-=ch; }
  var ag=g/period, al=l/period;
  for(var j=period+1;j<closes.length;j++){ var c=closes[j]-closes[j-1];
    if(c>=0){ ag=(ag*(period-1)+c)/period; al=(al*(period-1))/period; }
    else { ag=(ag*(period-1))/period; al=(al*(period-1)-c)/period; } }
  if(al===0) return 100; return 100-(100/(1+ag/al)); }
function regime(r){ if(r==null) return "&ndash;"; if(r>=70) return '<span class="red">Overbought</span>'; if(r<=30) return '<span class="grn">Oversold</span>'; return '<span class="mut">Netral</span>'; }
// PRESISI: harga live dipakai MENTAH (parseFloat dari Binance, tanpa pembulatan)
// untuk hitung PNL + posisi bar. toFixed hanya untuk string tampilan.
function fmtFull(p){ if(p==null||isNaN(p)) return "&ndash;"; var s=p.toFixed(7); s=s.replace(/0+$/,"").replace(/\.$/,""); return "$"+s; }
function renderOpenPos(live){
  var op=SNAPSHOT.openPosition; if(!op) return;
  var price=null;
  if(live && live[op.coin] && live[op.coin].price!=null) price=live[op.coin].price;
  else if(SNAPSHOT.marketSnapshot && SNAPSHOT.marketSnapshot[op.coin]) price=SNAPSHOT.marketSnapshot[op.coin].price;
  var el=document.getElementById("opPrice"); if(!el) return;
  if(price==null) return;
  el.textContent=fmtFull(price);
  var pnl=(op.dir==="SHORT"?(op.entry-price)/op.entry:(price-op.entry)/op.entry)*500;
  var pe=document.getElementById("opPnl");
  pe.textContent=(pnl>=0?"+":"\u2212")+"$"+Math.abs(pnl).toFixed(2);
  pe.className="mono "+(pnl>=0?"grn":"red");
  var frac=(price-op.sl)/(op.tp-op.sl); frac=Math.max(0,Math.min(1,frac));
  var mk=document.getElementById("opMark"); if(mk) mk.style.left=(frac*100).toFixed(2)+"%";
  var dTP=Math.abs(price-op.tp)/price*100, dSL=Math.abs(op.sl-price)/price*100;
  var dd=document.getElementById("opDist");
  if(dd) dd.textContent="Harga "+fmtFull(price)+" \u00b7 "+dTP.toFixed(2)+"% lagi ke TP \u00b7 "+dSL.toFixed(2)+"% ke SL \u00b7 update live tiap 30 dtk";
}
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
  var first=keys.length?keys[0]:"2026-11-22";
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
    var cls=t.result==="TP"?"win":"loss";
    return '<tr><td class="num">#'+t.n+'</td><td>'+t.coin+'</td><td>'+t.dir+'</td>'
      +'<td><span class="pill '+cls+'">'+t.result+'</span></td>'
      +'<td class="num '+cls+'">'+fmtSigned(t.pnl)+'</td>'
      +'<td class="num">$'+t.eq.toFixed(2)+'</td></tr>';
  }).join("");
  el.innerHTML='<p style="font-size:13px;margin-bottom:8px"><b>'+label+'</b> &middot; <span class="mut">'+info.n+' trade, '+info.w+'W/'+(info.n-info.w)+'L, net <b class="'+(info.pnl>=0?"grn":"red")+'">'+fmtSigned(info.pnl)+'</b></span></p>'
    +'<div class="xscroll"><table><thead><tr><th class="num">#</th><th>Coin</th><th>Arah</th><th>Hasil</th><th class="num">PNL</th><th class="num">Equity</th></tr></thead><tbody>'+rows+'</tbody></table></div>';
}
function renderMarket(snap, live){
  var tb=document.getElementById("mktBody"); var html="";
  COINS.forEach(function(sym){
    var s=(snap&&snap[sym])||{}; var lv=(live&&live[sym])||{};
    var price=(lv.price!=null?lv.price:s.price);
    var chg=(lv.chg!=null?lv.chg:null);
    var r=(lv.rsi!=null?lv.rsi:s.rsi);
    var chgHtml = chg==null ? '<span class="mut">&ndash;</span>' :
      '<span class="'+(chg>=0?"grn":"red")+'">'+(chg>=0?"+":"")+chg.toFixed(2)+'%</span>';
    html+='<tr><td><b>'+sym+'</b>'+(sym==="BTC"?'<span class="mut"> / USDT</span>':"")+'</td>'
      +'<td class="num mono">'+fmtPrice(sym,price)+'</td>'
      +'<td class="num mono">'+chgHtml+'</td>'
      +'<td class="num mono">'+(r==null?"&ndash;":r.toFixed(1))+'</td>'
      +'<td>'+regime(r)+'</td></tr>';
  });
  tb.innerHTML=html;
}
async function fetchLive(){
  var st=document.getElementById("mktStatus");
  try{
    var syms=COINS.map(function(c){return c+"USDT";});
    var t=await fetch("https://data-api.binance.vision/api/v3/ticker/24hr?symbols="+encodeURIComponent(JSON.stringify(syms))).then(function(r){return r.json();});
    var live={};
    t.forEach(function(x){ var sym=x.symbol.replace("USDT",""); live[sym]={price:parseFloat(x.lastPrice),chg:parseFloat(x.priceChangePercent)}; });
    await Promise.all(COINS.map(async function(sym){
      try{
        var k=await fetch("https://data-api.binance.vision/api/v3/klines?symbol="+sym+"USDT&interval=5m&limit=60").then(function(r){return r.json();});
        var closes=k.map(function(c){return parseFloat(c[4]);});
        live[sym].rsi=rsi(closes,14);
      }catch(e){}
    }));
    renderMarket(SNAPSHOT.marketSnapshot, live);
    renderOpenPos(live);
    st.textContent="live \u00b7 Binance \u00b7 refresh 30 dtk";
    st.style.color="var(--grn)";
  }catch(e){
    renderMarket(SNAPSHOT.marketSnapshot, null);
    renderOpenPos(null);
    st.textContent="offline \u00b7 snapshot "+SNAPSHOT.updatedLabel;
    st.style.color="var(--amb)";
  }
}
function tick(){
  try{ document.getElementById("clock").textContent=new Intl.DateTimeFormat("id-ID",{timeZone:"Asia/Jakarta",hour:"2-digit",minute:"2-digit",second:"2-digit",hour12:false}).format(new Date()); }catch(e){}
}
async function loadData(){
  try{
    var r=await fetch("data.json?t="+Date.now());
    if(!r.ok) return;
    var d=await r.json();
    if(d && d.updatedAt && d.updatedAt>SNAPSHOT.updatedAt){
      var oldOp=SNAPSHOT.openPosition?JSON.stringify(SNAPSHOT.openPosition):"null";
      var newOp=d.openPosition?JSON.stringify(d.openPosition):"null";
      SNAPSHOT=d;
      document.getElementById("kEq").textContent="$"+d.equity.toFixed(2);
      document.getElementById("updLabel").textContent=d.updatedLabel||d.updatedAt;
      if(newOp!==oldOp){ location.reload(); return; }
      renderOpenPos(null);
      if(calCur) renderCalendar();
    }
  }catch(e){}
}
renderMarket(SNAPSHOT.marketSnapshot, null);
renderOpenPos(null);
calInit();
fetchLive(); setInterval(fetchLive,30000);
tick(); setInterval(tick,1000);
loadData(); setInterval(loadData,30000);
</script>
</body></html>"""
n_tr = len(trades)
pnl_tot = eq - 100.0
# ---- status card: posisi + cooldown (dinamis dari meta.json, bukan hardcode) ----
_status = data.get("status", "FLAT")
_cd_until = (data.get("cooldownUntil") or "").replace(" WIB", "")
_cd_active = False
if _cd_until:
    try:
        _ch, _cm = map(int, _cd_until.split(":"))
        _now = datetime.now(WIB)
        _delta = ((_ch * 60 + _cm) - (_now.hour * 60 + _now.minute)) % 1440
        _cd_active = 0 < _delta <= 180  # cooldown M4 = 3 jam; kalau habis dalam 3 jam ke depan, masih aktif
    except Exception:
        _cd_active = False
if _status.startswith("OPEN"):
    _sp = _status.split()
    _status_v, _status_s = " ".join(_sp[:2]), " ".join(_sp[2:])
    if _cd_active:
        _status_s += (" · " if _status_s else "") + "M4 cooldown s/d " + _cd_until + " WIB"
else:
    _status_v = "FLAT"
    _status_s = ("M4 cooldown s/d " + _cd_until + " WIB") if _cd_active else "tidak ada cooldown aktif"
_peak_date_iso = [t[6] for t in trades if t[0] == peak_i][0]
peak_date = fmt_date(_peak_date_iso) + " " + _peak_date_iso[:4]
date_range = f"{fmt_date(trades[0][6])}–{fmt_date(trades[-1][6])} {trades[-1][6][:4]}"
toks = {"__N__": str(n_tr), "__W__": str(wins), "__L__": str(losses),
 "__OPENPOS__": openpos_html,
 "__STATUS__": _status_v, "__STATUS_SUB__": _status_s,
 "__EQ__": f"${eq:.2f}", "__PNL__": f"+${pnl_tot:.2f}" if pnl_tot >= 0 else f"${pnl_tot:.2f}",
 "__PNLP__": f"{pnl_tot:+.1f}", "__PEAK__": f"${peak:.2f}", "__PEAKN__": str(peak_i),
 "__PEAKDATE__": peak_date, "__DATERANGE__": date_range,
 "__WR__": f"{wins / n_tr * 100:.1f}", "__AW__": f"+${avg_win:.2f}",
 "__EV__": f"+${sum(t[5] for t in trades) / n_tr:.2f}", "__V6EV__": f"+${v6_ev:.2f}",
 "__V5EV__": f"+${v5_ev:.2f}", "__V5W__": str(v5_w), "__V5L__": str(v5_l),
 "__V5NET__": f"+${v5_net:.2f}", "__V5WR__": f"{v5_w / len(v5_tr) * 100:.1f}",
 "__V5RANGE__": v5_range,
 "__V6W__": str(v6_w), "__V6L__": str(v6_l),
 "__V6NET__": f"+${v6_net:.2f}", "__V6WR__": f"{v6_w / len(v6_tr) * 100:.1f}",
 "__V6RANGE__": v6_range, "__ALLRANGE__": all_range,
 "__V5SEG2__": f"sejak revert 1 Des: {len(v5_seg2)} trade, {v5_seg2_w}W/{v5_seg2_l}L, EV +${v5_seg2_ev:.2f}",
 "__TPROG__": f"{eq / 500 * 100:.1f}", "__TREMAIN__": f"${500 - eq:.2f}"}
html = html.replace("__SVG__", svg).replace("__ROWS__", rows_html).replace("__SNAPSHOT__", snap).replace("28 Nov 2026, 15:30 WIB", data["updatedLabel"])
for _k, _v in toks.items():
    html = html.replace(_k, _v)
out = os.path.join(BASE, "trade.html")
open(out, "w").write(html)
print("written", out, "bytes:", len(html))
print(f"verified: {len(trades)} trades, {wins}W/{losses}L, equity ${eq:.2f}, peak ${peak:.2f}")

import shutil
shutil.copy(os.path.join(BASE, "trade.html"), "/home/hatch/workspace/your_files/paper-trading-dashboard/trade.html")
shutil.copy(os.path.join(BASE, "data.json"), "/home/hatch/workspace/your_files/paper-trading-dashboard/data.json")
print("copied to your_files")
