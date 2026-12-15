import "@fontsource-variable/manrope";
import "@fontsource-variable/golos-text";
import "./style.css";
import "./app.css";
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
    [error, E] = useState("");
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
    <div className="auth wrap">
      <Logo />
      <form
        onSubmit={(e) => {
          e.preventDefault();
          enter(new FormData(e.currentTarget));
        }}
      >
        <h2>{demo ? "Демо" : register ? "Регистрация" : "Вход"}</h2>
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
    </div>
  );
}
function App() {
  const [route, R] = useState(location.hash.slice(1));
  useEffect(() => {
    window.onhashchange = () => {
      const r = location.hash.slice(1);
      R(r);
      if (r.startsWith("/")) window.scrollTo({ top: 0, behavior: "instant" });
    };
  }, []);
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
