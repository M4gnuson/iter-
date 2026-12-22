# Эксплуатация ITER

[Первичная настройка](DEPLOYMENT.md) · [Модель угроз](../SECURITY.md)

<a id="upgrade"></a>
## Обновление установленного ITER с 1.2 до 1.3

Дождись принятия PR в **main** и успешных проверок. Переустанавливать Docker, менять Funnel, выполнять setup или создавать новый каталог не нужно. Сохрани защищённую внешнюю копию .env.home и .iter-private, включая секреты и резервные копии. Закрой другие процессы обновления. Оставь Docker Desktop и Tailscale запущенными. Не обновляйся во время обработки реплея. Понадобится место под ещё один образ и копию БД.

Для установленной 1.2 используй обычный PowerShell в существующей папке с чистой веткой main или work. Проверь, что origin указывает на M4gnuson/iter-. После принятия релиза в main выполни

```powershell
# Выполняется в корне существующего репозитория ITER
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\update.ps1
```

Дождись завершения. Открой http://localhost:8100/ready и http://localhost:8100/api/version. Ожидаются ready и 1.3.0. Проверь свой HTTPS-адрес, историю, программу и переписку. Шаг для 1.0 ниже пропусти. База остаётся на ревизии 003. Повторный запуск setup, замена API-ключей и настройка Steam не требуются. Копии БД не содержат файлов серверных ключей.

### Только для оставшихся на 1.0

**Разовый переход со старого update.ps1.** В версии 1.0 скрипт получает только текущую ветку. Если это work, старый скрипт не увидит релиз в main. Чтобы сразу применить новые проверки и на work, и на main, открой обычный Windows PowerShell и выполни блок целиком. Временный файл сохраняется внутри .git, рабочая копия скрипта остаётся чистой. Перед запуском сверь origin с репозиторием владельца и полученный SHA с принятым релизом на GitHub.

```powershell
# Выполняется в корне существующего репозитория ITER
git remote get-url origin
git branch --show-current
git status --short
git fetch origin main
if ($LASTEXITCODE -ne 0) { throw 'Fetch failed' }
git log -1 --oneline FETCH_HEAD
```

Если есть локальные изменения, ветка отличается от main или work, SHA не соответствует релизу или origin не указывает на M4gnuson/iter-, остановись и сверь историю. Не делай принудительный сброс. После проверки выполни в той же папке

```powershell
$updater = git show FETCH_HEAD:update.ps1
if ($LASTEXITCODE -ne 0 -or !$updater) { throw 'Cannot read updater' }
$updater | Set-Content -Encoding ASCII .git\upgrade.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\.git\upgrade.ps1
```

**Последующие обновления** из этой же папки выполняются обычной командой

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\update.ps1
```

### Проверки и возврат предыдущей сборки

Новая версия обновляет обе допустимые локальные ветки из origin/main исключительно через fast-forward, не переименовывает локальную ветку и ничего не отправляет в GitHub. При расхождении истории остановится. Не выполняй затем pull из устаревшей origin/work. При желании после успешного перехода с work создай локальную main на уже проверенном коммите командой `git switch -c main --track origin/main`, только если локальной main ещё нет и SHA HEAD совпадает с origin/main.

Скрипт проверит конфигурацию, имена томов, образ PostgreSQL и URL. Затем соберёт новый образ в отдельном worktree. Перед переключением он остановит API, выполнит backup.ps1, запишет исходный SHA, новый SHA и имя копии в .iter-private/updates.log. При старте пройдёт Alembic. Проверяются /health, /ready, /api/version, HTML и сокет парсера. Открой свой обычный HTTPS-адрес, проверь /api/version (1.3.0), профиль, обе игры, чат, заметку и активную программу. Старый лендинг и новая серверная сборка совместимы в обе стороны. Если Pages обновится раньше, на старом сервере выбор темы может отличаться.

**Если произошла ошибка** до переключения кода, проверь HEAD и сообщение. При сбое сборки старый сервер продолжает работать. При сбое резервирования скрипт пытается вернуть API. Если версия не менялась, можно запустить start.ps1. Сохрани журнал ошибки без секретов.

Если код уже обновился, закрывай внешний доступ на время восстановления. Для отката с 1.3 к предыдущей 1.2 со схемой 003 и исправной базой проверь последнюю запись журнала и старый SHA. Выполняй команды только при чистом git status и наличии обоих проверенных образов. На ошибке любой команды остановись.

```powershell
Get-Content .iter-private\updates.log -Tail 1
$previous = ((Get-Content .iter-private\updates.log -Tail 1) -split ' ')[0]
git show -s --oneline $previous
docker image inspect "iter-home-app:previous-$previous" --format '{{.Id}}'
```

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\stop.ps1
if ($LASTEXITCODE -ne 0) { throw 'Stop failed' }
git switch --detach $previous
if ($LASTEXITCODE -ne 0) { throw 'Check checkout' }
docker image tag "iter-home-app:previous-$previous" iter-home-app:local
if ($LASTEXITCODE -ne 0) { throw 'Check image' }
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start.ps1
```

