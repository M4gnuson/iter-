import { useState } from "react";
import { ArrowRight, ArrowUpRight, ArrowDownRight } from "lucide-react";
import { Print, magnitude, measure, labels } from "./Crystal";
import { type Axis, type State, type Match, type Game, date } from "./api";

function spark(rows: Match[], axis: Axis) {
  const values = rows
    .filter((x) => x.time)
    .map((r) => r.metrics[axis.key])
    .filter((x): x is number => x != null)
    .slice(-10);
  if (values.length < 2) return null;
  const lo = Math.min(...values),
    range = Math.max(...values) - lo;
  return (
    <svg
      viewBox="0 0 160 50"
      role="img"
      aria-label={axis.key + " по матчам " + values.join(", ")}
    >
      <polyline
        fill="none"
        stroke="#ff722a"
        strokeWidth="3"
        strokeLinejoin="round"
        points={values
          .map((v, i) =>
            [
              2 + (155 * i) / (values.length - 1),
              range ? 46 - (41 * (v - lo)) / range : 24,
            ].join(","),
          )
          .join(" ")}
      />
    </svg>
  );
}
export function Overview({
  s,
  url,
  game,
}: {
  s: State;
  url: string;
  game: Game;
}) {
  const [active, pick] = useState(0);
  const d = s.dna[active] || s.dna[0];
  const issue = s.errors[0],
    plan = s.plans.find((p) => !p.cancelled && p.count < (p.length ?? 5));
  const latest = s.rows.filter((x) => x.time).at(-1);
  const focus = plan || issue;
  const diff = d?.before != null ? d.now - d.before : null;
  const good = diff != null && diff * d.sign >= 0;
  return (
    <div className="overview-stage">
      <section className="panel-dna">
        <div className="numbers">
          <a href={url + "dna"}>
            Player DNA <ArrowUpRight />
          </a>
          {d ? (
            <>
              <div className="reading">
                <b
                  style={{
                    fontSize: measure(d.now).length > 5 ? "10cqi" : undefined,
                  }}
                >
                  {measure(d.now)}
                </b>
                <span>{d.key}</span>
              </div>
              <div className="delta">
                <div>
                  {diff != null && (
                    <strong className={good ? "up" : "down"}>
                      {diff !== 0 &&
                        (diff > 0 ? <ArrowUpRight /> : <ArrowDownRight />)}
                      {diff > 0 ? "+" : ""}
                      {measure(diff)}
                    </strong>
                  )}
                  <small>
                    Среднее за {d.n} игр
                    {diff == null ? " · нет сравнения" : " · к прошлой серии"}
                  </small>
                </div>
                {spark(s.rows, d)}
              </div>
            </>
          ) : (
            <p>Для сравнения нужна дата матча. Добавь её в отчёте.</p>
          )}
        </div>
        {d && (
          <>
            <Print
              values={s.dna.map((a) => magnitude(a))}
              active={active}
              pick={pick}
              keys={s.dna.map((x) => x.key)}
            />
            <div className="mini-stats">
              {s.dna.slice(0, 4).map((x) => (
                <button
                  aria-pressed={x === d}
                  key={x.key}
                  onClick={() => pick(s.dna.indexOf(x))}
                >
                  {x.key}
                  <b>{measure(x.now)}</b>
                </button>
              ))}
            </div>
          </>
        )}
      </section>
      <section className="focus-panel">
        <img src="./star.webp" alt="" />
        <h3>
          Фокус <br />
          тренера
        </h3>
        <div>
          <h4>
            {focus
              ? labels[focus.key] || focus.key
              : game === "cs2"
                ? "Разбор раундов"
                : "Разбор матча"}
          </h4>
          <p>
            {focus?.exercise ||
              "Посмотри, чем последняя игра отличается от предыдущих. Проверь один вывод в следующем матче."}
          </p>
          <a href={url + (plan ? "training" : "coach")}>
            {plan
              ? "К тренировке · " + plan.count + "/" + (plan.length ?? 5)
              : "К тренеру"}{" "}
            <ArrowRight size={20} />
          </a>
        </div>
      </section>
      {latest && (
        <a className="last-link" href={url + "match/" + latest.id}>
          <span>Последний матч · {date(latest.time)}</span>
          <b>{latest.title}</b>
          <strong>
            {latest.win == null
              ? "Без исхода"
              : latest.win
                ? "Победа"
                : "Поражение"}
          </strong>
          <span>
            {["K", "D", "A"].map((k) => latest.metrics[k] ?? "—").join(" / ")}
          </span>
          <ArrowUpRight />
        </a>
      )}
    </div>
  );
}

export function MatchList({
  rows,
  game,
  url,
}: {
  rows: Match[];
  game: Game;
  url: string;
}) {
  const cs = game === "cs2";
  return (
    <div className="matchlist">
      <div className="columns">
        <span>Дата</span>
        <span>{cs ? "Карта" : "Герой"}</span>
        <span>Результат</span>
        <span>K / D / A</span>
        <span>{cs ? "ADR" : "GPM"}</span>
        <span>{cs ? "HS%" : "XPM"}</span>
      </div>
      {rows.map((r) => (
        <a className="match game-row" key={r.id} href={url + "match/" + r.id}>
          <span>
            {date(r.time)}
            {r.time
              ? " · " +
                new Date(r.time * 1000).toLocaleTimeString("ru", {
                  hour: "2-digit",
                  minute: "2-digit",
                })
              : ""}
          </span>
          <b>
            <i
              className={cs ? "cs-thumb" : "dota-thumb"}
              style={{
                backgroundImage:
                  'url("./' +
                  (cs
                    ? /mirage|dust/i.test(r.title)
                      ? "mirageArt"
                      : "sight"
                    : "dotaArt") +
                  '.webp")',
              }}
            />
            {r.title.replace(/^de_/, "")}
          </b>
          <span>
            <strong className={r.win == null ? "neutral" : r.win ? "won" : ""}>
              {r.win == null ? "Нет исхода" : r.win ? "Победа" : "Поражение"}
            </strong>
          </span>
          <span>
            {["K", "D", "A"].map((k) => r.metrics[k] ?? "—").join(" / ")}
          </span>
          <b data-metric={cs ? "ADR" : "GPM"}>
            {measure(r.metrics[cs ? "ADR" : "GPM"])}
          </b>
          <b data-metric={cs ? "HS%" : "XPM"}>
            {measure(r.metrics[cs ? "HS%" : "XPM"])}
          </b>
          <ArrowUpRight size={20} />
        </a>
      ))}
    </div>
  );
}
