import { ArrowDown, ArrowUpRight, Play, Menu, Sun, Moon } from "lucide-react";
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
  const [light, setLight] = useState(localStorage.iterLight === "yes");
  const [menu, toggle] = useState(false);
  return (
    <div className={light ? "cover" : "cover night"}>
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
          <div className="login-actions">
            <button
              className="theme"
              aria-label={light ? "Тёмный фон" : "Светлый фон"}
              onClick={() => {
                localStorage.iterLight = light ? "no" : "yes";
                setLight(!light);
              }}
            >
              {light ? <Moon /> : <Sun />}
            </button>
            <a className="btn black" href="#/login">
              Войти <ArrowUpRight />
            </a>
          </div>
          <button
            aria-expanded={menu}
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
              <span>расти</span>
              <b>.</b>
            </h1>
            <p>
              ITER превращает твои матчи в персональную программу развития для
              CS2 и Dota 2.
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
            onPointerLeave={(e) =>
              e.currentTarget.style.removeProperty("--tilt")
            }
          >
            <img
              src="./key.webp"
              alt="Механическая клавиша ITER в разборе"
              fetchPriority="high"
            />
            <svg viewBox="0 0 600 600">
              {["АНАЛИЗ", "ТРЕНИРОВКА", "ПРОГРЕСС"].map((v, i) => {
                const [x, y, a, b, c] = [
                  [450, 96, 330, 141, 403],
                  [450, 307, 300, 322, 421],
                  [450, 479, 306, 492, 410],
                ][i];
                return (
                  <a key={v} href={"#step" + i}>
                    <path
                      d={`M${x},${y}H${c}L${c + y - b},${b}H${a}`}
                      strokeDasharray="6 4"
                    />
                    <path d={`M${a - 8} ${b}h16m-8 -8v16`} />

                    <text x={x + 7} y={y + 5} textAnchor="start">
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
    </div>
  );
}
