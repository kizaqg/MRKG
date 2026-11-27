#!/bin/bash
# MRKG — запуск двойным кликом (macOS). Работает и в Linux: ./MRKG.command
# 1) ставит uv (менеджер Python), если его нет; 2) uv сам скачивает Python и библиотеки;
# 3) накатывает миграции БД и запускает программу; 4) открывает браузер.
cd "$(dirname "$0")" || exit 1
export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
PORT="${MRKG_PORT:-8765}"
URL="http://127.0.0.1:$PORT"

if ! command -v uv >/dev/null 2>&1; then
  echo "Устанавливаю uv (один раз)…"
  curl -LsSf https://astral.sh/uv/install.sh | sh || { echo "Не удалось установить uv. Нужен интернет."; read -r -p "Enter — закрыть"; exit 1; }
  export PATH="$HOME/.local/bin:$PATH"
fi

if [ ! -f frontend/dist/index.html ]; then
  echo "Нет собранного интерфейса (frontend/dist). См. README, раздел «Разработка»."
  read -r -p "Enter — закрыть"; exit 1
fi

if curl -s "$URL/api/health" >/dev/null 2>&1; then
  echo "MRKG уже запущен: $URL"
  open "$URL" 2>/dev/null || xdg-open "$URL" 2>/dev/null
  exit 0
fi

cd backend || exit 1
echo "Готовлю окружение (первый запуск может занять пару минут)…"
uv sync --frozen --no-dev -q || { echo "Ошибка установки зависимостей"; read -r -p "Enter — закрыть"; exit 1; }

# открываем браузер, когда сервер ответит
( for _ in $(seq 1 60); do
    if curl -s "$URL/api/health" >/dev/null 2>&1; then open "$URL" 2>/dev/null || xdg-open "$URL" 2>/dev/null; break; fi
    sleep 1
  done ) &

echo "MRKG работает: $URL"
echo "Чтобы остановить — закройте это окно или нажмите Ctrl+C."
MRKG_PORT="$PORT" uv run --no-dev uvicorn app.main:app --host 127.0.0.1 --port "$PORT"
