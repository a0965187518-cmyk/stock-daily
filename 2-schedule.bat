@echo off
chcp 65001 >nul
cd /d "%~dp0"
title 股市新聞影響日報 - 雲端自動更新
set "GH=C:\Program Files\GitHub CLI\gh.exe"
echo 每個台股交易日由 GitHub 自動更新（07:30 預測、14:40 對帳），電腦不用開。
echo.
echo 1. 請雲端現在更新一次（依時間自動判斷開盤前或收盤後）
echo 2. 查看雲端最近的執行紀錄
echo 3. 打開網頁版
set /p c=請輸入 1、2 或 3：
if "%c%"=="1" "%GH%" workflow run update.yml -f mode=now && echo 已送出，約 1 到 3 分鐘後完成。
if "%c%"=="2" "%GH%" run list --workflow update.yml --limit 10
if "%c%"=="3" for /f "delims=" %%u in ('"%GH%" api repos/{owner}/{repo}/pages --jq .html_url') do start "" "%%u"
pause
