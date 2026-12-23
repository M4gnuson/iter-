# Источники

- Для Obsidian в OpenAI ImageGen созданы оригинальные изображения star, sight и mouse в public и эскизы docs/obsidian/concepts. Действуют условия OpenAI для сгенерированного контента. Галерея docs/obsidian содержит снимки локальной сборки. Старый player.webp удалён из поставки. В архивных снимках предыдущих релизов сохранилась прежняя графика.

- Изображение key.webp и эскиз docs/concept.webp созданы для ITER с помощью OpenAI ImageGen. Условия использования OpenAI для сгенерированного контента. Логотип, стрелки знака, график и отпечаток разработаны в проекте. docs/view* и docs/dash* — снимки работающего приложения.
- [Manrope](https://github.com/googlefonts/manrope) и [Golos Text](https://github.com/googlefonts/golos-text) поставляются через Fontsource. SIL OFL 1.1. Копии лицензий находятся в public.
- [Lucide](https://lucide.dev/) — ISC и MIT для производных Feather. См. public/Lucide-LICENSE.txt.
- [demoparser](https://github.com/LaihoE/demoparser) — MIT. Тестовая запись src/parser/test_demo.dem загружается отдельно из репозитория автора, не распространяется в ITER. Проверена версия Python demoparser2 0.42.2.
- [OpenDota](https://api.opendota.com/api) — внешний API по условиям сервиса. Публичные ответы и реальные реплеи не входят в репозиторий. Имена игр и товарные знаки принадлежат правообладателям. Проект не аффилирован с Valve.
- [Frontend App Builder](https://github.com/openai/plugins/tree/main/plugins/build-web-apps/skills/frontend-app-builder) сохранён как инструкция для разработки интерфейса. Условия исходного репозитория OpenAI. Скриншоты Rocketbank использованы как визуальный ориентир и не распространяются.

Для второй итерации главной страницы OpenAI ImageGen создал оригинальный курсор public/pointer.webp и три графические концепции в docs. Снимки страниц и карточка игрока в docs получены из браузера с учебными данными.

## Итерация 2

- public/links.webp, docs/connections-concept.webp и docs/login-concept.webp — оригинальные изображения для проекта, созданы с OpenAI ImageGen. Экранные снимки docs/hub*, docs/login1440.webp и docs/login390.webp получены в Chromium. Клавиша и логотип сохранены из первой версии.
- Steam и названия игр принадлежат правообладателям. Используются для обозначения совместимости. Аватар загружается по URL Steam Web API при наличии, в репозиторий не включён. Ресурсы карт и модели игр не распространяются.
- Технические источники — [Steamworks](https://partner.steamgames.com/doc/features/auth), [справка Steam](https://help.steampowered.com/en/wizard/HelpWithGameIssue/?appid=730&issueid=128), [OpenID 2.0](https://openid.net/specs/openid-authentication-2_0.html), [node-globaloffensive](https://github.com/DoctorMcKay/node-globaloffensive), [OpenDota](https://github.com/odota/core). Сторонний код Game Coordinator не включён.

## Core Experience

- [steam-user](https://github.com/DoctorMcKay/node-steam-user), [globaloffensive](https://github.com/DoctorMcKay/node-globaloffensive) и [csgo-sharecode](https://github.com/akiver/csgo-sharecode) — MIT. Версии и зависимости зафиксированы в gc/package-lock.json.
- Изучены [cs2-demo-fetcher](https://github.com/aznan-triks/cs2-demo-fetcher) (Unlicense), [cs2-gc](https://github.com/yugosativa/cs2-gc) (MIT/Apache-2.0) и [CS-Demo-Manager](https://github.com/akiver/CS-Demo-Manager) (MIT). Исходники этих проектов в приложение не включены.
- [awpy-fixtures](https://github.com/pnxenopoulos/awpy-fixtures) — тестовые DEM и открытый манифест контрольных результатов, без перераспространения записей. Имена участников не публикуются. Скриншоты сделаны локально на проверяемых данных. Эскиз docs/core-concept.webp создан с ImageGen, интерфейс реализован на React и CSS.
- [Groq API](https://console.groq.com/docs/structured-outputs) и [лимиты](https://console.groq.com/docs/rate-limits). Подбор упражнений — авторские эвристики ITER. Ответы стороннего сервиса подчиняются его условиям.

## Браузерный импорт
- public/parser/demoparser.js и demoparser_bg.wasm из [@counterstrat/demoparser 0.2.0](https://www.npmjs.com/package/@counterstrat/demoparser/v/0.2.0), форк LaihoE. MIT, текст в public/parser/LICENSE.
- public/parser/bzip.js адаптирован из [seek-bzip 2.0.0](https://github.com/cscott/seek-bzip), MIT. Сохранены уведомления в исходнике. Адаптация для ES modules, Uint8Array и ограничения выхода.

## ITER 1.1

- OpenAI ImageGen создал эскизы в docs/design/concepts и изображения public/plates.webp, symbol.webp, mirageArt.webp, dotaArt.webp, trainingArt.webp. Условия OpenAI для сгенерированного контента. Архитектурная иллюстрация и клинок служат оформлением, не воспроизводят тактическую карту или модель из игры.
- Графика слоёв, компоновка и графики реализованы в ITER. docs/design/light и dark — собственные снимки приложения из Chromium. Для преобразования снимков в WebP использован ImageMagick.
- react-markdown и remark-gfm, проект unified, лицензия MIT. Версии зафиксированы в package-lock.json.

## Final Release

Уроборос, цепь и регулятор созданы для проекта через OpenAI ImageGen. [Концепции](docs/release/concepts.webp) и WebP-версии используются на условиях OpenAI для сгенерированного контента. Предыдущая спираль удалена из поставки. Новая цепь заменяет исходный рендер 660 × 352, её разрешение 1672 × 941. В [галерее](docs/release/README.md) представлены снимки локальной версии на синтетических данных.

Иконки [Counter-Strike 2](https://cdn.cloudflare.steamstatic.com/steamcommunity/public/images/apps/730/324b323045b09bace182f928f4104dfcd93cb7f3.ico) и [Dota 2](https://shared.fastly.steamstatic.com/community_assets/images/apps/570/27062de94099414e44f149f1f9dc8e8bed905341.ico) — Valve Corporation. В «Подключениях» используются оригинальные PNG 256 × 256 из значков клиента Steam для обозначения соответствующих игр. Права на изображения и товарные знаки принадлежат Valve. ITER не аффилирован с Valve.
