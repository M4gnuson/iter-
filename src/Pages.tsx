import { useEffect, useState } from "react";
import { RefreshCw, X } from "lucide-react";
import { Landing } from "./Landing";

// GitHub Pages never receives credentials or session tokens.
function target() {
  const value = import.meta.env.VITE_APP_URL?.replace(/\/$/, "");
  try {
    const url = new URL(value);
    if (
      url.protocol === "https:" &&
      value === url.origin &&
      value !== location.origin
    )
      return value;
  } catch {
    /* Missing or invalid repository variable */
  }
  return "";
}

export function Pages({ route }: { route: string }) {
  const origin = target();
  const destination =
    /^\/(?:login|signup|demo(?:\/(?:cs2|dota)(?:\/coach)?)?)$/.test(route)
      ? route
      : route.startsWith("/app/")
        ? "/login"
        : "";
  const [status, setStatus] = useState<"checking" | "online" | "offline">(
    "checking",
  );
  const [retry, check] = useState(0);
  useEffect(() => {
    if (!destination) return;
    if (!origin) {
      setStatus("offline");
      return;
    }
    let current = true;
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 6500);
    setStatus("checking");
    fetch(origin + "/ready", {
      mode: "cors",
      credentials: "omit",
      cache: "no-store",
      redirect: "error",
      signal: controller.signal,
    })
      .then(async (r) => {
        if (!r.ok || (await r.json()).status !== "ready") throw Error();
        if (!current) return;
        setStatus("online");
        if (destination)
          location.replace(
            origin +
              "/?theme=" +
              document.documentElement.dataset.mode +
              "#" +
              destination,
          );
      })
      .catch(() => {
        if (current) setStatus("offline");
      })
      .finally(() => clearTimeout(timeout));
    return () => {
      current = false;
      controller.abort();
      clearTimeout(timeout);
    };
  }, [destination, retry, origin]);
  return (
    <>
      <Landing route={route} />
      {destination && (
        <div className="availability" role="status">
          <a href="#/" aria-label="Закрыть">
            <X />
          </a>
          {status === "offline" ? (
            <>
              <strong>Кабинет временно недоступен</strong>
              <p>
                {origin
                  ? "Сервер не отвечает. Попробуй позже или посмотри, как работает ITER."
                  : "Адрес сервера ещё не подключён. Пока можно изучить возможности ITER."}
              </p>
              {origin && (
                <button onClick={() => check((x) => x + 1)}>
                  <RefreshCw size={17} /> Проверить снова
                </button>
              )}
              <a href="#cycle">Как работает ITER ↓</a>
            </>
          ) : (
            <strong>Проверяем связь с сервером…</strong>
          )}
        </div>
      )}
    </>
  );
}
