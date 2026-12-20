import { ArrowUpRight } from "lucide-react";
import { useState } from "react";
import { Print, magnitude, labels, measure } from "./Crystal";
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
    <section className="dna-desk">
      <div className="dna-stage">
        <div className="switch">
          <button aria-pressed={!past} onClick={() => P(false)}>
            Сейчас
          </button>
          <button aria-pressed={past} onClick={() => P(true)}>
            Раньше
          </button>
        </div>
        <Print
          values={data.map((x) => magnitude(x, past ? x.before : x.now))}
          keys={data.map((x) => x.key)}
          active={a}
          pick={A}
        />
        <small>
          ITER / CORE　 ·　 {String(a + 1).padStart(2, "0")}　 /　 {d.key}
        </small>
      </div>
      <div className="layers">
        <div>
          <span />
          <span>Показатель</span>
          <span>Было</span>
          <span>Стало</span>
          <span>Δ</span>
        </div>
        {data.map((x, i) => (
          <button key={x.key} aria-pressed={a === i} onClick={() => A(i)}>
            <small>{String(i + 1).padStart(2, "0")}</small>
            <b>{x.key}</b>
            <span>{measure(x.before)}</span>
            <strong>{measure(x.now)}</strong>
            <span
              className={
                x.before == null
                  ? ""
                  : (x.now - x.before) * x.sign >= 0
                    ? "positive"
                    : "negative"
              }
            >
              {x.before == null
                ? "—"
                : (x.now > x.before ? "+" : "") + measure(x.now - x.before)}
            </span>
          </button>
        ))}
        <div className="decode" aria-live="polite">
          <h3>{labels[d.key] || d.key}</h3>
          <p>
            {d.before == null
              ? "Пока нет предыдущей серии."
              : d.now === d.before
                ? "Среднее не изменилось."
                : (d.now - d.before) * d.sign > 0
                  ? "Результат улучшился."
                  : "Результат снизился."}{" "}
            {d.sign < 0 ? "Здесь меньше — лучше. " : ""}Среднее за {d.n} игр с
            показателем {d.key}. Твоя медиана — {measure(d.median)}.
          </p>
          <details>
            <summary>Как читать слои</summary>
            <p>
              Один слой — один показатель. Чем лучше значение относительно твоей
              медианы, тем шире пластина. Оранжевый контур отмечает выбор.
              Пунктир означает, что измерений нет. Цвет материала не влияет на
              оценку.
              {d.spread != null && <> Стандартное отклонение — {d.spread}.</>}
              {!!d.quartiles.length && (
                <>
                  {" "}
                  Центральные 50% — от {d.quartiles[0]} до {d.quartiles[2]}.
                </>
              )}
            </p>
          </details>
        </div>
      </div>
    </section>
  );
}
