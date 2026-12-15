# ITER
Every game is an iteration.

Персональные разборы CS2 и Dota 2. Сравни свои последние матчи с предыдущими, выбери одну цель и проверь её через пять игр. В демо можно пройти весь цикл без Steam, ключей и регистрации.

[Главная](docs/view1440.webp) · [Мобильный экран](docs/view390.webp) · [Проверки и ограничения](PROGRESS.md)

![Обзор ITER в учебном режиме](docs/dash1440.webp)

## Запуск одной командой после установки

Нужны Node 24, npm и 64-битный Python 3.12. Выполняй команды из корня проекта. Для локального запуска достаточно SQLite. Без .env используются локальные настройки.

Linux или Codex Cloud

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
npm ci
npm run build
python -m uvicorn backend.serve:app --port 3000 --no-access-log
```

Windows PowerShell

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd ci
npm.cmd run build
.venv\Scripts\python.exe -m uvicorn backend.serve:app --port 3000 --no-access-log
```

Открой http://localhost:3000/ и выбери «Смотреть демо». В разделе «Тренировки» начни программу и добавь пять демо-матчей. Каждое открытие демо с главной создаёт отдельную учебную сессию. Для разработки вместо последней команды запусти API через `python -m uvicorn backend.main:app --port 8100 --reload --no-access-log`, в другом терминале — `npm run dev -- --port 3000`. Для PostgreSQL можно заменить команду API на `docker compose up --build`. Таблицы создаются при запуске. Для обновлений схемы потребуется миграция.

## Импорт

1. Создай аккаунт ITER. Используй отдельный пароль. Первый выбранный ID закрепляется за профилем каждой игры.
2. CS2 → Импорт матчей → перетащи .dem, .dem.gz или .dem.bz2 до 512 МиБ. Дождись разбора и выбери себя. Загружай записи по хронологии. Время матча в ITER для CS2 — время добавления.
3. Для слабого сервера выполни локально `python -m backend.replay match.dem.gz match.iter.json`. Выбери JSON в той же форме. CLI использует тот же код, что и сервер. Оба пути ограничивают распакованный файл 1 ГиБ. CLI запускай только для доверенных файлов.
4. Dota 2 → Импорт матчей → введи публичный Account ID или SteamID64. При повторном запросе обновляется история до 20 последних матчей. В конкретном матче нажми «Загрузить детали». Отсутствие расширенных событий зависит от обработки OpenDota. Кэш основных запросов обновляется на границе двухминутных интервалов.
5. Открой «Карта ошибок» после шести игр или выбери цель раньше в «Тренировках». Для KP% загружай детали каждого матча. Базовые отчёты без командного счёта дают только предварительный вывод о командном вкладе.

## Публикация

- Создай бесплатную PostgreSQL в Neon с TLS. Передай строку подключения DATABASE_URL на Render через секреты. В репозитории есть render.yaml для Python Web Service. FRONTEND_URL должен содержать origin GitHub Pages без пути, например https://m4gnuson.github.io. Включи PRODUCTION=1 и CROSS_SITE=1 для двух разных сайтов. На малом инстансе оставь CLI_ONLY=1. Проверь доступность free-планов и лимиты перед запуском. Сон сервера может замедлить первый запрос.
- В GitHub Settings → Pages выбери GitHub Actions. В Settings → Secrets and variables → Actions → Variables задай VITE_API_URL равным HTTPS-адресу Render без /api и завершающего слеша. После переноса в main workflow проверит приложение и опубликует dist. Vite использует относительный base, навигация кабинета — через hash. Pages обслуживает только клиент. Для демо и реального кабинета нужен API.
- Ключи моделей хранятся только в окружении API. Groq использует GROQ_API_KEY, LLM_BASE_URL=https://api.groq.com/openai/v1 и LLM_MODEL=openai/gpt-oss-20b. Если эта модель недоступна на аккаунте, укажи доступную. Для совместимого API задай LLM_API_KEY и замени URL и модель. Для Ollama задай LLM_PROVIDER=ollama, LLM_BASE_URL=http://localhost:11434/v1 и имя установленной модели. Демо всегда использует правила.
- Для личной ссылки в Cloud включи HTTP Previews на порту 3000 и выбери Apply to this chat. Сервер должен слушать 0.0.0.0. Если прокси меняет Host, укажи FRONTEND_URL равным origin превью и перезапусти приложение.

Подробнее в [архитектуре](ARCHITECTURE.md), [методике](ANALYTICS.md), [модели угроз](SECURITY.md) и [инструкции тестирования](CONTRIBUTING.md).
