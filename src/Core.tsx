import { useEffect, useState } from "react";
import { api, call, type State, type Match, type Game } from "./api";
import { ArrowUpRight, ChartNoAxesCombined, RefreshCw } from "lucide-react";
import "./core.css";
type Props = { s: State; game: Game; reload: () => Promise<void> };
const roles: Record<string, string> = {
  unknown: "Роль не подтверждена",
  carry: "Керри",
  mid: "Мидер",
  offlane: "Оффлейн",
  support: "Поддержка",
  hard_support: "Полная поддержка",
};
type Fact = {
  id: string;
  key: string;
  value: number;
  before: number | null;
  points: { mid: string; value: number }[];
};
type Review = {
  mode: string;
  title: string;
  key: string;
  summary: string;
  facts: Fact[];
  issue: string;
  strength: string;
  interpretation?: string;
  action: string;
  caveat: string;
  pending?: boolean;
  error?: string;
  target?: { target: number; length: number };
  prior?: { key: string; result?: number; status: string };
};
const format = (v: number | null | undefined, k: string) =>
  v == null ? "—" : v + (k.includes("%") ? "%" : "");
const url = (g: Game) => "#/app/" + g + "/";
export function ReviewPanel({ game, s, reload, r }: { r: Match } & Props) {
  const [report, set] = useState<Review>(),
    [error, E] = useState(""),
    [attempt, R] = useState(0),
    [busy, B] = useState(false),
    [key, K] = useState("");
  useEffect(() => {
    let timer: number,
      tries = 0;
    const ctrl = new AbortController();
    async function load() {
      try {
        const x: Review = await (
          await call(
            game +
              "/review/" +
              r.id +
              (attempt && tries === 0 ? "?retry=true" : ""),
            {},
            ctrl.signal,
          )
        ).json();
        if (ctrl.signal.aborted) return;
        set(x);
        if (x.pending && tries++ < 15) timer = window.setTimeout(load, 3000);
        else if (x.pending) E("Разбор продолжается в фоне. Проверь позже.");
      } catch (e) {
        if (!ctrl.signal.aborted) E(String(e));
      }
    }
    E("");
    load();
    return () => {
      ctrl.abort();
      clearTimeout(timer);
    };
  }, [
    r.id,
    r.advanced,
    r.analyzed_at,
    r.role,
    r.time,
    attempt,
    game,
    s.plans.length,
    s.plans[0]?.status,
    s.plans[0]?.count,
    s.account?.preferences?.goal,
  ]);
  const fact = report?.facts.find((x) => x.key === key) || report?.facts[0];
  if (!report)
    return error ? (
      <button onClick={() => R(attempt + 1)}>{error} · Повторить</button>
    ) : (
      <div className="skeleton" role="status">
        Собираем разбор матча…
      </div>
    );
  if (!fact) return <p>{report.summary}</p>;
  const rounds =
    r.metrics.ADR == null
      ? []
      : r.rounds?.filter((x) => typeof x.damage === "number") || [];
  const peak = Math.max(1, ...rounds.map((x) => +x.damage));
  const max = Math.max(...fact.points.map((p) => p.value), 1);
  const active = s.plans.find((p) => !p.cancelled && p.count < (p.length ?? 5));
  const latest = s.rows.filter((x) => x.time).at(-1)?.id === r.id;
  return (
    <section className="review">
      <div>
        <div className="kicker">
          <ChartNoAxesCombined /> Тренер ITER /{" "}
          {report.mode === "ai"
            ? "ИИ"
            : report.pending && !error
              ? "Анализируем…"
              : "По правилам"}
        </div>
        <h3>{report.title}</h3>
        <p>{report.summary}</p>
        <p>{report.action}</p>
        {!r.time && game === "cs2" && (
          <button
            className="btn hot"
            onClick={() => {
              const form =
                document.querySelector<HTMLDetailsElement>(".date-edit");
              if (form) {
                form.open = true;
                form.querySelector("input")?.focus();
              } else location.hash = url(game) + "match/" + r.id;
            }}
          >
            Указать дату игры
          </button>
        )}
        {report.target && (
          <small>
            Ориентир · {report.key} {format(report.target.target, report.key)}{" "}
            за {report.target.length} матчей
          </small>
        )}
        <div className="coach-actions">
          {active ? (
            <a className="btn hot" href={url(game) + "training"}>
              К тренировке
            </a>
          ) : report.target && latest ? (
            <button
              disabled={busy}
              className="btn hot"
              onClick={async () => {
                B(true);
                try {
                  await api(
                    game + "/plan?key=" + encodeURIComponent(report.key),
                    {},
                  );
                  await reload();
                  location.hash = url(game) + "training";
                } catch (e) {
                  E(String(e));
                } finally {
                  B(false);
                }
              }}
            >
              Начать тренировку
            </button>
          ) : null}
          <a
            href={
              url(game) +
              (location.hash.includes("coach") ? "match/" : "coach/") +
              r.id
            }
          >
            {location.hash.includes("coach") ? "К отчёту" : "Обсудить"}{" "}
            <ArrowUpRight size={17} />
          </a>
        </div>
        {(error || report.error) && (
          <button onClick={() => R(attempt + 1)}>
            {error || report.error} · Обновить
          </button>
        )}
      </div>
      <div className="proof">
        <div>
          {rounds.length > 0 && fact.points.length === 1 ? (
            <strong>Урон по раундам</strong>
          ) : (
            <select
              aria-label="Доказательство"
              value={fact.key}
              onChange={(e) => K(e.target.value)}
            >
              {report.facts.map((x) => (
                <option key={x.id}>{x.key}</option>
              ))}
            </select>
          )}
          <small>
            {rounds.length > 0 && fact.points.length === 1
              ? "Оранжевый · победа"
              : "Сравнение матчей"}
          </small>
        </div>
        {fact.points.length > 1 ? (
          <div className="proof-bars">
            {fact.points.map((x) => (
              <a
                href={url(game) + "match/" + x.mid}
                key={x.mid}
                title={"Открыть #" + x.mid.slice(0, 8)}
                style={{ height: Math.max(3, (76 * x.value) / max) + "%" }}
              >
                <span>{x.value}</span>
              </a>
            ))}
          </div>
        ) : rounds.length ? (
          <div className="proof-bars plot">
            {rounds.map((x) => (
              <button
                type="button"
                aria-label={"Раунд " + x.round + " · урон " + x.damage}
                key={x.round}
                className={x.won ? "win" : ""}
                title={"Раунд " + x.round + " · " + x.damage}
                onClick={() => {
                  if (!document.getElementById("round-" + x.round)) {
                    sessionStorage.jump = r.id + ":" + x.round;
                    location.hash = url(game) + "match/" + r.id;
                  } else document.getElementById("round-" + x.round)?.focus();
                }}
                style={{
                  height: Math.max(3, (76 * Number(x.damage)) / peak) + "%",
                }}
              >
                <span>{x.damage}</span>
              </button>
            ))}
          </div>
        ) : (
          <div className="solo">{format(fact.value, fact.key)}</div>
        )}
        <div className="proof-stat">
          <span>
            {fact.key} в матче<b>{format(fact.value, fact.key)}</b>
          </span>
          {rounds.length && fact.points.length === 1 ? (
            <span>
              Урон за раунд<b>{r.metrics.ADR ?? "—"}</b>
            </span>
          ) : (
            <span>
              Раньше<b>{format(fact.before, fact.key)}</b>
            </span>
          )}
        </div>
        <small>
          {rounds.length && fact.points.length === 1
            ? "Нажми на столбец, чтобы открыть раунд."
            : fact.before == null
              ? "Для сравнения нужны три похожих матча с датами."
              : "Среднее по предыдущим играм · " +
                (fact.points.length - 1) +
                ". Нажми на столбец для отчёта."}
        </small>
      </div>
      <details>
        <summary>Как это понять</summary>
        <p>
          {report.strength} {report.issue}
        </p>
        <p>{report.interpretation}</p>
        <p>{report.caveat}</p>
        {report.prior && (
          <p>
            Предыдущая цель · {report.prior.key} · {report.prior.status}{" "}
            {report.prior.result ?? ""}
          </p>
        )}
      </details>
    </section>
  );
}