Так новые матчи остаются в БД. В detached HEAD обновление заблокировано. Для возврата к исправленной версии выбери проверенную ветку и убедись, что код и тег образа совпадают, при необходимости запусти start.ps1 -Refresh. Если БД повреждена или новая схема несовместима, не запускай старое приложение поверх неё. Восстанови согласованный дамп в отдельную iter_restore по разделу 6, проверь его и лишь затем переключи базу и совместимый код. Данные, записанные после создания дампа, в копию не входят. Не удаляй исходный том и не запускай docker compose down -v.

## 5. Повседневные команды

Открой PowerShell в папке проекта. В обычный день ничего запускать вручную после входа не нужно.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\backup.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\update.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\stop.ps1
```

Выбирай одну нужную строку. Stop останавливает контейнеры, сохраняет тома. Для снятия автозапуска используй `setup.ps1 -NoAutoStart -PrepareOnly`. Update проверяет чистую рабочую копию и возможность fast-forward из main, собирает образ до остановки API, делает резервную копию, обновляет код и запускает приложение. При ошибке проверь сообщение и копию до продолжения. Не используй принудительный сброс истории.

## 6. Данные и восстановление

База находится в томе Docker iter-home_pgdata. Не выполняй down -v, очистку томов или сброс Docker Desktop. Другие базы, включая Neon, SQLite и старый compose.yaml, остаются отдельно. Установка автоматически не переносит их. Для миграции существующей PostgreSQL сначала сохрани её дамп и исходный ключ шифрования, проверь совместимость на отдельной базе.

В `.iter-private/backups` раз в сутки UTC при работающем ПК создаётся auto-*.dump. Срок хранения автокопий около 14 дней. Ручные manual-*.dump не удаляются автоматически. Копии содержат PostgreSQL, включая личные данные и сессии. В них не входят секреты, незавершённые файлы или веса Ollama. Храни отдельную зашифрованную копию папки `.iter-private` и `.env.home` вне компьютера. Если ключ шифрования утрачен, коды потребуется привязать заново.

Для проверки восстановления задай имя существующего файла без пути. Используй только доверенные копии.

```powershell
Get-ChildItem .\.iter-private\backups
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\restore.ps1 -FileName manual-YYYY-MM-DD-HHMMSS-1.dump
```

Сценарий создаёт отдельную **iter_restore** и выводит версию схемы и число матчей. Существующую базу под этим именем он не перезаписывает. Перед переключением проверь данные, код и ключ шифрования. На новом ПК сначала восстанови папку секретов и настройки из защищённой копии на NTFS, выполни `setup.ps1 -PrepareOnly` для настройки прав, подними БД через restore.ps1. Не создавай новые пароли поверх старого тома.

Если нужно заменить рабочую базу проверенной копией, сначала закрой Funnel, останови запись и сделай свежий backup.ps1. Далее выполняй команды по одной. При любой ошибке остановись. Предыдущая БД сохраняется как iter_old. Если такое имя уже есть, сначала выбери другое свободное имя.

```powershell
docker compose --env-file .env.home -f compose.home.yaml stop api backups
docker compose --env-file .env.home -f compose.home.yaml exec -T db psql -U postgres -d postgres -c "ALTER DATABASE iter RENAME TO iter_old"
docker compose --env-file .env.home -f compose.home.yaml exec -T db psql -U postgres -d postgres -c "ALTER DATABASE iter_restore RENAME TO iter"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start.ps1 -Refresh
```

При неудаче второго переименования верни iter_old имя iter перед запуском. Восстановление возвращает старые сессии и подключения. До публикации проверь их и при необходимости отзови. После восстановления используй совместимую версию приложения. Alembic применяет обновления при старте.

## 7. Если что-то пошло не так

- В папке проекта выполни `docker compose --env-file .env.home -f compose.home.yaml ps -a`. Для диагностики используй ту же команду с `logs --tail 60 api parser backups` вместо `ps -a`. Проверь наличие свободного места. Не публикуй логи и конфигурацию целиком.
- Если Linux-движку доступны два CPU, выполни `setup.ps1 -PrepareOnly`, измени PARSER_CPUS на 2 в .env.home и запусти start.ps1 с -Refresh. Для возврата к четырём поменяй значение обратно.
- Интервал опроса задаёт SYNC_INTERVAL_SECONDS в .env.home. По умолчанию 900 секунд, минимум для периодического опроса 120. Ноль оставляет проверку при открытии и вручную. После изменений запусти start.ps1 с -Refresh.
- Сбой Ollama не требует удаления данных. Переключись на Groq или режим правил. При потере Tailscale проверь `tailscale status`, повтори вход и запуск. При смене адреса используй -Funnel заново.
