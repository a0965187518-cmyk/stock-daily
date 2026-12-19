"""更新股價、預測與對帳：python tools/update.py am|pm|settle|us [YYYY-MM-DD]
am 開盤前預測台股；pm 台股收盤後對答案並預測美股；settle 只對答案；us 美股收盤後對答案。新聞不會更新。"""
import datetime as dt, json, pathlib, subprocess, sys
from zoneinfo import ZoneInfo
import fetch_prices
root = pathlib.Path(__file__).resolve().parents[1]
if len(sys.argv) < 2 or sys.argv[1] not in ("am", "pm", "settle", "us"):
    sys.exit(__doc__)
day = sys.argv[2] if len(sys.argv) > 2 else dt.datetime.now(ZoneInfo("Asia/Taipei")).date().isoformat()
fetch_prices.main()
# 缺少最新收盤就停止，避免用舊資料做出「不漲不跌」的假預測
model = json.loads(fetch_prices.PATH.read_text("utf-8"))
if sys.argv[1] == "am":
    closed = set(json.loads((root / "web" / "data.json").read_text("utf-8"))["holidays"]["us"])
    need = dt.date.fromisoformat(day) - dt.timedelta(days=1)
    while need.weekday() > 4 or need.isoformat() in closed:
        need -= dt.timedelta(days=1)
    if need.isoformat() not in model["SOX"]:
        sys.exit(f"還沒有費半 {need} 的收盤價，沒有做預測。請等美股收盤後再執行。")
elif sys.argv[1] == "us":
    ny = dt.datetime.now(ZoneInfo("America/New_York")).date().isoformat()
    if ny not in model["IXIC"]:
        sys.exit(f"還沒有那斯達克 {ny} 的收盤價，沒有更新。請等美股收盤後再執行。")
elif day not in model["TWII"]:
    sys.exit(f"還沒有加權指數 {day} 的收盤價，沒有更新。請等台股收盤後再執行。")
sys.exit(subprocess.run([sys.executable, "-X", "utf8", str(root / "tools" / "forecast.py"), "settle" if sys.argv[1] == "us" else sys.argv[1], day], cwd=root / "web").returncode)
