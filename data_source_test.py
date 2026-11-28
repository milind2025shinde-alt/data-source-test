from flask import Flask, jsonify, render_template_string, request
import requests
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

app = Flask(__name__)

YAHOO_CHART_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"
}

PAGE = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Independent Data Source Test</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#0b1220;color:#e8eef9;font-family:Arial,sans-serif;padding:18px}
.wrap{max-width:900px;margin:auto}.header{background:#172338;border:1px solid #263b58;border-radius:16px;padding:18px;margin-bottom:16px}
h1{margin:0 0 8px;font-size:24px}.muted{color:#9fb1ca}.controls{display:flex;gap:10px;flex-wrap:wrap;margin:15px 0}
input,button{font-size:16px;padding:12px;border-radius:10px;border:1px solid #304662}input{background:#101a2c;color:#fff;width:150px;text-transform:uppercase}
button{background:#55c8f4;color:#07111f;font-weight:bold;border:0;cursor:pointer}button:disabled{opacity:.6}
.card{background:#142239;border:1px solid #2a4565;border-radius:16px;padding:16px;margin:12px 0}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:10px}.metric{background:#0f1b2e;padding:12px;border-radius:12px}.label{color:#9fb1ca;font-size:13px}.value{font-size:20px;font-weight:bold;margin-top:6px;overflow-wrap:anywhere}
.badge{display:inline-block;padding:6px 10px;border-radius:20px;font-weight:bold;background:#39465b}.ok{background:#1f684d}.warn{background:#805b1c}.fail{background:#773636}
table{width:100%;border-collapse:collapse;margin-top:12px}th,td{text-align:left;padding:9px;border-bottom:1px solid #283b54;font-size:14px}small{color:#9fb1ca}.note{background:#2b2630;border:1px solid #5e4b5a;padding:12px;border-radius:12px;margin-top:12px}
</style></head><body><div class="wrap">
<div class="header"><h1>🧪 Independent Data Source Test</h1><div class="muted">Standalone test page — does not modify your BTST/STBT scanner.</div>
<div class="controls"><input id="symbol" value="BEL" placeholder="NSE symbol"><button id="refresh" onclick="loadData()">TEST / REFRESH</button></div>
<div class="muted">NSE symbols are automatically suffixed with .NS (example: BEL → BEL.NS).</div></div>
<div id="result"><div class="card">Enter a symbol and press TEST / REFRESH.</div></div>
<div class="note"><b>Data disclaimer:</b> Yahoo Finance chart feed is unofficial and may be delayed, rate-limited, or incomplete. A recent timestamp does not guarantee exchange-real-time data. This page will not label the feed as verified live.</div>
</div>
<script>
function fmt(v){return v==null||!Number.isFinite(Number(v))?'—':Number(v).toLocaleString('en-IN',{maximumFractionDigits:2});}
async function loadData(){
 const btn=document.getElementById('refresh'); const sym=document.getElementById('symbol').value.trim().toUpperCase();
 if(!sym){alert('Enter a stock symbol');return;} btn.disabled=true;btn.textContent='Loading…';
 document.getElementById('result').innerHTML='<div class="card">Fetching chart data…</div>';
 try{const r=await fetch('/api/test?symbol='+encodeURIComponent(sym));const d=await r.json();if(!r.ok||d.error)throw new Error(d.error||'Request failed');
 const badgeClass=d.data_age_seconds<=300?'warn':d.data_age_seconds<=1800?'warn':'fail';
 document.getElementById('result').innerHTML=`<div class="card"><h2>${d.symbol} <span class="badge ${badgeClass}">${d.feed_status}</span></h2>
 <div class="grid"><div class="metric"><div class="label">Last price (last candle close)</div><div class="value">₹${fmt(d.ltp)}</div></div>
 <div class="metric"><div class="label">VWAP (today's returned candles)</div><div class="value">₹${fmt(d.vwap)}</div></div>
 <div class="metric"><div class="label">Data age</div><div class="value">${d.data_age_text}</div></div>
 <div class="metric"><div class="label">Returned candles</div><div class="value">${d.candle_count}</div></div></div>
 <p class="muted">Last candle timestamp (IST): ${d.last_candle_ist||'—'}</p><p class="muted">Last candle: O ₹${fmt(d.last_candle.open)} | H ₹${fmt(d.last_candle.high)} | L ₹${fmt(d.last_candle.low)} | C ₹${fmt(d.last_candle.close)} | Volume ${fmt(d.last_candle.volume)}</p>
 <table><thead><tr><th>Time (IST)</th><th>Open</th><th>High</th><th>Low</th><th>Close</th><th>Volume</th></tr></thead><tbody>${d.recent_candles.map(c=>`<tr><td>${c.time}</td><td>${fmt(c.open)}</td><td>${fmt(c.high)}</td><td>${fmt(c.low)}</td><td>${fmt(c.close)}</td><td>${fmt(c.volume)}</td></tr>`).join('')}</tbody></table>
 <p class="muted">Source: Yahoo Finance unofficial chart endpoint • fetched ${d.fetched_at_ist}</p></div>`;
 }catch(e){document.getElementById('result').innerHTML=`<div class="card"><span class="badge fail">FAILED</span><h3>Data request failed</h3><p>${e.message}</p><small>Check symbol spelling, internet connection, or Yahoo rate limits.</small></div>`;}
 finally{btn.disabled=false;btn.textContent='TEST / REFRESH';}}
</script></body></html>'''


def get_yahoo_data(symbol: str):
    symbol = symbol.strip().upper()
    if not symbol:
        raise ValueError("Symbol is required")
    yahoo_symbol = symbol if symbol.endswith(".NS") or symbol.endswith(".BO") else f"{symbol}.NS"
    params = {"interval": "5m", "range": "1d", "includePrePost": "false"}
    response = requests.get(YAHOO_CHART_URL.format(symbol=yahoo_symbol), params=params, headers=HEADERS, timeout=15)
    response.raise_for_status()
    payload = response.json()
    chart = payload.get("chart", {})
    if chart.get("error"):
        raise RuntimeError(str(chart["error"]))
    result = (chart.get("result") or [None])[0]
    if not result:
        raise RuntimeError("No chart result returned")
    timestamps = result.get("timestamp") or []
    quote = (result.get("indicators", {}).get("quote") or [{}])[0]
    opens, highs, lows, closes, volumes = [quote.get(k) or [] for k in ("open", "high", "low", "close", "volume")]
    candles = []
    for i, ts in enumerate(timestamps):
        values = [opens[i] if i < len(opens) else None, highs[i] if i < len(highs) else None,
                 lows[i] if i < len(lows) else None, closes[i] if i < len(closes) else None,
                 volumes[i] if i < len(volumes) else 0]
        if any(v is None for v in values[:4]):
            continue
        dt = datetime.fromtimestamp(ts, timezone.utc).astimezone(ZoneInfo("Asia/Kolkata"))
        candles.append({"timestamp": ts, "time": dt.strftime("%d-%b %H:%M"), "open": values[0],
                       "high": values[1], "low": values[2], "close": values[3], "volume": values[4] or 0})
    if not candles:
        raise RuntimeError("No valid 5-minute candles returned for this symbol")
    total_pv = total_vol = 0
    for c in candles:
        typical = (c["high"] + c["low"] + c["close"]) / 3
        vol = float(c["volume"] or 0)
        total_pv += typical * vol
        total_vol += vol
    vwap = total_pv / total_vol if total_vol > 0 else None
    now_utc = datetime.now(timezone.utc)
    last_dt = datetime.fromtimestamp(candles[-1]["timestamp"], timezone.utc)
    age = max(0, int((now_utc - last_dt).total_seconds()))
    if age <= 300:
        status = "RECENT DATA — NOT VERIFIED LIVE"
    elif age <= 1800:
        status = "POSSIBLY DELAYED"
    else:
        status = "STALE DATA"
    fetched = now_utc.astimezone(ZoneInfo("Asia/Kolkata")).strftime("%d-%b-%Y %H:%M:%S")
    return {
        "symbol": yahoo_symbol, "ltp": candles[-1]["close"], "vwap": vwap,
        "candle_count": len(candles), "last_candle": candles[-1],
        "last_candle_ist": datetime.fromtimestamp(candles[-1]["timestamp"], timezone.utc).astimezone(ZoneInfo("Asia/Kolkata")).strftime("%d-%b-%Y %H:%M:%S"),
        "data_age_seconds": age, "data_age_text": f"{age//60} min {age%60} sec",
        "feed_status": status, "fetched_at_ist": fetched,
        "recent_candles": candles[-10:][::-1]
    }


@app.route("/")
def index():
    return render_template_string(PAGE)



@app.route("/api/test")
def api_test():
    try:
        symbol = request.args.get("symbol", "BEL")
        return jsonify(get_yahoo_data(symbol))
    except Exception as exc:
        return jsonify({"error": str(exc)}), 502



@app.route("/health")
def health():
    return jsonify({"status": "ok", "service": "independent-data-source-test"})



if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
