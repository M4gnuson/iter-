import { projectReplay } from "./projectReplay";
import { useState, useEffect } from "react";
import { ArrowUpRight } from "lucide-react";
import { api, send, type State, type Game } from "./api";
type Props = { game: Game; s: State; reload: () => Promise<void> };
export function Import({ game, s, reload }: Props) {
  const [played, setPlayed] = useState(""),
    [report, setReport] = useState("");
  const [msg, M] = useState(""),
    [busy, B] = useState(false),
    [job, J] = useState(""),
    [players, P] = useState<Record<string, string>>({});
  async function run(task: () => Promise<void>) {
    setReport("");
    B(true);
    M("Запрос отправлен…");
    try {
      await task();
    } catch (e) {
      M(String(e));
    } finally {
      B(false);
    }
  }
  const [reading, setReading] = useState<AbortController>();
  useEffect(() => () => reading?.abort(), [reading]);
  function upload(file?: File) {
    if (!file || busy) return;
    if (file.size === 0) return M("Файл пуст. Выбери другую запись.");
    if (!/\.(dem(\.gz)?|json|dem\.bz2)$/i.test(file.name))
      return M("Проверь формат файла");
    run(async () => {
      P({});
      let payload = file;
      if (s.cli_only && !/\.json$/i.test(file.name)) {
        const ctrl = new AbortController();
        setReading(ctrl);
        try {
          payload = await projectReplay(file, M, ctrl.signal);
        } finally {
          setReading(undefined);
        }
      }
      const id = await send(payload, (x) => M("Загрузка · " + x + "%"));
      J(id);
      M("Разбираем реплей…");
      for (let i = 0; i < 175; i++) {
        const data = await api("jobs/" + id);
        if (data.status === "ready") {
          P(data.players);
          M("Выбери себя в матче");
          return;
        }
        if (data.status === "failed")
          throw Error(
            "Не удалось разобрать запись. Проверь файл CS2 или выбери другую запись.",
          );
        await new Promise((resolve) => setTimeout(resolve, 2000));
      }
      throw Error("Превышено время ожидания");
    });
  }
  async function finish(path: string) {
    const result = await api(path, {});
    await reload();
    setReport(result.mid || "");
    M("Готово. Матчей в профиле — " + result.count);
    P({});
  }
  return (
    <div className="stack">
      {s.account && (
        <p>
          {s.account.name} · {s.account.uid}
        </p>
      )}
      {s.demo ? (
        <>
          <p>
            Учебная сессия. Привязка реальных аккаунтов доступна после
            регистрации.
          </p>
          <button
            className="btn hot"
            disabled={busy}
            onClick={() => run(() => finish(game + "/next"))}
          >
            Добавить демо-матч
          </button>
          <a href="#/signup">
            Создать аккаунт <ArrowUpRight size="1em" />
          </a>
        </>
      ) : game === "cs2" ? (
        <>
          <label
            className="drop"
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              upload(e.dataTransfer.files[0]);
            }}
          >
            <img alt="" src="./mouse.webp" width="160" height="160" />
            <b>
              {s.cli_only
                ? "Открой реплей в браузере"
                : "Перетащи реплей или выбери файл"}
            </b>
            <span>
              {s.cli_only
                ? ".dem, .dem.gz или .dem.bz2 до 512 МиБ после распаковки · JSON до 4 МиБ"
                : ".dem, .dem.gz, .dem.bz2 до 512 МБ или JSON до 4 МБ"}
            </span>
            <span className="btn black">
              {busy ? "Обрабатываем…" : "Выбрать файл"}
            </span>
            <input
              aria-label="Выбрать файл"
              type="file"
              accept=".dem,.gz,.bz2,.json"
              disabled={busy}
              onChange={(e) => {
                upload(e.target.files?.[0]);
                e.target.value = "";
              }}
            />
          </label>
          {reading && (
            <button className="btn" onClick={() => reading.abort()}>
              Остановить разбор
            </button>
          )}
          {s.cli_only && (
            <p>
              Запись остаётся на устройстве. Сервер получит игровые события,
              имена и Steam ID участников. Для длинных матчей лучше использовать
              компьютер.
            </p>
          )}
          <a href="#/app/cs2/connections">Настроить поиск матчей Steam ↗</a>
          <p>
            Первый выбор закрепляет Steam ID за профилем. Дату игры можно
            уточнить в отчёте.
          </p>
        </>
      ) : (
        <form
          className="stack"
          onSubmit={(e) => {
            e.preventDefault();
            const uid = new FormData(e.currentTarget).get("uid");
            run(() => finish("dota/import?uid=" + uid));
          }}
        >
          <label>
            Steam ID64 или Dota Account ID
            <input
              required
              name="uid"
              defaultValue={s.account?.uid}
              readOnly={!!s.account}
              pattern="[0-9]{1,17}"
            />
          </label>
          <p>
            Открой историю матчей в Dota 2. OpenDota отдаёт до 20 последних игр.
            Первый ID закрепится за этим профилем.
          </p>
          <button disabled={busy} className="btn hot">
            {s.account ? "Обновить историю" : "Импортировать"}
          </button>
        </form>
      )}
      <p role="status">{msg}</p>
      {report && (
        <a href={"#/app/" + game + "/match/" + report} className="btn hot">
          Открыть разбор ↗
        </a>
      )}
      {!!Object.keys(players).length && (
        <label>
          Время начала матча · необязательно
          <input
            type="datetime-local"
            value={played}
            onChange={(e) => setPlayed(e.target.value)}
          />
          Без даты матч не попадёт в динамику и тренировки.
        </label>
      )}
      {Object.entries(players).map(([uid, name]) => (
        <button
          key={uid}
          className="row"
          disabled={busy || (!!s.account && s.account.uid !== uid)}
          onClick={() =>
            run(() =>
              finish(
                "jobs/" +
                  job +
                  "?uid=" +
                  uid +
                  (played
                    ? "&played_at=" + Math.floor(Date.parse(played) / 1000)
                    : ""),
              ),
            )
          }
        >
          {name} · {uid}
          <ArrowUpRight />
        </button>
      ))}
      {!!msg && !busy && (
        <a href={"#/app/" + game + "/matches"}>
          История матчей <ArrowUpRight size="1em" />
        </a>
      )}
    </div>
  );
}
