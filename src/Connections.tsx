import { useEffect, useRef, useState } from "react";
import {
  ChevronDown,
  Link2,
  RefreshCw,
  ArrowUpRight,
  Crosshair,
  Diamond,
  ShieldCheck,
} from "lucide-react";
import { api, call, type Game } from "./api";
type GameData = {
  count: number;
  account: null | {
    uid: string;
    name: string;
    synced?: number;
    paused?: boolean;
  };
};
type Info = {
  steam: null | {
    uid: string;
    dota: string;
    avatar: string | null;
    name: string;
    configured: boolean;
    checked: number;
    found: number;
  };
  games: Record<Game, GameData>;
  local: boolean;
  sessions: { ref: string; current: boolean; expires: number }[];
};
function stamp(t?: number) {
  return t
    ? new Date(t * 1000).toLocaleString("ru", {
        dateStyle: "short",
        timeStyle: "short",
      })
    : "—";
}
export function SteamButton({ link = false }: { link?: boolean }) {
  const [message, set] = useState("");
  return (
    <>
      <button
        type="button"
        className="btn steam"
        disabled={message === "Открываем Steam…"}
        onClick={async () => {
          set("Открываем Steam…");
          try {
            const { url } = await api(
              "steam/start?purpose=" + (link ? "link" : "login"),
              {},
            );
            sessionStorage.removeItem("iter");
            location.assign(url);
          } catch (e) {
            set(String(e));
          }
        }}
      >
        <Link2 />
        {link ? "Привязать Steam" : "Войти через Steam"}
        <ArrowUpRight />
      </button>
      {message && <small role="status">{message}</small>}
    </>
  );
}
export function Connections({
  demo,
  manage,
  welcome,
  reload,
}: {
  demo: boolean;
  manage: boolean;
  welcome: boolean;
  reload: () => Promise<void>;
}) {
  const [data, D] = useState<Info>(),
    [error, E] = useState(""),
    [status, S] = useState(""),
    [busy, B] = useState(false),
    [limit, L] = useState(60),
    [model, M] = useState<{
      status: string;
      provider: string;
      model: string;
    }>();
  const [ticket, T] = useState("");
  const cancel = useRef<AbortController | null>(null);
  async function run(fn: () => Promise<void>) {
    E("");
    S("");
    B(true);
    try {
      await fn();
      if (location.hash.startsWith("#/app")) {
        D(await api("connections"));
        await reload();
      }
    } catch (e) {
      if (e instanceof Error && e.name === "AbortError") {
        S("Остановлено. Уже сохранённые страницы останутся в истории.");
        D(await api("connections"));
        await reload();
      } else E(String(e));
    } finally {
      B(false);
      cancel.current = null;
    }
  }
  useEffect(() => {
    if (!demo)
      api("connections")
        .then((d: Info) => {
          D(d);
          if (
            welcome &&
            d.steam &&
            d.games.dota.account &&
            !d.games.dota.account.paused
          ) {
            void run(() => sync(false));
          }
        })
        .catch((e) => E(String(e)));
    return () => cancel.current?.abort();
  }, []);
  async function sync(initial: boolean) {
    const ctrl = new AbortController();
    cancel.current = ctrl;
    let offset = 0,
      added = 0;
    do {
      S(
        "OpenDota · загружено " +
          offset +
          " из " +
          (initial ? limit : 500) +
          " максимум",
      );
      const page = await (
        await call("connections/dota", { offset, initial }, ctrl.signal)
      ).json();
      added += page.added;
      offset += 20;
      if (!page.more) break;
    } while (offset < (initial ? limit : 500));
    S("Dota 2 · добавлено матчей — " + added);
  }
  async function scan(form?: FormData) {
    S("Проверяем коды в Steam…");
    const r = await api(
      "connections/cs2",
      form ? Object.fromEntries(form) : undefined,
      "POST",
    );
    S(
      r.added
        ? "Обнаружено матчей — " +
            r.added +
            ". Для анализа загрузи DEM или JSON."
        : "Новых кодов нет",
    );
  }
  const feedback = (
    <div aria-live="polite">
      {error && <p role="alert">{error}</p>}
      {status && <p>{status}</p>}
      {busy && cancel.current && (
        <button className="btn" onClick={() => cancel.current?.abort()}>
          Остановить
        </button>
      )}
    </div>
  );
  if (demo)
    return manage ? null : (
      <div className="stack">
        <p>
          В демо используются учебные матчи. Для подключения Steam и импорта
          нужен свой профиль.
        </p>
        <a className="btn black" href="#/signup">
          Создать аккаунт
        </a>
      </div>
    );
  if (!data) return error ? feedback : <div className="skeleton" />;
  const steam = data.steam;
  if (manage)
    return (
      <div className="stack safety">
        <h3>
          <ShieldCheck /> Доступ и сессии
        </h3>
        {data.sessions.map((t) => (
          <div key={t.ref} className="row">
            <span>
              {t.current ? "Этот браузер" : "Другой вход"} · до{" "}
              {stamp(t.expires)}
            </span>
            {!t.current && (
              <button
                disabled={busy}
                onClick={() =>
                  run(async () => {
                    await api("sessions/revoke?ref=" + t.ref, {});
                    S("Сессия закрыта");
                  })
                }
              >
                Завершить
              </button>
            )}
          </div>
        ))}
        {!data.local ? (
          <form
            className="stack"
            onSubmit={(e) => {
              e.preventDefault();
              const body = Object.fromEntries(new FormData(e.currentTarget));
              run(async () => {
                await api("local", body);
                S("Локальный вход подключён");
              });
            }}
          >
            <p>
              Задай логин и пароль ITER в первые 10 минут после входа через
              Steam, чтобы можно было отвязать Steam или удалить профиль.
            </p>
            <input
              required
              name="name"
              aria-label="Новый логин"
              placeholder="Логин ITER"
              minLength={3}
            />
            <input
              required
              name="password"
              autoComplete="new-password"
              type="password"
              aria-label="Новый пароль"
              placeholder="Пароль ITER · от 10 символов"
              minLength={10}
            />
            <button disabled={busy} className="btn black">
              Сохранить вход
            </button>
          </form>
        ) : (
          <details>
            <summary>Управление аккаунтом</summary>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                const form = e.currentTarget,
                  action = (
                    e.nativeEvent as SubmitEvent
                  ).submitter?.getAttribute("value");
                if (
                  !confirm(
                    action === "delete"
                      ? "Удалить аккаунт ITER, матчи, тренировки и диалоги навсегда?"
                      : "Отвязать Steam и удалить коды? Импортированные матчи останутся.",
                  )
                )
                  return;
                const body = Object.fromEntries(new FormData(form));
                form.reset();
                run(async () => {
                  const r = await api("account/" + action, body);
                  if (action === "delete") {
                    sessionStorage.clear();
                    location.hash = "#/";
                  } else {
                    if (r.token) sessionStorage.iter = r.token;
                    S("Steam отвязан");
                  }
                });
              }}
            >
              <input
                required
                name="password"
                aria-label="Пароль ITER"
                placeholder="Подтверди паролем ITER"
                type="password"
                autoComplete="current-password"
              />
              {steam && (
                <button disabled={busy} className="btn" value="unlink">
                  Отвязать Steam
                </button>
              )}{" "}
              <button disabled={busy} className="btn hot" value="delete">
                Удалить аккаунт
              </button>
            </form>
          </details>
        )}
        {feedback}
        {steam && (
          <>
            <h3>ITER Connect</h3>
            <p>
              Разреши загрузку одного JSON за 10 минут. Участник определяется по
              твоему SteamID. Никому не передавай код.
            </p>
            <button
              className="btn"
              disabled={busy}
              onClick={() =>
                run(async () => T((await api("connect/token", {})).ticket))
              }
            >
              Получить одноразовый код
            </button>
            {ticket && (
              <input
                aria-label="Одноразовый код"
                readOnly
                value={ticket}
                onFocus={(e) => e.target.select()}
              />
            )}
          </>
        )}
        <h3>Диагностика тренера</h3>
        <button
          className="btn"
          disabled={busy}
          onClick={() => run(async () => M(await api("model")))}
        >
          Проверить API
        </button>
        {model && (
          <p>
            {model.provider} · {model.model}
            <br />
            {model.status}
            <br />
            До 12 запросов в минуту. Лимиты провайдера могут быть ниже.
          </p>
        )}
      </div>
    );
  return (
    <section className="hub">
      <div className="chain">
        <img className="chain-art" src="./links.webp" alt="" />
        <div>
          <b>
            <Link2 /> Steam
          </b>
          <h2>{steam?.name || "Игры на связи"}</h2>
          {steam ? (
            <>
              <p>SteamID64 · {steam.uid}</p>
              <a href="#/app/cs2/settings">Управление аккаунтом ↗</a>
            </>
          ) : (
            <SteamButton link />
          )}
        </div>
        {steam?.avatar && (
          <img
            className="avatar"
            alt="Аватар Steam"
            referrerPolicy="no-referrer"
            src={steam.avatar}
          />
        )}
      </div>
      {welcome && steam && (
        <div className="welcome">
          <h3>С чего начнём?</h3>
          <p>
            Выбери игру ниже или начни с обеих. Загрузим историю Dota 2 и
            откроем настройку кодов CS2.
          </p>
          <button
            disabled={busy}
            className="btn black"
            onClick={() => {
              document
                .querySelector("details.discipline")
                ?.setAttribute("open", "");
              run(() => sync(!data.games.dota.count));
            }}
          >
            Обе игры
          </button>
        </div>
      )}
      {feedback}
      {(["cs2", "dota"] as Game[]).map((g) => {
        const cs = g === "cs2",
          { account: a, count } = data.games[g],
          connected = !!steam && (cs ? steam.configured : !!a && !a.paused);
        return (
          <details key={g} className="discipline">
            <summary>
              <span className="tile">{cs ? <Crosshair /> : <Diamond />}</span>
              <strong>{cs ? "Counter-Strike 2" : "Dota 2"}</strong>
              <span className={connected ? "active" : ""}>
                {connected
                  ? "Подключено"
                  : a?.paused
                    ? "Отключено"
                    : a
                      ? "Ручной импорт"
                      : "Нет подключения"}
                <small>
                  Матчей · {count}　 Обновлено ·{" "}
                  {stamp((cs && steam?.checked) || a?.synced)}
                </small>
              </span>
              <ChevronDown />
            </summary>
            <div className="stack">
              {!steam ? (
                <p>
                  Для синхронизации привяжи Steam. Ручной импорт доступен сразу.
                </p>
              ) : cs ? (
                <>
                  <p>
                    Steam сообщает коды матчей. Для анализа понадобится запись.
                    Обнаружено по кодам — {steam.found}.
                  </p>
                  {connected ? (
                    <button
                      className="btn black"
                      disabled={busy}
                      onClick={() => run(() => scan())}
                    >
                      <RefreshCw /> Проверить новые коды
                    </button>
                  ) : (
                    <form
                      className="stack"
                      onSubmit={(e) => {
                        e.preventDefault();
                        const f = new FormData(e.currentTarget);
                        e.currentTarget.reset();
                        run(() => scan(f));
                      }}
                    >
                      <p>
                        1.{" "}
                        <a
                          href="https://help.steampowered.com/en/wizard/HelpWithGameIssue/?appid=730&issueid=128"
                          target="_blank"
                          rel="noreferrer"
                        >
                          Открой Steam ↗
                        </a>{" "}
                        и разреши чтение истории матчей.
                      </p>
                      <label>
                        2. Game Authentication Code
                        <input
                          type="password"
                          autoComplete="off"
                          name="auth"
                          required
                          minLength={8}
                          placeholder="Код доступа к истории, не Steam Guard"
                        />
                      </label>
                      <label>
                        3. Последний Match Sharing Code
                        <input
                          type="password"
                          autoComplete="off"
                          name="code"
                          required
                          placeholder="CSGO-xxxxx-xxxxx-xxxxx-xxxxx-xxxxx"
                        />
                      </label>
                      <button className="btn black" disabled={busy}>
                        Проверить и подключить
                      </button>
                    </form>
                  )}
                </>
              ) : (
                <>
                  <p>
                    OpenDota · ID {steam.dota}. В Dota 2 открой настройки,
                    перейди в раздел «Социальные функции» и включи общедоступную
                    историю матчей. Детали можно запросить из отчёта.
                  </p>
                  <label>
                    Глубина импорта　
                    <select value={limit} onChange={(e) => L(+e.target.value)}>
                      {[20, 60, 100, 200, 500].map((n) => (
                        <option key={n}>{n}</option>
                      ))}
                    </select>
                  </label>
                  <div>
                    {connected && (
                      <button
                        className="btn black"
                        disabled={busy}
                        onClick={() => run(() => sync(false))}
                      >
                        <RefreshCw /> Обновить
                      </button>
                    )}{" "}
                    <button
                      className="btn"
                      disabled={busy}
                      onClick={() => run(() => sync(true))}
                    >
                      Загрузить историю
                    </button>
                  </div>
                </>
              )}
              <div className="hub-links">
                <a href={"#/app/" + g + "/upload"}>Ручной импорт ↗</a>
                {count > 0 && <a href={"#/app/" + g + "/profile"}>Профиль ↗</a>}
                {connected && (
                  <button
                    disabled={busy}
                    onClick={() =>
                      confirm(
                        "Отключить синхронизацию? Коды этой игры будут удалены, матчи сохранятся.",
                      ) &&
                      run(async () => {
                        await api("connections/" + g + "/stop", {});
                        S("Отключено");
                      })
                    }
                  >
                    Отключить
                  </button>
                )}
              </div>
            </div>
          </details>
        );
      })}
      <small>
        История хранится отдельно для каждой игры. Отвязать Steam можно в{" "}
        <a href="#/app/cs2/settings">настройках ↗</a>
      </small>
    </section>
  );
}
