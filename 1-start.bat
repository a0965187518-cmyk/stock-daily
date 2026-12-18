@echo off
chcp 65001 >nul
cd /d "%~dp0"
title 股市新聞影響日報（使用期間請不要關閉）
where python >nul 2>nul
if errorlevel 1 (
  echo [錯誤] 找不到 Python，請先到 https://www.python.org 安裝 3.9 以上版本
  pause
  exit /b 1
)
python -c "import zoneinfo; zoneinfo.ZoneInfo('Asia/Taipei')" >nul 2>nul
if errorlevel 1 (
  echo 第一次使用，安裝時區資料...
  python -m pip install --user tzdata
)
if exist ".git" (
  echo 從 GitHub 下載最新資料...
  git pull --ff-only --quiet || echo [提醒] 同步失敗，先用電腦裡的資料開啟
)
python tools\auto.py check
python start.py
pause
