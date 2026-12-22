# Разработка

Создай ветку от актуальной версии, опиши пользовательский сценарий и добавь регрессионный тест. Изменения формул сопровождай новой версией движка и обновлением ANALYTICS.md.

```bash
npm ci
npm run build
python -m pip install -r requirements.txt playwright
python -m playwright install chromium
python -m unittest discover -s tests -v
python -m alembic upgrade head
python -m uvicorn backend.serve:app --port 3000 --no-access-log
```

В другом терминале того же окружения запусти `python tests/browser.py`. Отдельный профиль браузера создаётся автоматически. Можно указать CHROMIUM путём к системному исполняемому файлу. Не запускай тесты на базе продакшена. Браузер создаёт учебные профили, а LIVE=1 также создаёт тестовую учётную запись в текущем API.

Расширенная проверка Linux из корня проекта с запущенным API

```bash
curl -fL https://raw.githubusercontent.com/LaihoE/demoparser/main/src/parser/test_demo.dem -o /tmp/test.dem
echo '84a1a4191302bdd2a3bbb5a727842093744b1fb1a228aeec630369e44b622cb2  /tmp/test.dem' | sha256sum -c -
export DEMO_FILE=/tmp/test.dem
python -m unittest discover -s tests -v
LIVE=1 python tests/browser.py
```

Тест с реплеем требует именно указанный SHA-256. При изменении upstream проверь исходный файл и ожидания отдельно. Внешняя проверка зависит от OpenDota и доступности профиля. Без переменных CI использует локальные фикстуры. Проверка зависимостей — npm audit и pip-audit -r requirements.txt. До релиза проверить транзитивные пакеты и образы контейнеров.

## Приёмка релиза

Браузерные проверки используют локальный адрес http://localhost:3000 и отдельную базу. Для проверки интерфейса запускаются tests/browser.py, tests/picking.py, tests/conversation.py и tests/refinement.py. Переменная SHOTS задаёт каталог вне рабочей копии. ALL_SHOTS=1 сохраняет все размеры. Для публичной галереи допустимы только синтетические данные.

Проверки OpenID и провайдера в unittest используют контролируемые ответы. Для подтверждения интеграции требуется отдельный разрешённый сценарий с настоящим провайдером. Результат с меткой «По правилам» учитывается только как проверка резервного режима.
