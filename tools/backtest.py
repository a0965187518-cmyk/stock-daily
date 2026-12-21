"""用 data/history.json 回測預測方法（最近 250 個交易日，每天只用當時以前的資料）：python tools/backtest.py
台股比較：不預測、費半（近 90 天）、台指期夜盤（近 500 天）。美股比較：台股當天漲跌（近 90 天、近 750 天）。"""
import json, math, pathlib
L = json.loads((pathlib.Path(__file__).resolve().parents[1] / "data" / "history.json").read_text("utf-8"))
NTX = L["NTX"]

def last(x, limit, incl):
    return max((d for d in L[x] if d < limit or (incl and d == limit)), default=None)

def pairs(code, driver, incl):
    out, ds = [], sorted(L[code])
    for a, b in zip(ds, ds[1:]):
        if driver == "ntx":
            x = NTX.get(b)
        elif driver:
            p, q = last(driver, a, incl), last(driver, b, incl)
            x = math.log(L[driver][q] / L[driver][p]) if p and q and p != q else 0
        else:
            x = 0
        if x is not None:
            out.append((x, math.log(L[code][b] / L[code][a])))
    return out

def test(code, driver, incl, win, days=250):
    P, err, hit, inside = pairs(code, driver, incl), [], [], []
    for t in range(len(P) - days, len(P)):
        tr = P[max(0, t - win):t]
        sxx = sum(x * x for x, _ in tr)
        b = sum(x * y for x, y in tr) / sxx if sxx else 0
        res = [y - b * x for x, y in tr][-60:]
        sd = math.sqrt(sum(r * r for r in res) / len(res))
        x, y = P[t]; f = b * x
        err.append(abs(math.exp(f) - math.exp(y)))
        if y: hit.append((f > 0) == (y > 0))
        inside.append(abs(y - f) <= 1.6 * sd)
    return [sum(v) / len(v) for v in (err, hit, inside)]

for title, codes, plans in (
        ("台股", ["TWII", "2330", "2317", "2454", "2308", "2382", "2881", "3711", "2891", "2412", "2882"],
         (("不預測", None, False, 90), ("費半 近 90 天", "SOX", False, 90), ("台指期夜盤 近 500 天", "ntx", False, 500))),
        ("美股", ["IXIC", "NVDA", "AAPL", "MSFT", "GOOGL", "AMZN", "META", "AVGO", "TSLA", "TSM", "AMD"],
         (("不預測", None, True, 90), ("台股 近 90 天", "TWII", True, 90), ("台股 近 750 天", "TWII", True, 750)))):
    print(f"{title}（{len(codes)} 檔，最近 250 個交易日）")
    for name, driver, incl, win in plans:
        e, h, i = [sum(v) / len(v) for v in zip(*(test(c, driver, incl, win) for c in codes))]
        print(f"  {name}：平均誤差 {e:.2%}　方向對 {h:.0%}　落在範圍內 {i:.0%}")
