"""把日報重點推播到 LINE：python tools/notify.py tw-am|tw-close|us-am|us-close|fail [網址]
需要環境變數 LINE_CHANNEL_TOKEN（Messaging API 的 Channel access token）與 LINE_USER_ID（你的 User ID）。
沒設定就只印出訊息、不推播。由 GitHub Actions 呼叫，金鑰存在 repo 的 Secrets。"""
import json, os, pathlib, sys, urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
PAGE = "https://a0965187518-cmyk.github.io/stock-daily/"


def pct(a, b):
    return f"{(b / a - 1) * 100:+.2f}%"


def num(x):
    return f"{x:,.0f}" if float(x).is_integer() else f"{x:,.2f}"


def row(F, code, D=None):
    r = next((r for r in F.get("rows", []) if r["code"] == code), None)
    if r and not r.get("name") and D:
        r = dict(r, name=D["names"].get(code, code))
    return r


def forecast_lines(F, codes, D):
    lines = []
    for code in codes:
        r = row(F, code, D)
        if r:
            lines.append(f"{r['name']} 預測 {num(r['pred'])}（{pct(r['last'], r['pred'])}），範圍 {num(r['lo'])}–{num(r['hi'])}"
                         + (f"\n　※ {r['note']}" if r.get("note") else ""))
    return lines


def hit(r):
    # 和後台同一套規則：收平盤不算對
    return r["close"] > r["last"] if r["pred"] >= r["last"] else r["close"] < r["last"]


def result_lines(F, codes, D):
    lines = []
    for code in codes:
        r = row(F, code, D)
        if r and r.get("close") is not None:
            lines.append(f"{'✅' if hit(r) else '❌'} {r['name']} 收 {num(r['close'])}（{pct(r['last'], r['close'])}），預測 {num(r['pred'])}（{pct(r['last'], r['pred'])}）")
    done = [r for r in F.get("rows", []) if r["code"] not in ("TWII", "IXIC") and r.get("close") is not None]
    if done:
        lines += ["", f"熱門股漲跌方向：{len(done)} 檔對 {sum(map(hit, done))} 檔"]
    return lines


def day_of(F):
    return F.get("target", "").replace("收盤預測", "")


def tw_am(D):
    v, F = D["verdict"], D["forecast"]["tw"]
    fresh = v.get("date") == F.get("date")     # 早報新聞還沒寫好時，只發數字
    lines = [f"📈 {day_of(F)} 台股預測" + (f"：{v['title']}（信心{v['confidence']}）" if fresh else "")]
    lines += ([v["text"]] if fresh else []) + [""] + forecast_lines(F, ("TWII", "2330"), D)
    if fresh:
        ids = {n["id"]: n for n in D.get("news", [])}
        top = [ids[i] for i in v.get("basis", []) if i in ids][:3]
        if top:
            lines += ["", "重點新聞："] + [f"・{n['direction']} {(n['company'] + '：') if n.get('company') else ''}{n['title']}" for n in top]
    return lines


def tw_close(D):
    F = D["forecast"]["tw"]
    return [f"🔔 {day_of(F)} 台股對答案", ""] + result_lines(F, ("TWII", "2330"), D)


def us_am(D):
    F = D["forecast"]["us"]
    return [f"🌙 {day_of(F)} 美股預測", ""] + forecast_lines(F, ("IXIC", "NVDA", "TSM"), D)


def us_close(D):
    F = D["forecast"]["us"]
    # 台股休市那天沒有新的美股預測，forecast 還是上一次的：不可把舊結果再發一次
    latest = next((m["dates"][-1] for m in D["markets"]["idx"] if m["code"] == "IXIC"), None)
    if F.get("date") != latest or not any(r.get("close") is not None for r in F.get("rows", [])):
        return ["🔔 美股已收盤", "這天沒有美股預測，沒有對答案。"]
    return [f"🔔 {day_of(F)} 美股對答案", ""] + result_lines(F, ("IXIC", "NVDA", "TSM"), D)


KINDS = {"tw-am": tw_am, "tw-close": tw_close, "us-am": us_am, "us-close": us_close}


def main():
    kind = sys.argv[1] if len(sys.argv) > 1 else "tw-am"
    if kind == "fail":
        url = sys.argv[2] if len(sys.argv) > 2 else ""
        lines = ["⚠️ 預測股票日報今天自動更新失敗", "網頁可能還是舊資料。", url]
    else:
        D = json.loads((ROOT / "web" / "data.json").read_text("utf-8"))
        lines = KINDS[kind](D)
        lines += ["", PAGE, "※ 資訊整理，非投資建議"]
    text = "\n".join(lines).strip()[:4900]
    print(text)
    token, user = os.environ.get("LINE_CHANNEL_TOKEN"), os.environ.get("LINE_USER_ID")
    if not token or not user:
        print("\n（沒有設定 LINE_CHANNEL_TOKEN / LINE_USER_ID，只顯示、不推播）")
        return 0
    req = urllib.request.Request(
        "https://api.line.me/v2/bot/message/push",
        data=json.dumps({"to": user, "messages": [{"type": "text", "text": text}]}).encode(),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        print("LINE 推播：", r.status)
    return 0


if __name__ == "__main__":
    sys.exit(main())
