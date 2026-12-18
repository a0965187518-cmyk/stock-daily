"""把缺少的收盤價補進 web/model.json：python tools/fetch_prices.py
只補已收盤的交易日，不改既有日期。資料來自 Yahoo Finance，非官方介面，可能變動。"""
import datetime as dt, json, pathlib, urllib.request
from zoneinfo import ZoneInfo
PATH = pathlib.Path(__file__).resolve().parents[1] / "web" / "model.json"
TW, US = ZoneInfo("Asia/Taipei"), ZoneInfo("America/New_York")
SYMBOL = {"TWII": "%5ETWII", "IXIC": "%5EIXIC", "SOX": "%5ESOX"}

def fetch(code, span="1mo"):
    symbol = SYMBOL.get(code, code + ".TW" if code.isdigit() else code)
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range={span}&interval=1d"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)["chart"]["result"][0]

def closes(code, result, now):
    taiwan = code == "TWII" or code.isdigit()
    zone, end = (TW, dt.time(13, 45)) if taiwan else (US, dt.time(16, 15))
    local, out = now.astimezone(zone), {}
    for ts, close in zip(result["timestamp"], result["indicators"]["quote"][0]["close"]):
        day = dt.datetime.fromtimestamp(ts, zone).date()
        if day == local.date():
            if local.time() < end:
                continue                      # 還沒收盤，不存盤中價
            if close is None:
                close = result["meta"].get("regularMarketPrice")
        if close is not None:
            out[day.isoformat()] = round(close, 4)
    return out

def main():
    model, now = json.loads(PATH.read_text("utf-8")), dt.datetime.now(dt.timezone.utc)
    top = json.loads((PATH.parent / "data.json").read_text("utf-8")).get("top", {})
    for code in ["TWII", "IXIC", "SOX", *top.get("tw", []), *top.get("us", [])]:
        model.setdefault(code, {})            # 新加入的股票先補 6 個月
    for code, history in model.items():
        got = closes(code, fetch(code, "1mo" if history else "6mo"), now)
        new = {d: c for d, c in got.items() if not history or d > max(history)}
        history.update(new)
        print(code, new or "沒有新的收盤價")
    PATH.write_text(json.dumps(model), "utf-8")

if __name__ == "__main__":
    main()
