import { ArrowDown, ArrowUpRight, Play, Menu } from "lucide-react";
import { useState } from "react";
export function Logo() {
  return (
    <a className="logo" href="#/" aria-label="ITER">
      <svg viewBox="0 0 100 30">
        <g transform="translate(12 1) skewX(-23)" fill="currentColor">
          <path d="M0 0h9v28H0zM11 0h25v7h-8v21h-9V7h-8zM38 0h23v7H47v4h12v6H47v4h14v7H38z" />
          <path
            fillRule="evenodd"
            d="M63 0h16Q90 0 90 9Q90 16 84 18L91 28H80L74 19H72V28H63ZM72 7V13H78Q81 13 81 10Q81 7 78 7Z"
          />
        </g>
      </svg>
      <img src="./mark.svg" alt="" />
    </a>
  );
}
export function Hero() {
  const [menu, toggle] = useState(false);
  return (
    <section className="hero wrap">
      <header>
        <Logo />
        <nav className={menu ? "open" : ""} onClick={() => toggle(false)}>
          {["Как работает", "Player DNA", "Игры", "FAQ"].map((l, i) => (
            <a key={l} href={"#" + ["cycle", "dna", "games", "faq"][i]}>
              {l}
            </a>
          ))}
        </nav>
        <a className="btn black" href="#/login">
          Войти <ArrowUpRight />
        </a>
        <button
          aria-label="Меню"
          className="menu"
          onClick={() => toggle(!menu)}
        >
          <Menu />
        </button>
      </header>
      <main>
        <div className="intro">
          <h1>
            играй<b>.</b>
            <br />
            ошибайся<b>.</b>
            <br />
            расти<b>.</b>
          </h1>
          <p>
            ITER превращает твои матчи в персональную программу развития для CS2
            и Dota 2.
          </p>
          <div className="actions">
            <a className="btn hot" href="#/signup">
              Начать развитие <ArrowUpRight />
            </a>
            <a className="btn" href="#/demo">
              <Play fill="currentColor" size={17} /> Смотреть демо
            </a>
          </div>
        </div>
        <div
          className="art"
          onPointerMove={(e) => {
            const r = e.currentTarget.getBoundingClientRect();
            e.currentTarget.style.setProperty(
              "--tilt",
              ((e.clientX - r.left) / r.width - 0.5) * 9 + "deg",
            );
          }}
          onPointerLeave={(e) => e.currentTarget.style.removeProperty("--tilt")}
        >
          <img
            src="./key.webp"
            alt="Механическая клавиша ITER в разборе"
            fetchPriority="high"
          />
          <svg viewBox="0 0 600 600">
            {["АНАЛИЗ", "ТРЕНИРОВКА", "ПРОГРЕСС"].map((v, i) => {
              const [x, y, a, b, c] = [
                [18, 86, 230, 145, 175],
                [592, 314, 324, 344, 415],
                [592, 536, 315, 481, 407],
              ][i];
              return (
                <a key={v} href={"#step" + i}>
                  <path d={`M${x},${y}H${c}L${a},${b}`} strokeDasharray="6 4" />
                  <path d={`M${x - 9} ${y}h18m-9 -9v18`} />
                  <circle cx={a} cy={b} r="5" stroke="white" />
                  <text
                    x={i ? x - 16 : x + 16}
                    y={y - 13}
                    textAnchor={i ? "end" : "start"}
                  >
                    0{i + 1} / {v}
                  </text>
                </a>
              );
            })}
          </svg>
        </div>
      </main>
      <div className="baseline">
        <a href="#cycle">
          <ArrowDown /> Листай вниз
        </a>
        Every game is an iteration.
      </div>
    </section>
  );
}
