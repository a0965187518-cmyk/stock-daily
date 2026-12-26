# 股市新聞影響日報

每個台股交易日開盤前讀新聞、預測收盤，收盤後對答案，並記錄自己的持股和配息。

網頁版（GitHub 自動更新）：https://a0965187518-cmyk.github.io/stock-daily/
Claude 線上版：https://claude.ai/artifact/ABrsWqNK9w1h7x4dP8Bm25

## 開始使用

需要 Python 3.9 以上。

| 檔案 | 用途 |
|---|---|
| `1-start.bat` | 點兩下開啟日報：先從 GitHub 下載最新資料，再打開 http://127.0.0.1:3200 。使用期間不要關閉視窗 |
| `2-schedule.bat` | 請雲端現在更新一次、查看雲端執行紀錄、打開網頁版 |
| `3-publish.bat` | AI 整理完新聞後，把 `web\data.json` 上傳到 GitHub |

也可以用指令：`python start.py`。日報已經開著時再執行，只會再開一次瀏覽器。

直接點兩下 `index.html` 會讀不到資料，請用上面的方式開啟。

Windows 若要更新股價，請先安裝時區資料：

```
pip install tzdata
```

## 雲端自動更新（電腦不用開）

由 GitHub Actions 執行，設定在 `.github/workflows/update.yml`：

- 每天四則 LINE：台股 08:30 預測、13:35 對答案；美股開盤前 30 分預測、收盤後 5 分對答案。由 `line.yml` 準點發送，做法見 `docs/雲端排程.md`。
- GitHub 自己的排程常晚好幾個小時，只當備援。
- 更新後自動存回 repo，並發布到 GitHub Pages。失敗時 GitHub 會寄信通知。
- 手動執行：`2-schedule.bat` 選 1，或到 GitHub 的 Actions → 每日更新 → Run workflow。
- 新聞更新流程：`1-start.bat`（先同步）→ 照 `docs/每日更新流程.md` 請 AI 改 `web\data.json` → `3-publish.bat`。
- 持股存在各自瀏覽器的 localStorage，不會上傳。網頁版和本機版的持股不互通，要用後台的備份／還原搬。

## 本機排程（不建議和雲端同時使用）

雲端已經自動更新，本機排程會讓兩邊資料衝突，目前已移除。只有不用 GitHub 時才需要：

```
powershell -ExecutionPolicy Bypass -File tools\install_schedule.ps1
```

- 週一到週五 08:00 跑 `auto.py am`、14:40 跑 `auto.py pm`。電腦當時關機或睡眠，開機後補跑。
- 以下雲端和本機都一樣：台股休市自動跳過；美股休市那天下午自動改成只對答案。
- 股價還沒出來時每 10 分鐘重試，最多 6 次。
- 每次更新前備份到 `backups/`（保留 30 份），失敗就自動還原。
- 執行紀錄在 `logs/auto-年-月.log`，休市日表快用完、新聞太舊、新聞 id 對不上時會寫提醒。
- 檢查目前狀態：`python tools/auto.py check`；只看會做什麼：加 `--dry-run`。
- 移除排程：`powershell -ExecutionPolicy Bypass -File tools\install_schedule.ps1 -Remove`

新聞、影響分析和行事曆仍要照 `docs/每日更新流程.md` 請 AI 整理。

## 手動更新資料

| 指令 | 什麼時候用 |
|---|---|
| `python tools/update.py am` | 開盤前：核對昨晚美股，預測今天台股 |
| `python tools/update.py pm` | 台股收盤後：核對台股，預測今晚美股 |
| `python tools/update.py settle` | 只對答案，不做新預測。美股休市那天下午用這個 |
| `python tools/backtest.py` | 看預測方法過去準不準 |

台股休市那天不用執行。

這些指令只更新**股價、預測和對帳**。新聞、影響分析和行事曆要靠 AI 整理，步驟在 `docs/每日更新流程.md`。

## 檔案說明

```
stock-daily/
├─ 1-start.bat / 2-schedule.bat / 3-publish.bat   開啟、雲端控制、上傳新聞
├─ .github/workflows/update.yml                  雲端自動更新與網頁發布
├─ start.py                  開啟網頁
├─ web/
│  ├─ index.html             整個網頁（畫面與程式）
│  ├─ data.json              新聞、預測、對帳、行事曆、配息
│  ├─ intraday.json          今日盤中走勢，圖表用
│  └─ model.json             近 90 天收盤價，網頁畫圖用
├─ data/history.json         約 3 年收盤價與台指期夜盤，預測用（不發布）
├─ tools/
│  ├─ auto.py                全自動更新（排程呼叫）
│  ├─ install_schedule.ps1   建立／移除 Windows 排程
│  ├─ update.py              一次完成抓股價和預測
│  ├─ fetch_prices.py        抓收盤價
│  ├─ forecast.py            預測與對帳
│  ├─ cause.py               補錯誤原因（只寫猜錯的股票）
│  └─ backtest.py            回測
├─ logs/                     自動更新紀錄（執行後產生）
├─ backups/                  更新前的資料備份（執行後產生）
└─ docs/
   ├─ 系統說明.md
   ├─ 資料格式.md
   └─ 每日更新流程.md
```

## 和線上版的差別

- 線上版由 Claude 的排程自動更新；這份專案要自己執行指令，**兩邊不會同步**。
- 在自己電腦上開啟時，「選擇截圖」不能用，請改用「貼上文字」匯入持股。
- 持股紀錄存在瀏覽器裡。要搬過來，請在線上版右上角的後台產生備份，再到這裡還原。

## 注意

- 股價來自 Yahoo Finance 的非官方介面，格式可能改變或失效。
- 預測只能參考：回測約 35 到 38 個交易日，台股方向對 59%，美股 65%，樣本很少。
- 本專案是資訊整理，不是投資建議。
