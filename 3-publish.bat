@echo off
chcp 65001 >nul
cd /d "%~dp0"
title 股市新聞影響日報 - 發布新聞
echo 把 AI 整理好的 web\data.json 上傳到 GitHub，網頁版約 1 分鐘後更新。
python -c "import json; json.load(open('web/data.json', encoding='utf-8'))" || (echo [錯誤] data.json 格式不正確，沒有上傳 & pause & exit /b 1)
git add web\data.json
git diff --cached --quiet && (echo data.json 沒有變動，不用上傳 & pause & exit /b 0)
git commit -q -m "更新新聞"
git pull --rebase --quiet || (echo [錯誤] 和雲端資料衝突，請把畫面截圖給 AI 協助處理 & pause & exit /b 1)
git push --quiet && echo 已上傳。
pause