export function Header({ game, s, reload, r }: Props & { r: Match }) {
  useEffect(() => {
    const jump = sessionStorage.jump;
    if (jump?.startsWith(r.id + ":")) {
      delete sessionStorage.jump;
      document.getElementById("round-" + jump.split(":")[1])?.focus();
    }
  }, [r.id]);
  const cs = game === "cs2",
    m = r.metrics,
    keys = cs
      ? ["K/D", "ADR", "KAST%", "HS%", "Opening%"]
      : ["KDA", "GPM", "XPM", "LH/min", "KP%"];
  const [error, E] = useState("");
  async function save(path: string) {
    E("");
    try {
      await api(path, {});
      await reload();
    } catch (e) {
      E(String(e));
    }
  }
  const source = (
    {
      gc: "Steam · запись матча",
      demo: "Учебные данные",
      dem: "Загруженная запись",
      json: "Данные пользователя · без проверки",
      legacy: "Архивный импорт",
      opendota: "OpenDota",
    } as Record<string, string>
  )[r.source];
  return (
    <>
      <div className={"report-cover " + (cs ? "sand" : "blade")}>
        <img
          alt=""
          src={
            cs
              ? /mirage|dust/i.test(r.title)
                ? "./mirageArt.webp"
                : "./sight.webp"
              : "./dotaArt.webp"
          }
        />
        <a href={url(game) + "matches"}>← {cs ? "CS2" : "Dota 2"} / Матчи</a>
        <h1 className="match-heading">
          {r.title.replace(/^de_/, "")}{" "}
          {m.Rounds != null && m.won != null && (
            <span title="Счёт в учтённых раундах">
              {m.won} : {m.Rounds - m.won}
            </span>
          )}
        </h1>
        <div className="match-meta">
          <span>{source}</span>
          <span>
            {r.time
              ? new Date(r.time * 1000).toLocaleString("ru", {
                  dateStyle: "medium",
                  timeStyle: "short",
                })
              : "Дата неизвестна"}
            {r.time_source === "manual" ? " · вручную" : ""}
          </span>
          {r.duration_seconds != null ? (
            <span>
              {Math.floor(r.duration_seconds / 60)} мин{" "}
              {r.duration_seconds % 60} с
            </span>
          ) : (
            !!r.minutes && <span>≈{r.minutes} мин</span>
          )}
          <span>
            {r.win == null
              ? "Исход неизвестен"
              : r.win
                ? "Победа"
                : "Поражение"}
          </span>
          {!cs && (
            <>
              <span>
                {r.mode === "22" ? "All Pick" : "Режим " + r.mode}
                {r.lane ? " · линия " + r.lane : ""}
              </span>
              <select
                aria-label="Моя роль"
                value={r.role || "unknown"}
                onChange={(e) =>
                  save("dota/role/" + r.id + "?role=" + e.target.value)
                }
              >
                {roleOptions}
              </select>
            </>
          )}
        </div>
      </div>
      {cs && ["unknown", "manual"].includes(r.time_source) && (
        <details className="date-edit">
          <summary>
            {r.time
              ? "Исправить дату"
              : "Укажи время игры для учёта в тренировках"}
          </summary>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              save(
                "cs2/date/" +
                  r.id +
                  "?played_at=" +
                  Math.floor(
                    Date.parse(
                      String(new FormData(e.currentTarget).get("played")),
                    ) / 1000,
                  ),
              );
            }}
          >
            <input
              aria-label="Время матча"
              name="played"
              type="datetime-local"
              required
            />
            <button className="btn black">Сохранить время</button>
          </form>
        </details>
      )}
      {error && <p role="alert">{error}</p>}
      <div className="scoreline">
        {keys.map((k) => (
          <div key={k}>
            {k}
            <b>{format(m[k], k)}</b>
          </div>
        ))}
      </div>
      {!cs && r.gold && r.gold.length > 1 && <Economy gold={r.gold} />}
      {!!r.rounds?.length && (
        <div className="ribbon">
          <strong>Раунды</strong>
          {r.rounds.map((x) => (
            <button
              key={x.round}
              className={x.won ? "win" : ""}
              onClick={() =>
                document.getElementById("round-" + x.round)?.focus()
              }
            >
              {x.round}　{x.won ? "В" : "П"}
            </button>
          ))}
        </div>
      )}
      <ReviewPanel {...{ game, s, reload, r }} />
    </>
  );
}
const roleOptions = Object.entries(roles).map(([v, n]) => (
  <option key={v} value={v}>
    {n}
  </option>
));
export function Prefs({ s, game, reload }: Props) {
  const [status, M] = useState("");
  const pref = s.account?.preferences;
  if (!s.account || s.demo) return null;
  return (
    <details>
      <summary>Предпочтения тренера</summary>
      <form
        className="stack"
        onSubmit={async (e) => {
          e.preventDefault();
          try {
            await api(
              game + "/preferences",
              Object.fromEntries(new FormData(e.currentTarget)),
            );
            await reload();
            M("Сохранено");
          } catch (err) {
            M(String(err));
          }
        }}
      >
        <label>
          Цель{" "}
          <select defaultValue={pref?.goal} name="goal">
            <option value="">Подобрать автоматически</option>
            {Object.keys(s.drills).map((k) => (
              <option key={k}>{k}</option>
            ))}
          </select>
        </label>
        <label>
          {game === "cs2" ? "Любимая карта" : "Любимый герой"}
          <input name="favorite" defaultValue={pref?.favorite} maxLength={60} />
        </label>
        {game === "dota" && (
          <label>
            Любимая роль{" "}
            <select name="role" defaultValue={pref?.role}>
              {roleOptions}
            </select>
          </label>
        )}
        <button className="btn black">Сохранить</button>
        {status}
      </form>
    </details>
  );
}

