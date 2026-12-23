import { Metrics } from "./Metrics";
import { Overview, MatchList } from "./Overview";
import { Theme } from "./Theme";
import { measure, labels } from "./Crystal";
import { Header, Prefs, ReviewPanel, Sync } from "./Core";
import { Evolution, Stories } from "./History";
import { Connections } from "./Connections";
import { Passport } from "./Passport";
import { Journal } from "./Journal";
import { useEffect, useState } from "react";
import {
  Activity,
  UserRound,
  Layers,
  Fingerprint,
  ScanLine,
  Dumbbell,
  Sparkles,
  TrendingUp,
  Link2,
  Settings,
  Upload,
  ArrowUpRight,
  ArrowRight,
} from "lucide-react";
import { api, date, type Game, type State, type Match } from "./api";
import { Logo } from "./Hero";
import { Switch } from "./Landing";
import { Chart, DNA } from "./Charts";
import { Import } from "./Tools";
import { lazy, Suspense } from "react";
const Coach = lazy(() => import("./Coach"));
const pages = [
  "overview",
  "profile",
  "matches",
  "dna",
  "errors",
  "training",
  "coach",
  "progress",
  "connections",
  "settings",
  "upload",
  "match",
];
const titles = [
  "Обзор",
  "Профиль",
  "Матчи",
  "Player DNA",
  "Карта ошибок",
  "Тренировки",
  "ИИ-тренер",
  "Прогресс",
  "Подключения",
  "Настройки",
  "Импорт матчей",
  "Анализ матча",
];
const icons = [
  Activity,
  UserRound,
  Layers,
  Fingerprint,
  ScanLine,
  Dumbbell,
  Sparkles,
  TrendingUp,
  Link2,
  Settings,
];
export default function Workspace({
  game,
  page,
  id,
}: {
  game: Game;
  page: string;
  id?: string;
}) {
  const [s, S] = useState<State>(),
    [error, E] = useState(""),
    [busy, B] = useState(false);
  const [filter, F] = useState(""),
    [mode, H] = useState(""),
    [limit, L] = useState(15);
  const [axis, A] = useState(""),
    [choice, C] = useState("");
  const url = "#/app/" + game + "/";
  async function load() {
    const state: State = await api(game + "/state");
    S(state);
    if (!s) {
      const prev = sessionStorage[game + state.name + "filter"];
      if (state.rows.some((r) => r.title === prev)) F(prev);
    }
  }
  async function run(fn: () => Promise<void>) {
    E("");
    B(true);
    try {
      await fn();
    } catch (e) {
      E(String(e));
    } finally {
      B(false);
    }
  }
  async function logout() {
    await api("logout", {});
    sessionStorage.clear();
    location.hash = "#/";
  }
  useEffect(() => {
    run(load);
  }, []);
  useEffect(() => {
    E("");
    L(15);
  }, [page, id]);
  useEffect(() => {
    const link = document.querySelector<HTMLElement>("aside [aria-current]");
    if (
      link &&
      link.parentElement &&
      link.parentElement.scrollWidth > link.parentElement.clientWidth
    )
      link.parentElement.scrollLeft =
        link.offsetLeft -
        (link.parentElement.clientWidth - link.offsetWidth) / 2;
  }, [page, !!s]);
  if (!s)
    return (
      <div className="wrap stack">
        {error ? (
          <>
            <p role="alert">{error}</p>
            <button className="btn black" onClick={() => run(load)}>
              Повторить подключение
            </button>
            <a href="#/login">
              Войти <ArrowUpRight size="1em" />
            </a>
          </>
        ) : (
          <>
            <p role="status">
              Загружаем историю {game === "cs2" ? "CS2" : "Dota 2"}…
            </p>
            <div className="skeleton" />
          </>
        )}
      </div>
    );
  const rows = s.rows,
    overview = page === "overview";
  const filtered = rows.filter(
    (x) => (!filter || x.title === filter) && (!mode || mode === x.mode),
  );
  const show = overview ? rows : filtered;
  const match = (mid: string) => {
    location.hash = url + "match/" + mid;
  };
  const selected = rows.find((x) => x.id === id);
  const current = selected || rows.at(-1);
  const props = { game, s, reload: load };
  const dated = show.filter((r) => r.time);
  const metric = axis || s.dna[0]?.key;
  const plan = s.plans.find((x) => !x.cancelled && x.count < (x.length ?? 5));
  const drills = Object.keys(s.drills).filter((k) =>
    s.dna.some(
      (x) =>
        x.key === k &&
        (x.sign < 0 ? x.now > 0 : !k.includes("%") || x.now < 100),
    ),
  );
  const target =
    (drills.includes(choice) && choice) || s.errors[0]?.key || drills[0];
  const games = [...new Set(rows.map((r) => r.title))];
  const filters = (
    <div className="filters">
      <select
        aria-label="Карта или герой"
        value={filter}
        onChange={(e) => {
          F(e.target.value);
          sessionStorage[game + s.name + "filter"] = e.target.value;
        }}
      >
        <option value="">{game === "cs2" ? "Все карты" : "Все герои"}</option>
        {games.map((x) => (
          <option key={x}>{x}</option>
        ))}
      </select>
      <select
        aria-label="Режим"
        value={mode}
        onChange={(e) => H(e.target.value)}
      >
        <option value="">Все режимы</option>
        {[...new Set(rows.map((r) => r.mode))].map((x) => (
          <option key={x} value={x}>
            {x === "22" ? "All Pick" : x}
          </option>
        ))}
      </select>
    </div>
  );
  const table = (
    <div>
      {!show.length && <p>Нет матчей по фильтру</p>}
      <MatchList
        game={game}
        url={url}
        rows={show
          .slice()
          .reverse()
          .slice(0, overview ? 5 : limit)}
      />
      {!overview && limit < show.length && (
        <button className="btn" onClick={() => L(limit + 15)}>
          Ещё матчи
        </button>
      )}
    </div>
  );
  const trends = (
    <>
      <div className="stats">
        {s.dna.slice(0, overview ? 4 : undefined).map((x) => (
          <button
            key={x.key}
            aria-pressed={metric === x.key}
            onClick={() => A(x.key)}
          >
            {x.key}
            <b>{overview ? x.now : average(dated, x.key)}</b>
          </button>
        ))}
      </div>
      <Chart
        key={[metric, filter, mode].join("/")}
        rows={dated}
        metric={metric}
        select={match}
      />
    </>
  );
  const start = () =>
    run(async () => {
      await api(game + "/plan?key=" + encodeURIComponent(target), {});
      await load();
    });
  const training = (
    <div className={page === "training" ? "stack practice" : "stack"}>
      {page === "training" && (
        <div className="practice-hero">
          <img src="./trainingArt.webp" alt="" />
          <div>
            <h2>
              {labels[plan?.key || target] ||
                plan?.key ||
                target ||
                "Первая цель"}
            </h2>
            <p>
              {plan
                ? "Выполнено матчей · " +
                  plan.count +
                  " из " +
                  (plan.length ?? 5)
                : "Выбери один показатель для следующей серии."}
            </p>
            {plan && (
              <div className="steps">
                {Array.from({ length: plan.length ?? 5 }, (_, i) => (
                  <i key={i} className={i < plan.count ? "done" : ""} />
                ))}
              </div>
            )}
          </div>
        </div>
      )}
      <h3>
        {plan
          ? plan.key + " · " + plan.count + "/" + (plan.length ?? 5)
          : page === "training"
            ? "Показатель"
            : "Тренировки"}
      </h3>
      {!plan && s.plans[0] && (
        <p>
          <b>{s.plans[0].status}</b> · {s.plans[0].key} {s.plans[0].now} →{" "}
          {s.plans[0].result ?? "—"}
          {!s.plans[0].cancelled && (
            <span className="remaining">
              Сравни серию с базой и проверь результат на следующей группе игр.
              Один цикл не доказывает эффект упражнения.{" "}
              <a href={url + "progress"}>Смотреть динамику ↗</a>
            </span>
          )}
        </p>
      )}
      {plan ? (
        <>
          <p>{plan.exercise}</p>
          {page !== "training" && (
            <progress max={plan.length ?? 5} value={plan.count} />
          )}
          <div className="aim">
            {[
              ["База", plan.now],
              ["Цель", plan.target],
              ["Сейчас", plan.result ?? "—"],
            ].map(([label, v]) => (
              <span key={label}>
                {label}
                <b>{v ?? "—"}</b>
              </span>
            ))}
          </div>
          <div className="remaining">
            <b>Осталось матчей · {(plan.length ?? 5) - plan.count}</b>
            <p>
              {plan.result == null
                ? "После первого подходящего матча здесь появится изменение относительно базы."
                : "Изменение " +
                  plan.key +
                  " от базы · " +
                  (plan.result > plan.now ? "+" : "") +
                  measure(plan.result - plan.now) +
                  (plan.key.includes("%") ? " п. п." : "")}
            </p>
            {s.errors.some((x) => x.key === plan.key) && (
              <a href={url + "errors"}>Проверить наблюдение ↗</a>
            )}
          </div>
          {plan.evaluated?.map((mid) => (
            <a href={url + "match/" + mid} key={mid}>
              Учтён матч #{mid.slice(0, 8)} ↗
            </a>
          ))}
          <p>
            Проверяем среднее следующих матчей ({plan.length ?? 5})
            {plan.context ? " на " + plan.context : ""}
            {plan.mode ? " · режим " + plan.mode : ""}
            {plan.lane ? " · линия " + plan.lane : ""} и контрольные показатели
            ·{" "}
            {Object.keys(plan.controls ?? {}).join(", ") ||
              (game === "cs2" ? "KAST%" : "KP%")}
            . {plan.role ? "Подтверди ту же роль в новых матчах. " : ""}До
            завершения оценка предварительная. Игры без даты не учитываются.
          </p>
          <button
            disabled={busy}
            onClick={() => {
              if (
                confirm(
                  "Остановить тренировку и сохранить результат в истории?",
                )
              )
                run(async () => {
                  await api(game + "/cancel-plan", {});
                  await load();
                });
            }}
          >
            Остановить тренировку
          </button>
        </>
      ) : (
        <>
          {drills.length ? (
            <>
              <select
                aria-label="Цель"
                value={target}
                onChange={(e) => C(e.target.value)}
              >
                {drills.map((k) => (
                  <option key={k}>{k}</option>
                ))}
              </select>
              <p>{s.drills[target]}</p>
              {s.errors.find((x) => x.key === target) && (
                <a href={url + "errors"}>Почему выбрана эта цель ↗</a>
              )}
              <button className="btn hot" disabled={busy} onClick={start}>
                Начать тренировку <ArrowRight />
              </button>
            </>
          ) : (
            <p>Недостаточно данных</p>
          )}
        </>
      )}
      {plan &&
        (s.demo ? (
          <button
            className="btn hot"
            disabled={busy}
            onClick={() =>
              run(async () => {
                await api(game + "/next", {});
                await load();
              })
            }
          >
            {busy ? "Обновляем серию…" : "Добавить демо-матч"}
          </button>
        ) : (
          <a href={url + "connections"}>
            Обновить матчи <ArrowUpRight size="1em" />
          </a>
        ))}
    </div>
  );
  const history = (
    <>
      {s.plans
        .filter((p) => p.cancelled || p.count >= (p.length ?? 5))
        .map((p, i) => (
          <div className="row" key={i}>
            {date(p.started)} · {p.key} · {p.now} → {p.result} (цель {p.target})
            <b>{p.status}</b>
          </div>
        ))}
    </>
  );
  return (
    <div className={"workspace page-" + page}>
      <aside>
        <Logo />
        <Switch
          game={game}
          set={(g) => {
            location.hash = "#/app/" + g + "/" + (id ? "overview" : page);
          }}
        />

        <div>
          {icons.map((Icon, i) => (
            <a
              href={url + pages[i]}
              key={i}
              aria-current={
                (page === "match" ? "matches" : page) === pages[i]
                  ? "page"
                  : undefined
              }
            >
              <Icon size={19} />
              {titles[i]}
            </a>
          ))}
        </div>
      </aside>
      <main>
        <div className="toolbar">
          {page !== "match" && (
            <h1>
              {overview
                ? "Привет, " +
                  (s.demo
                    ? "пилот"
                    : Array.from(s.account?.name || s.name)
                        .slice(0, 22)
                        .join("")) +
                  "."
                : titles[pages.indexOf(page)]}
            </h1>
          )}
          <Theme />
          <span>{s.demo ? "Демо" : s.name}</span>
          <a
            aria-label="Импорт матчей"
            className="btn upload-btn"
            href={url + "upload"}
          >
            <Upload /> <em>Импорт матчей</em>
          </a>
        </div>
        {page === "match" && selected ? (
          <Header key={selected.id} {...props} r={selected} />
        ) : null}
        {!s.demo && <Sync game={game} page={page} reload={load} />}
        {page === "match" && !selected && (
          <p role="alert">
            Матч недоступен. <a href={url + "matches"}>К истории ↗</a>
          </p>
        )}
        {error && <p role="alert">{error}</p>}
        {page === "connections" ? (
          <Connections
            key="hub"
            demo={s.demo}
            manage={false}
            welcome={id === "welcome"}
            reload={load}
          />
        ) : page === "upload" ? (
          <Import game={game} s={s} reload={load} />
        ) : page === "settings" ? (
          <div className="preferences">
            <div className="stack user-settings">
              <div className="theme-desk">
                <Theme full />
                <span className="dial" aria-hidden="true">
                  <img src="./dial.webp" alt="" />
                  <span className="dial-face">
                    <img src="./dial.webp" alt="" />
                  </span>
                </span>
              </div>
              <p>
                {s.name} · ITER 1.3 · Final Release · Аналитика v{s.version}
              </p>
              <a href={url + "connections"}>
                Игровой аккаунт · {s.account?.name || "Подключение"}{" "}
                <ArrowUpRight size="1em" />
              </a>
              <Prefs {...props} />
              <p>{s.ai ? "ИИ включён" : "Рекомендации по правилам"}</p>
              <button className="btn black" onClick={() => run(logout)}>
                Выйти
              </button>
            </div>
            <Connections
              key="manage"
              demo={s.demo}
              manage
              welcome={false}
              reload={load}
            />
          </div>
        ) : page === "coach" ? (
          <>
            <Suspense
              fallback={
                <div className="skeleton" role="status">
                  Открываем диалог…
                </div>
              }
            >
              <Coach
                key={current?.id}
                game={game}
                s={s}
                reload={load}
                mid={current?.id}
                choose={C}
              />
            </Suspense>
          </>
        ) : !rows.length ? (
          <div className="empty">
            <img alt="" src="./mouse.webp" />
            <h3>Первая итерация</h3>
            <p>
              Привяжи Steam и выбери игру. После первого матча здесь появятся
              разбор и упражнение.
            </p>
            <a className="btn hot" href={url + "connections"}>
              Подключить игру <ArrowUpRight />
            </a>
            <a href={url + "upload"}>
              Добавить матч <ArrowUpRight size="1em" />
            </a>
          </div>
        ) : (
          <>
            {overview && (
              <>
                <Overview s={s} game={game} url={url} />
                <div className="list-heading">
                  <h3>Последние матчи</h3>
                  <a href={url + "matches"}>
                    Все матчи <ArrowUpRight size={19} />
                  </a>
                </div>
                {table}
                {current && (
                  <ReviewPanel {...props} key={current.id} r={current} />
                )}
                {s.dna.length > 0 && (
                  <>
                    <h3>Динамика игры</h3>
                    {trends}
                  </>
                )}
                {training}
              </>
            )}
            {page === "matches" && (
              <>
                {filters}
                {table}
              </>
            )}
            {page === "progress" && (
              <>
                {filters}
                {trends}
                <Evolution
                  key={filter + "/" + mode}
                  rows={dated}
                  dna={s.dna}
                  plans={s.plans}
                  game={game}
                  select={match}
                />
                {history}
              </>
            )}
            {page === "profile" && <Passport s={s} game={game} />}
            {page === "dna" && <DNA data={s.dna} />}
            {page === "errors" && (
              <div className="stack findings">
                {!s.errors.length && (
                  <p>
                    Повторяющихся отклонений не найдено. Для проверки нужно
                    минимум шесть матчей с одной метрикой.
                  </p>
                )}
                {s.errors.map((x) => (
                  <article key={x.key}>
                    <div className="finding-main">
                      <small>{x.key} · медиана</small>
                      <h3>{labels[x.key] || x.key}</h3>
                      <strong>
                        {x.before} → {x.now}
                      </strong>
                      <div className="finding-bars" aria-hidden="true">
                        {[x.before, x.now].map((v, i) => (
                          <i
                            key={i}
                            style={{
                              width:
                                (100 * (v ?? 0)) /
                                  Math.max(x.before ?? 0, x.now, 0.001) +
                                "%",
                            }}
                          />
                        ))}
                      </div>
                    </div>
                    <div>
                      <p>
                        {x.sign === 1 ? "Снижение" : "Рост"} медианы превысил
                        порог {x.threshold}.{" "}
                        {x.context || "Все карты или герои"}. Матчей — {2 * x.n}
                        . Уверенность {x.confidence}. Карта, герой и роль могли
                        измениться.
                      </p>
                      <p>{x.exercise}</p>
                      <div className="examples">
                        {x.examples.map((mid) => (
                          <a key={mid} href={url + "match/" + mid}>
                            #{mid.slice(0, 8)} ·{" "}
                            {measure(
                              x.values?.find((v) => v.id === mid)?.value ??
                                null,
                            )}{" "}
                            <ArrowUpRight size="1em" />{" "}
                          </a>
                        ))}
                      </div>
                      <button
                        className="btn hot"
                        onClick={() => {
                          C(x.key);
                          location.hash = url + "training";
                        }}
                      >
                        К тренировке
                      </button>
                    </div>
                  </article>
                ))}
              </div>
            )}
            {page === "training" && (
              <>
                {training}
                {history}
              </>
            )}
            {page === "match" && selected && (
              <Detail
                journal={
                  <Journal
                    key={selected.id}
                    note={s.notes[selected.id]}
                    mid={selected.id}
                    game={game}
                    reload={load}
                  />
                }
                row={selected}
                url={url}
                detail={
                  game === "dota" && !s.demo
                    ? () =>
                        run(async () => {
                          await api("dota/detail?mid=" + id, {});
                          await load();
                        })
                    : undefined
                }
                busy={busy}
              />
            )}
          </>
        )}
      </main>
    </div>
  );
}
function avg(v: number[]) {
  return +(v.reduce((a, b) => a + b, 0) / v.length).toFixed(2);
}
function average(rows: Match[], k: string) {
  const vals = rows
    .map((r) => r.metrics[k])
    .filter((n): n is number => n != null);
  return vals.length ? avg(vals) : "—";
}
function Detail({
  journal,
  row: r,
  url,
  detail,
  busy,
}: {
  journal: React.ReactNode;
  row: Match;
  url: string;
  detail?: () => void;
  busy: boolean;
}) {
  return (
    <div className="stack match-detail">
      <details>
        <summary>Источник и время обработки</summary>
        <p>
          #{r.id.slice(0, 12)} · импорт{" "}
          {r.imported_at
            ? new Date(r.imported_at * 1000).toLocaleString("ru")
            : "—"}{" "}
          · анализ{" "}
          {r.analyzed_at
            ? new Date(r.analyzed_at * 1000).toLocaleString("ru")
            : "—"}
        </p>
      </details>{" "}
      {detail && (
        <>
          <p>
            {r.advanced
              ? "Расширенный отчёт"
              : "Базовый отчёт. Часть событий может отсутствовать в OpenDota."}
          </p>
          <button className="btn" disabled={busy} onClick={detail}>
            {busy ? "Получаем…" : "Загрузить детали"}
          </button>
        </>
      )}
      <a href={url + "coach/" + r.id}>
        Спросить тренера <ArrowUpRight />
      </a>
      <Stories
        key={r.id + ":" + String(r.advanced)}
        match={r}
        game={url.includes("cs2") ? "cs2" : "dota"}
      />
      {journal}
      <h3>Показатели матча</h3>
      <Metrics key={"metrics-" + r.id} match={r} />
      {r.rounds && (
        <>
          <h3>Раунды</h3>
          {r.rounds.map((x) => (
            <div
              className="row"
              id={"round-" + x.round}
              tabIndex={-1}
              key={x.round}
            >
              #{x.round} · {x.side} · {x.won ? "Победа" : "Поражение"}
              <b>
                {x.K} / {x.D} / {x.A} · Урон{" "}
                {r.metrics.damage == null ? "—" : x.damage}
              </b>
              <b>
                {[
                  +x.FK ? "Первый фраг" : "",
                  +x.FD ? "Первая смерть" : "",
                  +x.trades ? "Размен" : "",
                  +x.traded ? "Тебя разменяли" : "",
                  +x.clutch ? (+x.clutchWon ? "Клатч выигран" : "Клатч") : "",
                ]
                  .filter(Boolean)
                  .join(" · ")}
              </b>
            </div>
          ))}
        </>
      )}
      {r.weapons && (
        <p>
          {Object.entries(r.weapons)
            .map(([k, v]) => k + " × " + v)
            .join(" · ")}
        </p>
      )}
      {!!r.gold?.length && (
        <details>
          <summary>Золото по минутам</summary>
          {r.gold.map((v, i) => (
            <div className="row" key={i}>
              {i} мин <b>{v ?? "—"}</b>
            </div>
          ))}
        </details>
      )}
      {!!r.items?.length && (
        <details>
          <summary>Предметы</summary>
          {r.items.map(([time, name], i) => (
            <div key={i} className="row">
              {Math.floor(time / 60)}:{String(time % 60).padStart(2, "0")}{" "}
              <b>{name}</b>
            </div>
          ))}
        </details>
      )}
    </div>
  );
}
