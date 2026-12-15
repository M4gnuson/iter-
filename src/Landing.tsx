import { useEffect, useState } from "react";
import { ArrowRight, ArrowUpRight, Plus } from "lucide-react";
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
const steps = [
  [
    "Анализ",
    "Сотый матч сам по себе ничему не учит. ITER сравнит последние игры с предыдущими и покажет, что повторяется.",
  ],
  [
    "Тренировка",
    "Одна цель на пять следующих матчей. Например, реже выбывать первым, сохраняя вклад в командную игру.",
  ],
  [
    "Прогресс",
    "Загрузи новые матчи. ITER проверит результат, покажет динамику и предложит закрепить навык или изменить подход.",
  ],
];
export function Landing({ route }: { route: string }) {
  const [step, S] = useState(0),
    [game, G] = useState<Game>("cs2"),
    [axis, A] = useState(0);
  useEffect(() => {
    const id = route.startsWith("step") ? "cycle" : route;
    if (id === "cycle") S(Number(route.slice(4)) || 0);
    document.getElementById(id)?.scrollIntoView();
  }, [route]);
  const fields =
    game === "cs2"
      ? ["ADR", "KAST", "Первые дуэли", "Выживаемость"]
      : ["Опыт / мин", "Золото / мин", "Участие в убийствах", "Урон / мин"];
  const scores =
    game === "cs2"
      ? ["81 → 92", "68% → 71%", "53% → 46%", "37% → 42%"]
      : ["530 → 583", "511 → 492", "61% → 65%", "520 → 650"];
  return (
    <>
      <Hero />
      <section id="cycle">
        <div className="wrap">
          <h2>Ещё матч?</h2>
          <div>
            {steps.map(([name, desc], i) => (
              <button
                id={"step" + i}
                key={i}
                onClick={() => S(i)}
                aria-pressed={step === i}
              >
                <span>0{i + 1}</span>
                {name}
                <ArrowRight />
                {step === i && <p>{desc}</p>}
              </button>
            ))}
          </div>
        </div>
      </section>
      <section className="wrap dna" id="dna">
        <div>
          <h2>
            Player <br />
            DNA
          </h2>
          <p>
            Твой игровой отпечаток. Сравнивай себя с собой, даже когда цифры в
            таблице почти не меняются.
          </p>
          <a href={"#/demo/" + game} className="btn black">
            Смотреть демо <ArrowUpRight />
          </a>
        </div>
        <Print
          active={axis}
          values={
            game === "cs2" ? [0.72, 0.59, 0.22, 0.85] : [0.86, 0.27, 0.54, 0.97]
          }
          pick={A}
        />
        <div id="games">
          <Switch game={game} set={G} />
          <small>
            ПРИМЕР / {game === "cs2" ? "Counter-Strike 2" : "Dota 2"}
          </small>
          {fields.map((f, i) => (
            <button key={i} aria-pressed={i === axis} onClick={() => A(i)}>
              {f}
              <strong>{scores[i]}</strong>
            </button>
          ))}
        </div>
      </section>
      <section className="coach">
        <div className="wrap">
          <h2>ИИ-тренер</h2>
          <p>
            Разберёт матч и подскажет, что попробовать в следующем. Без ключа
            модели работают рекомендации по правилам.
          </p>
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
              "Counter-Strike 2 через .dem, .dem.gz, .dem.bz2 и JSON из CLI. Dota 2 через OpenDota. Статистика игр хранится отдельно.",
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
