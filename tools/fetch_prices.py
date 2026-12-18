"""把缺少的收盤價補進 web/model.json：python tools/fetch_prices.py
只補已收盤的交易日，不改既有日期。另外把最近一個已收盤交易日的盤中走勢寫進 web/intraday.json。
資料來自 Yahoo Finance，非官方介面，可能變動。"""
import datetime as dt, json, pathlib, urllib.request
from zoneinfo import ZoneInfo
PATH = pathlib.Path(__file__).resolve().parents[1] / "web" / "model.json"
TW, US = ZoneInfo("Asia/Taipei"), ZoneInfo("America/New_York")
SYMBOL = {"TWII": "%5ETWII", "IXIC": "%5EIXIC", "SOX": "%5ESOX"}

def fetch(code, span="1mo", step="1d"):
    symbol = SYMBOL.get(code, code + ".TW" if code.isdigit() else code)
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range={span}&interval={step}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)["chart"]["result"][0]

def market(code):
    """時區，以及收盤價確定的時間"""
    return (TW, dt.time(13, 45)) if code == "TWII" or code.isdigit() else (US, dt.time(16, 15))

def closes(code, result, now):
    zone, end = market(code)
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

def intraday(codes, now):
    """每檔最近一個已收盤交易日的 5 分鐘走勢。只給圖表用，抓不到就保留舊的，不影響預測。"""
    path = PATH.with_name("intraday.json")
    try:
        saved = json.loads(path.read_text("utf-8"))
    except (OSError, ValueError):
        saved = {}
    out = {c: saved[c] for c in codes if c in saved}
    for code in codes:
        try:
            result, (zone, end) = fetch(code, "1d", "5m"), market(code)
            day, local = dt.datetime.fromtimestamp(result["timestamp"][-1], zone).date(), now.astimezone(zone)
            if day == local.date() and local.time() < end:
                continue                      # 還在盤中
            prices = [round(c, 2) for c in result["indicators"]["quote"][0]["close"] if c is not None]
            if len(prices) > 1:
                out[code] = {"date": day.isoformat(), "v": prices}
        except Exception as e:
            print(code, "盤中走勢沒有更新：", e)
    path.write_text(json.dumps(out, separators=(",", ":")), "utf-8")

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
    intraday([*top.get("tw", []), *top.get("us", [])], now)

if __name__ == "__main__":
    main()
