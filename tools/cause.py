"""錯誤原因的新聞補充。Claude 雲端排程用它寫入，這樣就不會動到對帳紀錄的其他欄位。
    python tools/cause.py list tw|us              列出最近一個收盤日猜錯的股票
    python tools/cause.py set 日期 原因.json       寫入，檔案內容是 {"2330": "一句原因", ...}
程式分類的原因（miss）由 forecast.py 產生；這裡只寫 cause。猜對的、查無紀錄的一律拒絕。"""
import json, pathlib, sys

PATH = pathlib.Path(__file__).resolve().parents[1] / "web" / "data.json"


def market(code):
    return "tw" if code == "TWII" or code[0].isdigit() else "us"


def main(a):
    D = json.loads(PATH.read_text("utf-8"))
    if len(a) == 2 and a[0] == "list" and a[1] in ("tw", "us"):
        L = [l for l in D["ledger"] if market(l["code"]) == a[1] and l["close"] is not None]
        day = max((l["day"] for l in L), default=None)
        X = [l for l in L if l["day"] == day and l.get("miss")]
        print(f"{day} 猜錯 {len(X)} 檔")
        for l in X:
            print(f"{l['code']} {l['name']}｜{l['miss']}｜{l.get('cause') or '還沒補新聞原因'}")
        return 0
    if len(a) == 3 and a[0] == "set":
        new = json.loads(pathlib.Path(a[2]).read_text("utf-8"))
        rows = {l["code"]: l for l in D["ledger"] if l["day"] == a[1] and l.get("miss")}
        bad = [c for c, t in new.items() if c not in rows or not isinstance(t, str) or not 0 < len(t.strip()) <= 80]
        if bad or not new:
            sys.exit(f"沒有寫入。這些代號當天沒有猜錯，或原因不是 1 到 80 字：{bad}")
        for c, t in new.items():
            rows[c]["cause"] = t.strip()
        PATH.write_text(json.dumps(D, ensure_ascii=False, indent=1), "utf-8")
        print(f"已寫入 {a[1]} 共 {len(new)} 檔")
        return 0
    sys.exit(__doc__)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
