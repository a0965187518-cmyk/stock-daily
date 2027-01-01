"""開啟預測股票日報：python start.py（網頁要透過本機伺服器才讀得到 data.json）"""
import functools, http.server, json, pathlib, socket, urllib.request, webbrowser
PORT = 3200
URL = f"http://127.0.0.1:{PORT}/"
web = pathlib.Path(__file__).resolve().parent / "web"


def ours():
    """這個埠上跑的是不是日報本身。"""
    try:
        with urllib.request.urlopen(URL + "data.json", timeout=3) as r:
            return "ledger" in json.load(r)
    except Exception:
        return False


with socket.socket() as s:
    in_use = s.connect_ex(("127.0.0.1", PORT)) == 0
if in_use:
    if ours():
        print(f"日報已經在執行中，直接開啟 {URL}")
        webbrowser.open(URL)
    else:
        print(f"[錯誤] {PORT} 埠被其他程式占用，請修改 start.py 的 PORT 後再試")
    raise SystemExit

handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(web))
with http.server.ThreadingHTTPServer(("127.0.0.1", PORT), handler) as server:
    print(f"已啟動 {URL} ，按 Ctrl+C 或關閉視窗結束")
    webbrowser.open(URL)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("已結束")
