"""準時發送四則 LINE：由 .github/workflows/line.yml 依序呼叫。
    python tools/line_job.py prepare <種類>   更新資料；今天不用發就輸出 skip=true
    python tools/line_job.py wait <種類>      等到發送時間
    python tools/line_job.py mark <種類>      記錄已發送，避免重複
    python tools/line_job.py test all         只檢查連線並印出四則訊息
種類與發送時間（美股用紐約時間，夏令、冬令自動換算）：
    tw-am    台股預測  台北 08:30（開盤前 30 分）
    tw-close 台股結果  台北 13:35（收盤後 5 分）
    us-am    美股預測  紐約 09:00（開盤前 30 分）＝台北 冬令 22:00、夏令 21:00
    us-close 美股結果  紐約 16:05（收盤後 5 分）＝台北 冬令 05:05、夏令 04:05"""
import datetime as dt, json, os, pathlib, subprocess, sys, time
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parents[1]
SENT = ROOT / "clock" / "sent.json"
TW, US = ZoneInfo("Asia/Taipei"), ZoneInfo("America/New_York")
T = dt.time
# 種類: (市場, 時區, 發送時間, 最晚還值得發的時間, 最早能抓到收盤價的時間, update 模式)
JOBS = {
    "tw-am":    ("tw", TW, T(8, 30),  T(9, 0),   None,         "am"),
    "tw-close": ("tw", TW, T(13, 35), T(20, 0),  T(13, 33, 10), "pm"),
    "us-am":    ("us", US, T(9, 0),   T(9, 30),  None,         None),
    "us-close": ("us", US, T(16, 5),  T(22, 0),  T(16, 3),     "us"),
}


def data():
    return json.loads((ROOT / "web" / "data.json").read_text("utf-8"))


def sent():
    return json.loads(SENT.read_text("utf-8")) if SENT.exists() else {}


def sleep_until(now, at):
    """等到當地時間 at；已過就不等。"""
    secs = (dt.datetime.combine(now.date(), at, now.tzinfo) - now).total_seconds()
    if secs > 0:
        print(f"等待 {secs / 60:.1f} 分鐘，到 {at}", flush=True)
        time.sleep(secs)


def skip_reason(kind, now, D, done):
    market, _, at, latest, _, _ = JOBS[kind]
    day = now.date()
    if day.weekday() > 4 or day.isoformat() in D["holidays"][market]:
        return f"{day} 休市"
    if done.get(kind) == day.isoformat():
        return f"{day} 已經發過"
    if now.time() > latest:
        return f"現在 {now:%H:%M}，已超過 {latest:%H:%M}，不補發"
    if now.time() < (dt.datetime.combine(day, at) - dt.timedelta(minutes=80)).time():
        return f"現在 {now:%H:%M}，離 {at:%H:%M} 還太早"
    return None


def ready(kind, day, D, model):
    """要發的資料是不是已經是今天的。"""
    if kind == "tw-am":
        return D["forecast"]["tw"].get("date") == day
    if kind == "us-am":
        return D["forecast"]["us"].get("date") == day
    key = "TWII" if kind == "tw-close" else "IXIC"
    return day in model[key]


def prepare(kind):
    _, zone, at, latest, fetch_at, mode = JOBS[kind]
    now = dt.datetime.now(zone)
    why = skip_reason(kind, now, data(), sent())
    if why:
        print(f"[{kind}] 不發送：{why}")
        return True
    day = now.date().isoformat()
    if fetch_at:
        sleep_until(now, fetch_at)
    # 資料通常第一次就有；晚一點才出來就每 30 秒再試，最多 25 分鐘
    stop = time.monotonic() + 25 * 60
    while mode:
        subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "tools" / "auto.py"), mode, "--no-retry"])
        if ready(kind, day, data(), json.loads((ROOT / "web" / "model.json").read_text("utf-8"))) or time.monotonic() > stop:
            break
        time.sleep(30)
    if not ready(kind, day, data(), json.loads((ROOT / "web" / "model.json").read_text("utf-8"))):
        if kind == "us-am":                   # 台股休市那天沒有台股收盤可以推算美股
            print(f"[{kind}] 不發送：沒有 {day} 的美股預測")
            return True
        sys.exit(f"[{kind}] 沒有 {day} 的資料")
    return False


def test():
    import fetch_prices, notify
    now, D = dt.datetime.now(TW), data()
    codes = ["TWII", *D["top"]["tw"]]
    for back in range(12):                    # 往回找最近一個交易日
        day = now - dt.timedelta(days=back)
        got = fetch_prices.twse(codes, day.replace(hour=13, minute=34))
        if got:
            print(f"證交所 {day.date()}：{len(got)}/{len(codes)} 檔", got)
            break
    else:
        sys.exit("證交所沒有資料")
    change, q = fetch_prices.night()
    print("台指期夜盤：", f"{q['DispCName']} {q['CLastPrice']}（結算 {q['CRefPrice']}，{change:+.2%}）" if q else "沒有成交資料")
    for kind, make in notify.KINDS.items():
        print(f"\n===== {kind}", "\n".join(make(D)), sep="\n")


def main():
    step, kind = sys.argv[1:3]
    if step == "test":
        return test()
    zone, at = JOBS[kind][1:3]
    if step == "prepare":
        skip = prepare(kind)
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a") as f:
                f.write(f"skip={'true' if skip else 'false'}\n")
    elif step == "wait":
        sleep_until(dt.datetime.now(zone), at)
    elif step == "mark":
        s = sent()
        s[kind] = dt.datetime.now(zone).date().isoformat()
        SENT.parent.mkdir(exist_ok=True)
        SENT.write_text(json.dumps(s, indent=1) + "\n", "utf-8")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