type Result = {
  active: number;
  tasks: {
    game: Game;
    kind: string;
    status: string;
    error?: string;
    id: string;
    mid?: string;
    added?: number;
  }[];
};
const taskType: Record<string, string> = {
  review: "Разбор тренера",
  sync: "История",
  details: "Детали матча",
  replay: "Запись матча",
};
const names: Record<string, string> = {
  queued: "В очереди",
  lookup: "Запрос в Steam",
  download: "Скачиваем запись",
  parse: "Разбираем запись",
  details: "Получаем статистику",
  sync: "Ищем новые матчи",
  review: "Готовим рекомендации",
  retry: "Повторим автоматически",
  unavailable: "Запись недоступна",
  failed: "Обновление не удалось",
  ready: "Готово",
};
export function Sync({
  reload,
  game,
  page,
}: {
  reload: () => Promise<void>;
  game: Game;
  page: string;
}) {
  const [data, D] = useState<Result>(),
    [err, E] = useState(""),
    [retry, R] = useState(0);
  useEffect(() => {
    let last = data?.tasks.map((t) => t.id + t.status).join() ?? "",
      dead = false,
      timer: number,
      seen = false;
    async function poll() {
      try {
        const x: Result = await api("sync");
        if (dead) return;
        E("");
        D(x);
        const signature = x.tasks.map((t) => t.id + t.status).join();
        if (
          !x.active &&
          (seen ||
            (signature !== last && x.tasks.some((t) => t.status === "ready")))
        ) {
          await reload();
          window.dispatchEvent(new Event("iter-sync"));
        }
        last = signature;
        if (dead) return;
        seen = !!x.active;
        if (x.active || page === "connections")
          timer = window.setTimeout(poll, x.active ? 4200 : 9000);
      } catch (e) {
        if (!dead) E(String(e));
      }
    }
    E("");
    if (!data)
      api("sync", {})
        .then(poll)
        .catch((e) => {
          if (!dead) E(String(e));
        });
    else poll();
    return () => {
      dead = true;
      clearTimeout(timer);
    };
  }, [game, page, retry]);
  if (err)
    return (
      <div role="alert" className="sync-error">
        {err} <button onClick={() => R(retry + 1)}>Обновить ↗</button>
      </div>
    );
  if (!data) return null;
  const tasks = data.tasks.filter(
    (t) => t.game === game || page === "connections",
  );
  const failed = tasks.filter((t) =>
    ["failed", "unavailable"].includes(t.status),
  ).length;
  if (
    !tasks.length ||
    (!data.active &&
      !["overview", "connections"].includes(page) &&
      !tasks.some((t) => t.error))
  )
    return null;
  return (
    <details
      className="sync-status"
      open={!!data.active && page === "connections"}
    >
      <summary>
        <RefreshCw size={17} />{" "}
        {data.active
          ? "Синхронизация · " + data.active
          : failed
            ? "Требуют внимания · " + failed
            : "Последнее обновление"}
      </summary>
      {tasks.map((t) => (
        <div key={t.id}>
          <b>
            {t.game === "cs2" ? "CS2" : "Dota 2"} ·{" "}
            {taskType[t.kind] ?? "Задача"} ·{" "}
            {names[t.status] ?? "Уточняем статус"}
          </b>{" "}
          {t.error}
          {t.added != null ? " · новых " + t.added : ""}{" "}
          {t.mid && t.status === "ready" && (
            <a href={url(t.game) + "match/" + t.mid}>К отчёту ↗</a>
          )}{" "}
          {t.status === "unavailable" && t.game === "cs2" && (
            <a href={url("cs2") + "upload"}>Резервный импорт ↗ </a>
          )}
          {t.error && t.status !== "retry" && (
            <button
              onClick={async () => {
                try {
                  await api("sync/" + t.id + "/retry", {});
                  R(retry + 1);
                } catch (e) {
                  E(String(e));
                }
              }}
            >
              Повторить
            </button>
          )}
        </div>
      ))}
    </details>
  );
}

