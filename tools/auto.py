"""全自動每日更新：由 Windows 工作排程器呼叫，也可以手動執行。

    python tools/auto.py am        開盤前（建議 08:00）：預測今天台股
    python tools/auto.py pm        收盤後（建議 14:40）：對答案，預測今晚美股；美股休市自動改用 settle
    python tools/auto.py us        美股收盤後：對美股的答案
    python tools/auto.py now       依現在時間自動選 am 或 pm
    python tools/auto.py check     只檢查資料狀態，不更新
    加上 --dry-run 只顯示會做什麼；--date YYYY-MM-DD 指定台北日期（測試用）

會自動：跳過台股休市日、股價還沒出來時每 10 分鐘重試（最多 6 次）、
更新前備份 data.json 與 model.json、更新失敗就還原、把結果寫進 logs/。
新聞、影響分析、行事曆仍需 AI 整理，見 docs/每日更新流程.md。"""
import argparse, datetime as dt, json, pathlib, shutil, subprocess, sys, time

ROOT = pathlib.Path(__file__).resolve().parents[1]
WEB, LOGS, BACKUP = ROOT / "web", ROOT / "logs", ROOT / "backups"
FILES = ("data.json", "model.json")
RETRIES, WAIT_MIN, KEEP_BACKUPS = 6, 10, 30

try:
    from zoneinfo import ZoneInfo
    TPE = ZoneInfo("Asia/Taipei")
except Exception:
    sys.exit("缺少時區資料，請先執行：pip install tzdata")


def log(msg):
    LOGS.mkdir(exist_ok=True)
    line = f"{dt.datetime.now(TPE):%Y-%m-%d %H:%M:%S} {msg}"
    print(line, flush=True)
    with open(LOGS / f"auto-{dt.datetime.now(TPE):%Y-%m}.log", "a", encoding="utf-8") as f:
        f.write(line + "\n")


def load(name):
    return json.loads((WEB / name).read_text("utf-8"))


def is_trading(day, closed):
    return day.weekday() < 5 and day.isoformat() not in closed


def plan(mode, day, data):
    """回傳 (要執行的 update.py 模式, 原因)；None 代表今天不用跑。"""
    hol = data["holidays"]
    if mode == "us":
        return "us", "美股收盤後對答案"
    if not is_trading(day, set(hol["tw"])):
        return None, f"{day} 台股休市，不執行"
    if mode == "am":
        if data["forecast"]["tw"].get("date") == day.isoformat():
            return None, f"{day} 台股已經預測過"
        return "am", "開盤前預測台股"
    # 台北下午時，美國還是同一個日期；今晚美股休市就只對答案
    if not is_trading(day, set(hol["us"])):
        return "settle", f"{day} 美股休市，只對答案"
    if data["forecast"]["us"].get("date") == day.isoformat():
        return "settle", f"{day} 美股已經預測過，只對答案"
    return "pm", "收盤後對答案並預測美股"


def health(day, data, model):
    """回傳警告清單。"""
    warn = []
    for key, who in (("tw", "台股"), ("us", "美股")):
        last = max(data["holidays"].get(key) or ["（無）"])
        if last < (day + dt.timedelta(days=30)).isoformat():
            warn.append(f"{who}休市日只列到 {last}，請依交易所公告更新 data.json 的 holidays.{key}")
    ids = {n["id"] for n in data.get("news", [])}
    miss = [i for i in data.get("verdict", {}).get("basis", []) if i not in ids]
    miss += [i for m in data.get("impact", []) for i in m.get("news", []) if i not in ids]
    if miss:
        warn.append(f"verdict/impact 引用了不存在的新聞 id：{sorted(set(miss))}")
    names = data.get("names", {})
    unknown = sorted({c for c in model if c not in names and c not in ("SOX",)})
    if unknown:
        warn.append(f"names 缺少代號：{unknown}")
    try:
        news_day = dt.date.fromisoformat(data["updated"][:10])
        if (day - news_day).days > 3:
            warn.append(f"新聞最後整理於 {news_day}，已超過 3 天，請照 docs/每日更新流程.md 請 AI 更新")
    except (KeyError, ValueError):
        warn.append("data.json 的 updated 欄位格式不正確")
    for code, hist in model.items():
        if len(hist) < 40:
            warn.append(f"{code} 只有 {len(hist)} 筆收盤價，至少需要 40 筆")
    return warn


def backup():
    stamp = dt.datetime.now(TPE).strftime("%Y%m%d-%H%M%S")
    dest = BACKUP / stamp
    dest.mkdir(parents=True, exist_ok=True)
    for f in FILES:
        shutil.copy2(WEB / f, dest / f)
    for old in sorted(p for p in BACKUP.iterdir() if p.is_dir())[:-KEEP_BACKUPS]:
        shutil.rmtree(old, ignore_errors=True)
    return dest


def restore(src):
    for f in FILES:
        shutil.copy2(src / f, WEB / f)


def valid():
    try:
        load("model.json")
        d = load("data.json")
        return all(k in d for k in ("ledger", "forecast", "markets", "holidays"))
    except Exception:
        return False


def run_update(mode, day):
    r = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "tools" / "update.py"), mode, day.isoformat()],
                       cwd=ROOT / "tools", capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = (r.stdout + r.stderr).strip()
    return r.returncode, out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=("am", "pm", "us", "now", "check"))
    ap.add_argument("--date", help="台北日期 YYYY-MM-DD，預設今天")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-retry", action="store_true")
    a = ap.parse_args()
    day = dt.date.fromisoformat(a.date) if a.date else dt.datetime.now(TPE).date()
    data, model = load("data.json"), load("model.json")
    if a.mode == "now":                       # 台股收盤 13:30，資料約 13:45 後才齊
        a.mode = "pm" if dt.datetime.now(TPE).time() >= dt.time(13, 45) else "am"

    for w in health(day, data, model):
        log(f"[提醒] {w}")
    if a.mode == "check":
        log(f"[檢查] 最新收盤：" + "、".join(f"{k} {max(v)}" for k, v in sorted(model.items())))
        return 0

    mode, why = plan(a.mode, day, data)
    if mode is None:
        log(f"[{a.mode}] {why}")
        return 0
    log(f"[{a.mode}] {day} → update.py {mode}（{why}）")
    if a.dry_run:
        return 0

    tries = 1 if a.no_retry else RETRIES
    for i in range(1, tries + 1):
        saved = backup()
        code, out = run_update(mode, day)
        if code == 0 and valid():
            log(f"[{a.mode}] 完成\n{out}")
            return 0
        restore(saved)
        if "already closed" in out:          # 這一天已經預測/收盤過，不用再試
            log(f"[{a.mode}] 略過：{out.splitlines()[-1]}")
            return 0
        log(f"[{a.mode}] 第 {i}/{tries} 次未完成，已還原資料：{out.splitlines()[-1] if out else code}")
        if i < tries:
            time.sleep(WAIT_MIN * 60)
    log(f"[{a.mode}] 放棄，請稍後手動執行 python tools/auto.py {a.mode}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
