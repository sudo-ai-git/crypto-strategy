#!/usr/bin/env python3
"""VoltVolt — publishable live-tracker page generator.

Reads the forward-tracker ledger/equity JSON and renders a clean, honest
`tracker.html` (same brand as the landing page) showing the live equity
curve and current portfolio. Run daily (by the cron or manually) so the
public tracker stays fresh. Emits NOTHING on success (quiet watchdog).

Uses naive token replacement (NOT str.format) so the CSS/JS braces in the
template are untouched.
"""
import json, os, sys
from pathlib import Path

HERE = Path(__file__).parent
DATA = HERE / "data"
TRACK = DATA / "forward_track.jsonl"
EQUITY = DATA / "forward_equity.json"
OUT = HERE / "tracker.html"

# Deliberately styled with the same brand as the landing page.
def _load():
    try:
        eq = json.loads(EQUITY.read_text())
    except Exception:
        eq = {"start_equity": 1.0, "curve": [], "n_days": 0, "as_of": "unknown"}
    curve = eq.get("curve", [])
    equity = curve[-1]["equity"] if curve else 1.0
    days = len(curve)
    as_of = eq.get("as_of", "n/a")

    candidates = 0
    n_assets = 0
    positions_rows = ""
    if TRACK.exists():
        rows = [json.loads(l) for l in TRACK.read_text().strip().splitlines() if l.strip()]
        if rows:
            last = rows[-1]
            candidates = len(last.get("target_weights", {}))
            n_assets = last.get("n_assets", 0)
            top = last.get("top_signal", {})
            for sym, w in sorted(last.get("target_weights", {}).items(), key=lambda x: -x[1]):
                positions_rows += f"<tr><td>{sym}</td><td>{w:.3f}</td><td>{top.get(sym,'-')}</td></tr>"
    return equity, days, candidates, n_assets, positions_rows, as_of, json.dumps({"curve": curve})


def build():
    equity, days, candidates, n_assets, positions_rows, as_of, eq_json = _load()

    if positions_rows:
        positions_block = ("<table><thead><tr><th>Asset</th><th>Weight</th><th>p_up</th></tr></thead>"
                           "<tbody>" + positions_rows + "</tbody></table>")
    else:
        positions_block = ("<p class='sub'>Currently in cash (no signal above threshold). "
                           "Waiting for a real edge.</p>")

    warn = ("<div class='warn'><b>Honest read:</b> This is a <i>paper</i> track (simulated fills at 5bp, "
            "no slippage), and it is short. Backtested OOS ~56% CAGR over ~140d does not guarantee this "
            "live record. We publish it so you can see the real (including losing) outcomes, not "
            "cherry-picked ones.</div>")

    html = f'''<!DOCTYPE html>
<html lang="en"><head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>VoltVolt — Live Forward Tracker (honest paper record)</title>
<style>
:root {{ --bg:#0b0f14; --panel:#121821; --line:#1f2a37; --txt:#e6edf3; --dim:#8b98a5; --acc:#3fd18b; }}
* {{ box-sizing:border-box; margin:0; padding:0; }}
body {{ background:var(--bg); color:var(--txt); font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif; line-height:1.55; padding:40px 20px; }}
.wrap {{ max-width:860px; margin:0 auto; }}
h1 {{ font-size:1.9rem; font-weight:800; }}
.kicker {{ color:var(--acc); letter-spacing:.12em; text-transform:uppercase; font-size:12px; font-weight:600; }}
.sub {{ color:var(--dim); margin:10px 0 26px; max-width:680px; }}
.cards {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(160px,1fr)); gap:14px; margin:20px 0; }}
.card {{ background:var(--panel); border:1px solid var(--line); border-radius:12px; padding:18px; }}
.metric {{ font-size:1.9rem; font-weight:800; }}
.lab {{ color:var(--dim); font-size:.82rem; margin-top:2px; }}
svg {{ width:100%; height:220px; background:var(--panel); border:1px solid var(--line); border-radius:12px; margin:10px 0; }}
.warn {{ background:rgba(210,153,34,.08); border:1px solid rgba(210,153,34,.35); border-radius:10px; padding:16px; font-size:.92rem; margin:18px 0; }}
table {{ width:100%; border-collapse:collapse; font-size:.9rem; margin:12px 0; }}
th,td {{ text-align:left; padding:8px 10px; border-bottom:1px solid var(--line); }}
th {{ color:var(--dim); }}
.updated {{ color:var(--dim); font-size:.82rem; margin-top:20px; }}
a {{ color:#58a6ff; }}
</style></head><body><div class="wrap">
  <div class="kicker">Honest Paper Track — Not Financial Advice</div>
  <h1>VoltVolt — Live Forward Tracker</h1>
  <p class="sub">The V3_4h_iv_vt20 strategy, traded on paper forward from the launch date, recorded daily. Every losing streak is published here. No fabricated performance.</p>

  <div class="cards">
    <div class="card"><div class="metric">{equity:.3f}</div><div class="lab">Current Equity (start 1.000)</div></div>
    <div class="card"><div class="metric">{days}</div><div class="lab">Track Days</div></div>
    <div class="card"><div class="metric">{candidates}</div><div class="lab">Positions Held</div></div>
    <div class="card"><div class="metric">{n_assets}</div><div class="lab">Assets Scanned</div></div>
  </div>

  <svg viewBox="0 0 820 220" preserveAspectRatio="none" id="eq" role="img" aria-label="Equity curve"></svg>

  {positions_block}
  {warn}

  <a href="/crypto-strategy/">← Back to VoltVolt landing</a>
  <div class="updated">Last update: {as_of} UTC. Data comes from the daily forward-tracker run and is append-only (verifiable history).</div>
</div>
<script>
  var EQUITY = {eq_json};
  (function(){{
    var pts = EQUITY.curve || [];
    if(!pts.length)return;
    var w=820,h=220,pad=30;
    var min=Math.min(0.9); for(var i=0;i<pts.length;i++) min=Math.min(min,pts[i].equity);
    var max=Math.max(1.1); for(var j=0;j<pts.length;j++) max=Math.max(max,pts[j].equity);
    var sx=function(i){{return pad+(i/(Math.max(1,pts.length-1)))*(w-2*pad);}};
    var sy=function(v){{return h-pad-(v-min)/((max-min)||1)*(h-2*pad);}};
    var path='M'; for(var k=0;k<pts.length;k++){{ path+=(k?' L ':'')+sx(k).toFixed(1)+','+sy(pts[k].equity).toFixed(1); }}
    var svg=document.getElementById('eq');
    svg.innerHTML='<line x1="'+pad+'" y1="'+sy(1.0)+'" x2="'+(w-pad)+'" y2="'+sy(1.0)+'" stroke="#2a3a4a" stroke-dasharray="4 4"/>'
      +'<path d="'+path+'" fill="none" stroke="#3fd18b" stroke-width="2.5"/>';
  }})();
</script>
</body></html>
'''
    OUT.write_text(html)
    return html


if __name__ == "__main__":
    try:
        build()
    except Exception as e:
        print(f"ERR: tracker page build failed: {e}", file=sys.stderr)
        sys.exit(1)
