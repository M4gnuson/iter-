# ITER на Windows

[Установка, автозапуск, Funnel и ключи](docs/DEPLOYMENT.md) · [Команды, резервные копии, восстановление и откат](docs/OPERATIONS.md)

<a id="upgrade"></a>
## Обновление с 1.2 до 1.3

После принятия релиза в main выполнить в **существующей** чистой рабочей копии main или work с запущенным Docker Desktop. Сначала сверить origin, дождаться окончания импорта и сохранить внешнюю защищённую копию .env.home и .iter-private. При публичном доступе сохранить работающий Tailscale.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\update.ps1
```

[Проверки, остановка при ошибке и возврат предыдущего образа](docs/OPERATIONS.md#upgrade). Версия API должна стать 1.3.0. Схема остаётся 003. Повторный запуск setup и смена ключей не требуются.
