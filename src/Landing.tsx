import { useEffect, useState } from "react";
import sample from "./sample.json";
import {
  ArrowRight,
  ArrowUpRight,
  Plus,
  Folder,
  Minus,
  Maximize,
  Minimize,
  Sparkle,
  ArrowLeft,
} from "lucide-react";
import { Hero, Logo } from "./Hero";
import type { Game } from "./api";
export function Switch({ game, set }: { game: Game; set: (g: Game) => void }) {
  return (
    <div className="switch">
      <button aria-pressed={game === "cs2"} onClick={() => set("cs2")}>
        CS2
      </button>
      <button aria-pressed={game === "dota"} onClick={() => set("dota")}>
        Dota 2
      </button>
    </div>
  );
}
export function Print({
  values,
  active = 0,
  pick,
}: {
  values: number[];
  active?: number;
  pick: (i: number) => void;
}) {
  return (
    <svg
      className="print"
      viewBox="0 0 300 300"
      aria-label="Цифровой отпечаток"
    >
      {values.map((v, i) => {
        const a = 360 / values.length;
        return (
          <g
            key={i}
            transform={"rotate(" + (a * i - 90) + " 150 150)"}
            stroke={i === active ? "currentColor" : "var(--hot)"}
            onClick={() => pick(i)}
          >
            <circle
              cx="150"
              cy="150"
              r="128"
              fill="none"
              strokeWidth="17"
              opacity=".14"
              pathLength="360"
              strokeDasharray={a - 3 + " 360"}
            />
            <circle
              cx="150"
              cy="150"
              r="128"
              fill="none"
              strokeWidth="10"
              pathLength="360"
              strokeDasharray={(a - 3) * v + " 360"}
            />
          </g>
        );
      })}
      <g
        transform="rotate(32 150 150)"
        stroke="var(--hot)"
        strokeWidth="6"
        fill="none"
        strokeLinecap="round"
      >
        {Array.from({ length: 8 }, (_, i) => {
          const r = 12 + i * 10;
          return (
            <path
              key={i}
              d={`M${150 - r - 6} ${170 - i * 5} Q${150 - r} 155 ${150 - r} 140 A${r} ${r} 0 0 1 ${150 + r} 140 Q${150 + r} ${210 - i * 3} ${125 + r} ${225 - i * i}`}
            />
          );
        })}
        <path d="M150 140Q150 185 128 210M85 164L83 170M105 186L102 193" />
      </g>
    </svg>
  );
}
const steps = ["Анализ", "Тренировка", "Прогресс"];
function Pad() {
  return (
    <svg
      viewBox="0 0 64 64"
      aria-hidden="true"
      stroke="currentColor"
      strokeLinejoin="round"
      strokeWidth="3"
    >
      <path d="M22 14h20q10 0 13 10l5 22q2 13-9 10L40 45H24L13 56Q2 59 4 46l5-22q3-10 13-10Z" />
      <path d="M21 22v15M14 30h14" strokeWidth="5" strokeLinecap="round" />
      {[
        [43, 24],
        [49, 30],
        [37, 30],
        [43, 36],
      ].map(([x, y]) => (
        <circle key={x + "-" + y} cx={x} cy={y} r={1.8} fill="currentColor" />
      ))}
    </svg>
  );
}
function Bars() {
  return (
    <svg
      viewBox="0 0 64 64"
      aria-hidden="true"
      strokeWidth="3"
      stroke="currentColor"
    >
      {[22, 35, 51].map((h, i) => (
        <rect key={h} x={5 + i * 18} width={18} y={57 - h} height={h} rx={4} />
      ))}
    </svg>
  );
}
const icons = [Folder, Pad, Bars];
function Desktop({
  step,
  set,
  game,
}: {
  step: number;
  set: (n: number) => void;
  game: Game;
}) {
  const [large, L] = useState(false),
    [fold, F] = useState(false);
  const { plan, rounds } = sample[game];
  const isCS = game === "cs2";
  const suffix = isCS ? "%" : "";
  const description = isCS
    ? "Доля раундов с первой смертью"
    : "Смертей за 10 минут";
  const list = rounds.slice(step === 2 ? 5 : 0, step === 2 ? 10 : 5);
  const max = Math.max(...rounds.map((r) => r.value));
  const select = (index: number) => {
    set(index);
    F(false);
  };
  return (
    <section id="cycle">
      <div className={"desktop wrap " + (large ? "large" : "")}>
        <h2>
          Ещё <br />
          матч?
        </h2>
        <div className="shortcuts">
          {icons.map((Icon, i) => (
            <button
              key={i}
              onClick={() => select(i)}
              aria-pressed={!fold && step === i}
            >
              <Icon />
              <ArrowUpRight />
              <span>{steps[i]}</span>
            </button>
          ))}
        </div>
        <div className="dialog">
          <div className="titlebar">
            <Sparkle fill="currentColor" />
            <b>ITER — {steps[step]}</b>
            <button
              aria-label={fold ? "Развернуть" : "Свернуть"}
              onClick={() => F(!fold)}
            >
              {fold ? <Plus /> : <Minus />}
            </button>
            <button
              aria-label={large ? "Обычный размер" : "Увеличить"}
              onClick={() => {
                L(!large);
                F(false);
              }}
            >
              {large ? <Minimize /> : <Maximize />}
            </button>
          </div>
          {!fold && (
            <div className="window-body" key={step}>
              <div className="example">
                <strong>
                  {step === 2 ? "Следующие" : "Последние"} 5 матчей
                </strong>
                <small>
                  ДЕМО / {isCS ? "CS2" : "DOTA 2"} / {plan.key}
                </small>
                {list.map((r, i) => (
                  <div className="result" key={i}>
                    <b>{r.title}</b>
                    <span className={r.win ? "victory" : ""}>
                      {r.win ? "Победа" : "Поражение"}
                    </span>
                    <div>
                      <i style={{ width: (100 * r.value) / max + "%" }} />
                    </div>
                    {r.value}
                    {suffix}
                  </div>
                ))}
              </div>
              <div className="explain" aria-live="polite">
                <strong>
                  {["Что изменилось?", "Цель на пять игр", plan.status][step]}
                </strong>
                <p>{description}</p>
                <b>
                  {step === 0 ? plan.before : plan.now}
                  {suffix} → {[plan.now, plan.target, plan.result][step]}
                  {suffix}
                </b>
                <p>
                  {step === 0
                    ? "Показатель вырос по сравнению с предыдущей пятёркой. Посмотрим, что можно попробовать."
                    : step === 1
                      ? plan.exercise
                      : "Цель достигнута, командный вклад сохранился. Попробуй удержать результат ещё пять матчей."}
                </p>
                <div>
                  {step > 0 && (
                    <button aria-label="Назад" onClick={() => select(step - 1)}>
                      <ArrowLeft />
                    </button>
                  )}
                  {step < 2 ? (
                    <button
                      className="btn black"
                      onClick={() => select(step + 1)}
                    >
                      {step === 0 ? "К тренировке" : "Проверить итог"}
                      <ArrowRight />
                    </button>
                  ) : (
                    <a className="btn black" href={"#/demo/" + game}>
                      Открыть демо <ArrowRight />
                    </a>
                  )}
                </div>
              </div>
            </div>
          )}
          <img
            loading="lazy"
            src="./pointer.webp"
            width="220"
            height="220"
            alt=""
          />
        </div>
      </div>
    </section>
  );
}
export function Landing({ route }: { route: string }) {
  const [step, S] = useState(0),
    [game, G] = useState<Game>("cs2"),
    [axis, A] = useState(0);
  useEffect(() => {
    const id = route.startsWith("step") ? "cycle" : route;
    if (id === "cycle")
      S(/^step[0-2]$/.test(route) ? Number(route.slice(4)) : 0);
    document.getElementById(id)?.scrollIntoView();
  }, [route]);
  const { dna } = sample[game];
  const axisData = dna[axis];
  return (
    <>
      <Hero />
      <Desktop key={route} step={step} set={S} game={game} />
      <section className="identity" id="dna">
        <div className="wrap">
          <div>
            <h2>
              Player <br />
              DNA <Sparkle fill="currentColor" size=".7em" />
            </h2>
            <p>
              Твой игровой отпечаток. Сравни две серии по пять матчей и
              посмотри, что изменилось.
            </p>
            <a href={"#/demo/" + game} className="btn">
              Смотреть демо <ArrowUpRight />
            </a>
          </div>
          <div id="games" className="badge">
            <div className="badge-top">
              <Logo />
              <Switch
                game={game}
                set={(g) => {
                  G(g);
                  A(0);
                }}
              />
            </div>
            <div className="badge-main">
              <Print
                active={axis}
                values={dna.map((x) =>
                  Math.min(
                    1,
                    Math.max(
                      0.05,
                      0.5 + (x.now - x.median) / (2 * Math.max(1, x.median)),
                    ),
                  ),
                )}
                pick={A}
              />
              <div>
                <small>ПРОФИЛЬ / ДЕМО</small>
                <h3>{game === "cs2" ? "Counter-Strike 2" : "Dota 2"}</h3>
                <div className="score-list">
                  {dna.map(({ key, now }, i) => (
                    <button
                      key={key}
                      aria-pressed={i === axis}
                      onClick={() => A(i)}
                    >
                      {key}
                      <b>{now}</b>
                    </button>
                  ))}
                </div>
                <p aria-live="polite">
                  {axisData.key} за две серии · {axisData.before} →{" "}
                  {axisData.now}
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>
      <section className="coach">
        <div className="wrap">
          <div className="pitch">
            <h2>ИИ-тренер</h2>
            <p>
              Разбирает матчи и предлагает упражнения. В демо работают
              рекомендации по правилам.
            </p>
            <a className="btn black" href={"#/demo/" + game + "/coach"}>
              Задать вопрос <ArrowUpRight />
            </a>
          </div>
          <div className="exchange" aria-label="Пример диалога">
            <div>Опять команда виновата?</div>
            <div>
              По цифрам не скажешь.{" "}
              {game === "cs2"
                ? "Ты выбывал первым в " +
                  sample.cs2.plan.now +
                  "% раундов. Попробуй заранее договориться о размене."
                : "За 10 минут у тебя в среднем " +
                  sample.dota.plan.now +
                  " смерти. Перед сменой линии проверь, где союзники."}
            </div>
          </div>
          <img
            src="./player.webp"
            loading="lazy"
            width="640"
            height="720"
            alt=""
          />
        </div>
      </section>
      <section id="faq" className="wrap">
        <h2>FAQ</h2>
        <div>
          {[
            [
              "Как подключить свой аккаунт?",
              "Создай профиль ITER. Загрузи запись CS2 и выбери себя в списке игроков или укажи публичный ID Dota 2. Пароль Steam не нужен.",
            ],
            [
              "Какие игры поддерживаются?",
              "Counter-Strike 2 через коды матчей Steam. Для разбора нужна доступная запись и сервер с поддержкой реплеев. Dota 2 через OpenDota. Статистика игр хранится отдельно.",
            ],
            [
              "Как формируются тренировки?",
              "Сравниваем два периода по 3–5 матчей. Если отклонение повторяется, предлагаем упражнение. При короткой истории цель можно выбрать вручную.",
            ],
            [
              "Это бесплатно?",
              "Да. В демо доступны обе игры, разбор и тренировки. Данные в демо учебные.",
            ],
          ].map(([q, a]) => (
            <details key={q}>
              <summary>
                {q}
                <Plus />
              </summary>
              <p>{a}</p>
            </details>
          ))}
        </div>
      </section>
      <footer className="wrap">
        <a href="#/signup">
          <h2>
            Начать развитие <ArrowUpRight size="1em" />
          </h2>
        </a>
        <Logo />
      </footer>
    </>
  );
}
