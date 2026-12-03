#!/bin/bash
# Doctrine: обновить курсы из Google Таблицы одной командой.
# Скачивает свежий CSV, пересобирает JSON + HTML, валидирует, коммитит и пушит
# (workflow deploy.yml автоматически выгружает docs/ на Hoster.kz / doctrine.kz).
# Использование: bash tools/update.sh
set -euo pipefail
cd "$(dirname "$0")/.."

NEW_SCHED_CSV="https://docs.google.com/spreadsheets/d/1OSTcmJxk-X7Spxsn5z1B5dSvM0XSEfWewP9UzP_4_V8/export?format=csv"
NEW_SCHED_XLSX="https://docs.google.com/spreadsheets/d/1OSTcmJxk-X7Spxsn5z1B5dSvM0XSEfWewP9UzP_4_V8/export?format=xlsx"

echo "== синхронизирую локальный main =="
git pull --ff-only origin main || true

echo "== скачиваю актуальное расписание из Google Таблицы (CSV + XLSX) =="
curl -sSL "$NEW_SCHED_CSV" -o _original/schedule_new.csv
curl -sSL "$NEW_SCHED_XLSX" -o _original/schedule_new.xlsx

echo "== пересобираю данные и страницы =="
python3 tools/make_data.py
python3 tools/build.py

echo "== валидация данных =="
python3 tools/validate.py

echo "== коммит и пуш =="
git add _original/schedule_new.csv _original/schedule_new.xlsx docs/
git commit -m "data: обновление курсов из Google Таблицы" || { echo "нечего коммитить"; exit 0; }
git push origin main
echo "Готово. Workflow deploy.yml автоматически выгрузит изменения на doctrine.kz за ~1 минуту."
