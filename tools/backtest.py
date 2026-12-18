"""用 web/model.json 回測預測方法：python tools/backtest.py"""
import json, math, pathlib
M = json.loads((pathlib.Path(__file__).resolve().parents[1] / "web" / "model.json").read_text("utf-8"))
def last(x, limit, include):
    return max((d for d in M[x] if d < limit or (include and d == limit)), default=None)
def test(code, driver, include):
    days, X, Y = sorted(M[code]), [], []
    for a, b in zip(days, days[1:]):
        p, q = last(driver, a, include), last(driver, b, include)
        X.append(math.log(M[driver][q] / M[driver][p]) if p and q else 0)
        Y.append(math.log(M[code][b] / M[code][a]))
    n = hit = inside = up = err = flat = 0
    for i in range(25, len(Y)):
        beta = sum(x * y for x, y in zip(X[:i], Y[:i])) / sum(x * x for x in X[:i])
        res = [y - beta * x for x, y in zip(X[:i], Y[:i])][-20:]
        sd, f = math.sqrt(sum(r * r for r in res) / len(res)), beta * X[i]
        n += 1; hit += (f > 0) == (Y[i] > 0); up += Y[i] > 0
        inside += abs(Y[i] - f) < 1.6 * sd; err += abs(Y[i] - f); flat += abs(Y[i])
    return n, hit, up, inside, err, flat
for title, codes, driver, include in (("台股（依前一晚費半）", ["TWII", "2330", "2317", "2454", "2308", "2382"], "SOX", False), ("美股（依當天台股）", ["IXIC", "NVDA", "TSM", "MU", "AMD", "TSLA"], "TWII", True)):
    rows = [test(c, driver, include) for c in codes]; n, hit, up, inside, err, flat = map(sum, zip(*rows))
    print(f"{title}：{n} 筆，方向對 {hit/n:.0%}，每天猜漲 {up/n:.0%}，在範圍內 {inside/n:.0%}，平均誤差 {err/n:.2%}（猜不漲不跌 {flat/n:.2%}）")
