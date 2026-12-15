import { useEffect, useState } from "react";
import { ArrowLeft, ArrowRight } from "lucide-react";
import { call, date, type Game, type Axis, type Match, type Plan } from "./api";
import { Print } from "./Landing";
import "./history.css";
type Episode = { at: number; title: string; detail: string };
export function Stories({ match, game }: { match: Match; game: Game }) {
  const [events, set] = useState<Episode[]>(),
    [idx, I] = useState(0),
    [err, E] = useState("");
  const cs = game === "cs2",
    available =
      match.rounds?.length || match.gold?.length || match.items?.length;
  useEffect(() => {
    if (!available) return;
    const c = new AbortController();
    call(game + "/stories/" + match.id, undefined, c.signal)
      .then((r) => r.json())
      .then(set)
      .catch((e) => {
        if (!c.signal.aborted) E(String(e));
      });
    return () => c.abort();
  }, [match.id, game, available]);
  if (!available) return null;
  if (err) return <p role="alert">{err}</p>;
  if (!events) return <div className="skeleton" />;
  if (!events.length) return null;
  const event = events[idx] || events[0];
  return (
    <section className="story">
      <div>
        <span>
          MATCH STORIES　/　{idx + 1} из {events.length}
        </span>
        <div>
          <button
            aria-label="Предыдущий эпизод"
            disabled={!idx}
            onClick={() => I(idx - 1)}
          >
            <ArrowLeft />
          </button>
          <button
            aria-label="Следующий эпизод"
            disabled={idx >= events.length - 1}
            onClick={() => I(idx + 1)}
          >
            <ArrowRight />
          </button>
        </div>
      </div>
      <div aria-live="polite" key={idx}>
        <b>
          {cs
            ? "R" + String(event.at).padStart(2, "0")
            : Math.floor(event.at / 60) +
              ":" +
              String(event.at % 60).padStart(2, "0")}
        </b>
        <div>
          <h3>{event.title}</h3>
          <p>{event.detail}</p>
          {cs && (
            <button
              onClick={() =>
                document.getElementById("round-" + event.at)?.focus()
              }
            >
              К раунду ↓
            </button>
          )}
        </div>
      </div>
      <footer>
        {events.map((e, i) => (
          <button
            key={i}
            aria-label={"Эпизод " + (i + 1)}
            aria-pressed={i === idx}
            onClick={() => I(i)}
            title={e.title}
          />
        ))}
      </footer>
    </section>
  );
}
const day = 86400;
function asDate(time: number) {
  return new Date(time * 1000).toISOString().slice(0, 10);
}
function mean(rows: Match[], key: string) {
  const v = rows
    .map((r) => r.metrics[key])
    .filter((n): n is number => n != null);
  return {
    n: v.length,
    value: v.length
      ? +(v.reduce((sum, n) => sum + n, 0) / v.length).toFixed(2)
      : null,
  };
}
export function Evolution({
  rows,
  dna,
  plans,
  game,
  select,
}: {
  rows: Match[];
  dna: Axis[];
  plans: Plan[];
  game: Game;
  select: (id: string) => void;
}) {
  const [period, P] = useState("7"),
    [cursor, C] = useState(rows.length - 1),
    [active, A] = useState(0);
  const end = rows[Math.min(cursor, rows.length - 1)]?.time || 0;
  const [from, F] = useState(asDate(end - 6 * day)),
    [to, T] = useState(asDate(end));
  if (!rows.length || !dna.length) return null;
  const plan = period.startsWith("p") ? plans[+period.slice(1)] : null;
  const custom = period === "custom";
  const stop = custom ? Date.parse(to) / 1000 + day : end + 1;
  const start = custom ? Date.parse(from) / 1000 : stop - +period * day;
  const comparable = plan
    ? rows.filter(
        (r) =>
          (!plan.context || r.title === plan.context) &&
          (!plan.mode || r.mode === plan.mode) &&
          (!plan.lane || r.lane === plan.lane) &&
          (!("role" in plan) || (r.role ?? null) === (plan.role ?? null)) &&
          (plan.short == null ||
            (r.minutes != null && r.minutes < 25 === plan.short)) &&
          r.complete !== false &&
          r.metrics[plan.key] != null &&
          (r.metrics.Rounds ?? 8) >= 8,
      )
    : [];
  const cutoff = plan?.after ?? plan?.started ?? 0;
  const left = plan
    ? comparable.filter((r) => r.time <= cutoff).slice(-plan.n)
    : rows.filter((r) => r.time >= start - (stop - start) && r.time < start);
  const right = plan
    ? comparable.filter((r) => r.time > cutoff).slice(0, plan.length ?? 5)
    : rows.filter((r) => r.time >= start && r.time < stop);
  const stats = dna.map((axis) => ({
    ...axis,
    left: mean(left, axis.key),
    right: mean(right, axis.key),
  }));
  const chosen = stats[active] || stats[0];
  function trace(side: "left" | "right") {
    return (
      <Print
        pick={A}
        active={active}
        values={stats.map((a) => {
          const val = a[side].value;
          return val == null
            ? 0
            : Math.min(
                1,
                Math.max(
                  0.05,
                  0.5 +
                    (a.sign * (val - a.median)) / (2 * Math.max(1, a.median)),
                ),
              );
        })}
      />
    );
  }
  return (
    <section className="evolution">
      <div>
        <h3>ITER Evolution</h3>
        <select
          aria-label="Сравнить периоды"
          value={period}
          onChange={(e) => P(e.target.value)}
        >
          <option value="7">За 7 дней</option>
          <option value="30">За 30 дней</option>
          <option value="custom">Свой период</option>
          {plans.map((p, i) => (
            <option key={i} value={"p" + i}>
              До и после · {p.key} · {date(p.started)}
            </option>
          ))}
        </select>
      </div>
      {custom ? (
        <div>
          <label>
            С{" "}
            <input
              aria-label="Дата начала"
              type="date"
              value={from}
              onChange={(e) => F(e.target.value)}
            />
          </label>
          <label>
            По{" "}
            <input
              aria-label="Дата окончания"
              type="date"
              min={from}
              value={to}
              onChange={(e) => T(e.target.value)}
            />
          </label>
        </div>
      ) : (
        !plan && (
          <label>
            До матча {date(end)} ·{" "}
            {rows[Math.min(cursor, rows.length - 1)]?.title}
            <input
              aria-label="Конец сравнения"
              type="range"
              min={0}
              max={rows.length - 1}
              value={cursor}
              onChange={(e) => C(+e.target.value)}
            />
          </label>
        )
      )}
      <small>
        {plan
          ? "Сравнение с базой упражнения. Причинная связь не установлена."
          : "Сравнение с предыдущим интервалом той же длины."}{" "}
        {game === "cs2" ? "Матчи без даты игры исключены из сравнения." : ""}
      </small>
      {left.length && right.length ? (
        <>
          <div className="traces">
            {(["left", "right"] as const).map((side) => (
              <div key={side}>
                {trace(side)}
                <small>
                  {side === "left" ? "Раньше" : "Позже"} · {chosen.key} · игр{" "}
                  {chosen[side].n}
                </small>
                <b>{chosen[side].value ?? "—"}</b>
              </div>
            ))}
          </div>
          <div className="axes">
            {stats.map((a, i) => (
              <button
                key={a.key}
                aria-pressed={active === i}
                onClick={() => A(i)}
              >
                {a.key}
              </button>
            ))}
          </div>
          {Math.min(chosen.left.n, chosen.right.n) < 3 && (
            <p>Мало данных для устойчивого сравнения.</p>
          )}
          <details>
            <summary>Матчи в расчёте · {chosen.key}</summary>
            {[left, right].map((rs, i) => (
              <div key={i}>
                <b>{i ? "Позже" : "Раньше"}</b>
                {rs
                  .filter((r) => r.metrics[chosen.key] != null)
                  .map((r) => (
                    <button
                      key={r.id}
                      className="row"
                      onClick={() => select(r.id)}
                    >
                      {date(r.time)} · {r.title} ↗<b>{r.metrics[chosen.key]}</b>
                    </button>
                  ))}
              </div>
            ))}
          </details>
        </>
      ) : (
        <p>Недостаточно данных. Выбери интервал с матчами в обеих группах.</p>
      )}
    </section>
  );
}
