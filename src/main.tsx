import { Theme } from "./Theme";

import { Pages } from "./Pages";
import { SteamButton } from "./Connections";
import "@fontsource-variable/manrope";
import "@fontsource-variable/golos-text";
import "./style.css";
import "./app.css";
import "./connect.css";
import "./refine.css";
import "./obsidian.css";
import { createRoot } from "react-dom/client";
import { lazy, Suspense, useState, useEffect } from "react";
import { Landing } from "./Landing";
import { Logo } from "./Hero";
import { api } from "./api";
const Workspace = lazy(() => import("./Workspace"));
function Auth({ mode }: { mode: string }) {
  const demo = mode === "demo",
    register = mode === "signup";
  const [busy, B] = useState(false),
    [error, E] = useState(
      location.hash.startsWith("#/login/steam/")
        ? location.hash.endsWith("409")
          ? "Конфликт аккаунтов. Проверь привязки и ID ранее импортированных игр."
          : location.hash.endsWith("503")
            ? "Steam временно недоступен."
            : "Вход отменён или подтверждение устарело. Повтори вход."
        : "",
    );
  async function enter(data?: FormData) {
    B(true);
    E("");
    try {
      const auth = await api(mode, data ? Object.fromEntries(data) : {});
      if (auth.token) sessionStorage.iter = auth.token;
      else sessionStorage.removeItem("iter");
      location.hash =
        "#/app/" +
        (location.hash.split("/")[2] === "dota" ? "dota" : "cs2") +
        (demo && location.hash.endsWith("/coach") ? "/coach" : "/overview");
    } catch (e) {
      E(String(e));
      B(false);
    }
  }
  useEffect(() => {
    if (demo) void enter();
  }, []);
  return (
    <div className="signin">
      <div className="auth wrap">
        <Logo />
        <Theme />
        <form
          onSubmit={(e) => {
            e.preventDefault();
            enter(new FormData(e.currentTarget));
          }}
        >
          <h2>
            {demo ? "Демо" : register ? "Регистрация" : "Вход в ITER"}
            <em>.</em>
          </h2>
          {!demo && (
            <>
              <SteamButton />
              <small className="or">или</small>
            </>
          )}
          {!demo && (
            <>
              <label>
                Логин
                <input
                  name="name"
                  required
                  pattern="[a-zA-Z0-9_@.\-]{3,48}"
                  placeholder="От 3 символов, латиница"
                  autoComplete="username"
                />
              </label>
              <label>
                Пароль
                <input
                  name="password"
                  type="password"
                  autoComplete={register ? "new-password" : "current-password"}
                  required
                  minLength={10}
                  maxLength={128}
                  placeholder="Не меньше 10 символов"
                />
              </label>
            </>
          )}
          {error && <p role="alert">{error}</p>}
          <button className="btn hot" disabled={busy}>
            {busy
              ? "Загружаем…"
              : demo
                ? "Повторить"
                : register
                  ? "Создать аккаунт"
                  : "Войти"}
          </button>
          <a href={register ? "#/login" : "#/signup"}>
            {register ? "Уже есть аккаунт? Войти" : "Создать аккаунт"}
          </a>
        </form>
        {!demo && <img src="./key.webp" className="auth-key" alt="" />}
      </div>
    </div>
  );
}
function App() {
  useEffect(() => {
    const visibility = () =>
      document.documentElement.toggleAttribute(
        "data-inactive",
        document.hidden,
      );
    visibility();
    document.addEventListener("visibilitychange", visibility);
    return () => document.removeEventListener("visibilitychange", visibility);
  }, []);

  const [route, R] = useState(location.hash.slice(1));
  useEffect(() => {
    window.onhashchange = () => {
      const r = location.hash.slice(1);
      R(r);
      if (r.startsWith("/")) window.scrollTo({ top: 0, behavior: "instant" });
    };
  }, []);
  if (import.meta.env.VITE_LANDING_ONLY === "1") return <Pages route={route} />;
  const [, mode, game, page, id] = route.split("/");
  if (["login", "signup", "demo"].includes(mode))
    return <Auth key={mode} mode={mode} />;
  if (mode === "app")
    return (
      <Suspense fallback={<div className="skeleton" />}>
        <Workspace
          key={game}
          game={game === "dota" ? "dota" : "cs2"}
          page={page || "overview"}
          id={id}
        />
      </Suspense>
    );
  return <Landing route={route} />;
}
createRoot(document.getElementById("root")!).render(<App />);
