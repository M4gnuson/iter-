import { ArrowUpRight } from "lucide-react";
import { useState } from "react";
import { Print } from "./Landing";
import { date, type Match, type Axis } from "./api";
export function Chart({
  rows,
  metric,
  select,
}: {
  rows: Match[];
  metric: string;
  select: (v: string) => void;
}) {
  const [index, I] = useState(-1);
  const valid = rows.filter((x) => x.metrics[metric] != null).slice(-30);
  const values = valid.map((x) => Number(x.metrics[metric]));
  const min = Math.min(...values),
    max = Math.max(...values),
    n = values.length;
  if (!n) return <p>Недостаточно данных</p>;
  const pts = values.map((v, i) => [
    n === 1 ? 415 : 54 + (720 * i) / (n - 1),
    190 - (155 * (v - min)) / (max - min || 1),
  ]);
  const idx = index >= 0 && index < n ? index : n - 1;
  const current = valid[idx];
  const window = values.slice(Math.max(0, idx - 4), idx + 1);
  const rolling = +(window.reduce((a, b) => a + b) / window.length).toFixed(2);
  return (
    <div className="chart">
      <div className="chartbar">
        <b>
          {metric} · {values[idx]}
        </b>
        <button onClick={() => select(current.id)}>
          {current.title} · {date(current.time)} <ArrowUpRight size="1em" />
        </button>
      </div>
      <svg viewBox="0 0 800 240">
        <defs>
          <linearGradient id="fade" x2="0" y2="1">
            <stop stopColor="#ff5000" stopOpacity=".33" />
            <stop offset="1" stopColor="#ff5000" stopOpacity="0" />
          </linearGradient>
        </defs>
        {[0, 0.5, 1].map((t) => (
          <g key={t}>
            <text x="0" y={195 - 155 * t}>
              {+(min + t * (max - min)).toFixed(1)}
            </text>
            <path d={"M54 " + (190 - 155 * t) + "H774"} stroke="#ddd" />
          </g>
        ))}
        <polygon
          points={"54,210 " + pts.join(" ") + " 774,210"}
          fill="url(#fade)"
        />
        <polyline
          points={pts.join(" ")}
          stroke="var(--hot)"
          strokeWidth="3"
          fill="none"
        />
        {pts.map(([x, y], i) => (
          <g key={i} onMouseEnter={() => I(i)} onClick={() => I(i)}>
            <circle
              cx={x}
              cy={y}
              r={idx === i ? 8 : 5}
              fill={idx === i ? "var(--hot)" : "white"}
              stroke="var(--hot)"
              strokeWidth="3"
            />
            <rect
              x={x - 360 / n}
              y="10"
              width={720 / n}
              height="200"
              fill="transparent"
            />
            {i % Math.ceil(n / 6) === 0 && (
              <text x={x} y="233" textAnchor="middle">
                {date(valid[i].time)}
              </text>
            )}
          </g>
        ))}
      </svg>
      <input
        aria-label="Матч на графике"
        type="range"
        min="0"
        max={n - 1}
        value={idx}
        onChange={(e) => I(+e.target.value)}
      />
      <small>
        Среднее за {window.length} игр до выбранной включительно · {rolling}
      </small>
    </div>
  );
}
export function DNA({ data }: { data: Axis[] }) {
  const [a, A] = useState(0),
    d = data[a];
  const [past, P] = useState(false);
  if (!d) return <p>Недостаточно данных</p>;
  return (
    <>
      <div className="switch">
        <button aria-pressed={!past} onClick={() => P(false)}>
          Сейчас
        </button>
        <button aria-pressed={past} onClick={() => P(true)}>
          Раньше
        </button>
      </div>
      <div className="finger">
        <Print
          values={data.map((x) => {
            const val = past ? x.before : x.now;
            return val == null
              ? 0
              : Math.min(
                  1,
                  Math.max(
                    0.05,
                    0.5 +
                      (x.sign * (val - x.median)) / (2 * Math.max(1, x.median)),
                  ),
                );
          })}
          active={a}
          pick={A}
        />
        <div>
          {data.map((x, i) => (
            <button
              key={x.key}
              className={"row " + (a === i ? "selected" : "")}
              onClick={() => A(i)}
            >
              {x.key}
              <b>{(past ? x.before : x.now) ?? "Недостаточно данных"}</b>
            </button>
          ))}
        </div>
      </div>
      <h3>
        {d.key} · {d.before ?? "—"} → {d.now}
      </h3>
      <p>
        Период — {d.n} матчей с этим показателем. Половина дуги — твоя медиана (
        {d.median}). Больше заполнение — лучше относительно неё. Пустая дуга
        означает нехватку данных.
        {d.spread != null && <> Стандартное отклонение — {d.spread}.</>}
        {!!d.quartiles.length && (
          <>
            {" "}
            Центральные 50% твоих значений — от {d.quartiles[0]} до{" "}
            {d.quartiles[2]}.
          </>
        )}
      </p>
    </>
  );
}
