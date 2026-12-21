#!/usr/bin/env bash
# 給 GitHub Actions 用：把資料推回 main，網頁資料有變動就重新發布
set -e
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add web/data.json web/model.json web/intraday.json data/history.json
[ -f clock/sent.json ] && git add clock/sent.json
if git diff --cached --quiet; then echo "沒有變動"; exit 0; fi
web=$(git diff --cached --name-only -- web)
git commit -m "自動更新 $(TZ=Asia/Taipei date '+%Y-%m-%d %H:%M')"
for i in 1 2 3; do
  git pull --rebase origin main && git push origin HEAD:main && break
  [ "$i" = 3 ] && exit 1
  sleep 3
done
if [ -n "$web" ]; then gh workflow run update.yml -f mode=publish; fi
