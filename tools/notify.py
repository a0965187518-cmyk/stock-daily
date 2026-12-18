"""把日報重點推播到 LINE：python tools/notify.py am|pm|fail [網址]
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


def am(D):
    v, F = D["verdict"], D["forecast"]["tw"]
    lines = [f"📈 {v['target']} 台股預測：{v['title']}（信心{v['confidence']}）", v["text"], ""]
    for code in ("TWII", "2330"):
        r = row(F, code, D)
        if r:
            lines.append(f"{r['name']} 預測 {num(r['pred'])}（{pct(r['last'], r['pred'])}），範圍 {num(r['lo'])}–{num(r['hi'])}")
    ids = {n["id"]: n for n in D.get("news", [])}
    top = [ids[i] for i in v.get("basis", []) if i in ids][:3]
    if top:
        lines += ["", "重點新聞："] + [f"・{n['direction']} {(n['company'] + '：') if n.get('company') else ''}{n['title']}" for n in top]
    if v.get("last"):
        lines += ["", "上次：" + v["last"]]
    return lines


def pm(D):
    v, T, U = D["verdict"], D["forecast"]["tw"], D["forecast"]["us"]
    lines = [f"🔔 {T.get('target', '').replace('收盤預測', '')} 收盤結果", v.get("last", ""), ""]
    for code in ("TWII", "2330"):
        r = row(T, code, D)
        if r and r.get("close") is not None:
            ok = "✅" if (r["pred"] >= r["last"]) == (r["close"] >= r["last"]) else "❌"
            lines.append(f"{ok} {r['name']} 收 {num(r['close'])}（{pct(r['last'], r['close'])}），預測 {num(r['pred'])}")
    us = [row(U, c, D) for c in ("IXIC", "NVDA", "TSM")]
    if any(us):
        lines += ["", f"今晚美股（{U.get('target', '')}）："]
        lines += [f"・{r['name']} {pct(r['last'], r['pred'])}" for r in us if r]
    return lines


def main():
    kind = sys.argv[1] if len(sys.argv) > 1 else "am"
    if kind == "fail":
        url = sys.argv[2] if len(sys.argv) > 2 else ""
        lines = ["⚠️ 股市日報今天自動更新失敗", "網頁可能還是舊資料。", url]
    else:
        D = json.loads((ROOT / "web" / "data.json").read_text("utf-8"))
        lines = am(D) if kind == "am" else pm(D)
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
