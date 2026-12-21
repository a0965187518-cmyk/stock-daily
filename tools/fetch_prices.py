"""把缺少的收盤價補進 web/model.json：python tools/fetch_prices.py
只補已收盤的交易日，不改既有日期。另外把最近一個已收盤交易日的盤中走勢寫進 web/intraday.json。
data/history.json 保留每檔約 800 個交易日的收盤價，以及台指期夜盤的漲跌（NTX），給預測用，不發布到網頁。
資料來自 Yahoo Finance，非官方介面，可能變動。"""
import datetime as dt, json, math, pathlib, ssl, urllib.request
from zoneinfo import ZoneInfo
PATH = pathlib.Path(__file__).resolve().parents[1] / "web" / "model.json"
LONG = PATH.parents[1] / "data" / "history.json"
KEEP = 800
TW, US = ZoneInfo("Asia/Taipei"), ZoneInfo("America/New_York")
SYMBOL = {"TWII": "%5ETWII", "IXIC": "%5EIXIC", "SOX": "%5ESOX"}

def fetch(code, span="1mo", step="1d"):
    symbol = SYMBOL.get(code, code + ".TW" if code.isdigit() else code)
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range={span}&interval={step}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)["chart"]["result"][0]

def market(code):
    """時區，以及 Yahoo 有收盤價的時間（台股延遲約 20 分鐘，較早時改用證交所）"""
    return (TW, dt.time(13, 55)) if code == "TWII" or code.isdigit() else (US, dt.time(16, 3))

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

def twse(codes, now):
    """證交所即時資訊的今天收盤價。個股 13:30、指數 13:33 才是收盤價，還沒到就不回傳。"""
    ch = "|".join("tse_t00.tw" if c == "TWII" else f"tse_{c}.tw" for c in codes)
    req = urllib.request.Request(f"https://mis.twse.com.tw/stock/api/getStockInfo.jsp?ex_ch={ch}&json=1&delay=0",
                                 headers={"User-Agent": "Mozilla/5.0"})
    # 證交所憑證缺 Subject Key Identifier，Python 3.13 起的嚴格格式檢查會拒絕；憑證鏈與網域仍照常驗證
    ctx = ssl.create_default_context()
    ctx.verify_flags &= ~ssl.VERIFY_X509_STRICT
    with urllib.request.urlopen(req, timeout=20, context=ctx) as r:
        rows = json.load(r)["msgArray"]
    today, out = now.astimezone(TW).strftime("%Y%m%d"), {}
    for m in rows:
        code, end = ("TWII", "13:33:00") if m["c"] == "t00" else (m["c"], "13:30:00")
        if m.get("d") == today and m.get("t", "") >= end and m.get("z", "-") != "-":
            out[code] = round(float(m["z"]), 4)
    return out

def night():
    """台指期夜盤：最近月契約的最後成交價相對前一天結算價的漲跌（對數）。夜盤 05:00 收盤，到 15:00 新夜盤開始前都是這個值。"""
    body = json.dumps({"MarketType": "1", "SymbolType": "F", "KindID": "1", "CID": "TXF", "ExpireMonth": "",
                       "RowSize": "全部", "PageNo": "", "SortColumn": "", "AscDesc": "A"}).encode()
    req = urllib.request.Request("https://mis.taifex.com.tw/futures/api/getQuoteList", data=body, headers={
        "User-Agent": "Mozilla/5.0", "Content-Type": "application/json;charset=UTF-8",
        "Origin": "https://mis.taifex.com.tw", "Referer": "https://mis.taifex.com.tw/futures/"})
    with urllib.request.urlopen(req, timeout=20) as r:
        rows = json.load(r)["RtData"]["QuoteList"]
    for q in rows:                            # 第一筆是現貨，接著依到期月份排序
        if q["SymbolID"].endswith("-M") and q.get("CLastPrice") and q.get("CRefPrice") and q.get("CTotalVolume"):
            return math.log(float(q["CLastPrice"]) / float(q["CRefPrice"])), q
    return None, None

def save_long(model, now):
    """把收盤價併入 data/history.json；新代號先抓 5 年。早上順便記下剛收盤的夜盤。"""
    try:
        long = json.loads(LONG.read_text("utf-8"))
    except (OSError, ValueError):
        long = {}
    for code, history in model.items():
        if code not in long:
            try:
                long[code] = closes(code, fetch(code, "5y"), now)
            except Exception as e:
                print(code, "長期資料抓取失敗：", e)
                long[code] = {}
        long[code].update(history)
        long[code] = dict(sorted(long[code].items())[-KEEP:])
    local = now.astimezone(TW)
    if local.weekday() < 5 and dt.time(5, 5) <= local.time() < dt.time(14, 50):
        try:
            change, q = night()
            if change is not None:
                ntx = long.setdefault("NTX", {})
                ntx[local.date().isoformat()] = round(change, 6)
                long["NTX"] = dict(sorted(ntx.items())[-KEEP:])
                print(f"台指期夜盤 {q['DispCName']} {q['CLastPrice']}（前一天結算 {q['CRefPrice']}，{change:+.2%}）")
            else:
                print("台指期夜盤沒有成交資料")
        except Exception as e:
            print("台指期夜盤抓取失敗：", e)
    LONG.parent.mkdir(exist_ok=True)
    LONG.write_text("{\n" + ",\n".join(f"{json.dumps(k)}:{json.dumps(v, separators=(',', ':'))}"
                                        for k, v in long.items()) + "\n}\n", "utf-8")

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
        # 最後一天可以更正：收盤後 5 分鐘抓的價格可能還會微調
        new = {d: c for d, c in got.items() if not history or d > max(history) or (d == max(history) and c != history[d])}
        history.update(new)
        print(code, new or "沒有新的收盤價")
    local = now.astimezone(TW)
    today, tw = local.date().isoformat(), [c for c in model if market(c)[0] is TW]
    if dt.time(13, 30) <= local.time() and any(today not in model[c] for c in tw):
        try:
            got = twse(tw, now)
            # 要全部到齊才寫入，避免只有部分股票有今天收盤價
            if all(c in got or today in model[c] for c in tw):
                for c in tw:
                    model[c].setdefault(today, got.get(c))
                print("證交所收盤價", got)
            else:
                print("證交所收盤價還沒到齊：", sorted(set(tw) - set(got)))
        except Exception as e:
            print("證交所收盤價抓取失敗：", e)
    PATH.write_text(json.dumps(model), "utf-8")
    save_long(model, now)
    intraday([*top.get("tw", []), *top.get("us", [])], now)

if __name__ == "__main__":
    main()