function Economy({ gold }: { gold: (number | null)[] }) {
  const [minute, set] = useState(gold.length - 1);
  const max = Math.max(1, ...gold.filter((v) => v != null));
  const points = gold.map((v, i) => [
    (i * 800) / (gold.length - 1),
    v == null ? null : 168 - (150 * v) / max,
  ]);
  const shown = Math.min(minute, gold.length - 1);
  return (
    <section className="economy">
      <h3>Золото по минутам</h3>
      <b>
        {shown} мин ·{" "}
        {gold[shown] == null
          ? "Нет данных"
          : gold[shown].toLocaleString("ru") + " золота"}
      </b>
      <svg role="img" aria-label="Динамика золота" viewBox="0 0 800 180">
        <path stroke="var(--rule)" d="M0 18H800M0 68H800M0 118H800M0 168H800" />
        {points.map(([x, y], i) =>
          y == null ? null : (
            <g key={i}>
              {i > 0 && points[i - 1][1] != null && (
                <line
                  x1={points[i - 1][0]!}
                  y1={points[i - 1][1]!}
                  x2={x!}
                  y2={y}
                  stroke="#fa6922"
                  strokeWidth="4"
                />
              )}
              <circle
                cx={x!}
                cy={y}
                r={shown === i ? 7 : 3}
                fill={shown === i ? "var(--ink)" : "#fa6922"}
              />
            </g>
          ),
        )}
      </svg>
      <input
        aria-label="Минута матча"
        type="range"
        min={0}
        max={gold.length - 1}
        value={shown}
        onChange={(e) => set(+e.target.value)}
      />
    </section>
  );
}
