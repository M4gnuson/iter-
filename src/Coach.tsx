import { useEffect, useRef, useState } from "react";
import Markdown from "react-markdown";
import gfm from "remark-gfm";
import { Copy, ArrowUp, ArrowUpRight, Square } from "lucide-react";
import { type Game, type State, call } from "./api";
import { labels, measure } from "./Crystal";
type Entry = State["chat"][number];
type Props = {
  s: State;
  game: Game;
  mid?: string;
  reload: () => Promise<void>;
  choose: (key: string) => void;
};

function Reply({
  item,
  url,
  choose,
}: {
  item: Entry;
  url: string;
  choose: Props["choose"];
}) {
  const [copied, result] = useState("");
  const { proof: p, mid } = item;
  const instruction = p?.action;
  const prose =
    instruction && item.answer.endsWith(instruction)
      ? item.answer.slice(0, -instruction.length).trim()
      : item.answer;
  const diff = p?.before != null ? p.now - p.before : null;
  const scale = p ? Math.max(0.001, p.now, p.before || 0) : 1;
  const report = url + "match/" + mid;
  return (
    <div className="message">
      <b className="author">
        <img src="./star.webp" alt="" />
        Тренер{" "}
        <small>
          {item.mode === "ai"
            ? "Совет ИИ · расчёт ITER"
            : item.mode
              ? "По правилам"
              : ""}
        </small>
      </b>
      {p && <h2>{labels[p.key] || p.key}</h2>}
      <div className="prose">
        <Markdown
          skipHtml
          remarkPlugins={[gfm]}
          allowedElements={[
            "p",
            "ul",
            "ol",
            "li",
            "table",
            "thead",
            "tbody",
            "tr",
            "td",
            "th",
            "strong",
            "em",
            "blockquote",
            "h1",
            "h2",
            "h3",
            "h4",
            "br",
            "code",
            "a",
          ]}
          components={{
            h1: ({ children }) => <h3>{children}</h3>,
            a: ({ href, children }) =>
              href && [url + "dna", url + "training", report].includes(href) ? (
                <a href={href}>{children}</a>
              ) : (
                <>{children}</>
              ),
          }}
        >
          {prose}
        </Markdown>
      </div>
      {p && p.kind !== "window" && (
        <div className="coach-proof">
          <div>
            <small>
              {p.key} ·{" "}
              {p.kind === "match"
                ? "Матч и среднее за предыдущие игры (" + p.n + ")"
                : "Средние по сериям (" + p.n + " игр)"}
            </small>
            {[p.before, p.now].map((v, i) => (
              <div key={i}>
                <span>{i ? "Сейчас" : "Раньше"}</span>
                <i style={{ width: (100 * (v || 0)) / scale + "%" }} />
                <b>{measure(v)}</b>
              </div>
            ))}
          </div>
          <div>
            {diff != null ? (
              <>
                <strong
                  className={diff * p.sign >= 0 ? "positive" : "negative"}
                >
                  {diff > 0 ? "+" : ""}
                  {measure(diff)}
                </strong>
                <small>
                  Изменение {p.key}
                  {p.key.includes("%") ? " в п. п." : ""}
                </small>
              </>
            ) : (
              <small>Для сравнения мало данных</small>
            )}
          </div>
        </div>
      )}
      {p?.points?.length && (
        <details className="proof-links">
          <summary>Матчи в сравнении · {p.points.length}</summary>
          {p.points.map((x) => (
            <a key={x.mid} href={url + "match/" + x.mid}>
              #{x.mid.slice(0, 10)} · {p.key} {measure(x.value)} ↗
            </a>
          ))}
        </details>
      )}
      {p?.goal && (
        <p>
          <b>
            Цель · {p.key} {measure(p.goal.target)}
          </b>
          　Матчей на момент ответа {p.goal.count} из {p.goal.length}
        </p>
      )}
      {item.mode !== "ai" && instruction && !prose.includes(instruction) && (
        <p className="suggest">
          <b>Попробуй в игре. </b>
          {instruction}
        </p>
      )}
      <div className="answer-actions">
        {mid && <a href={report}>Отчёт #{mid.slice(0, 10)} ↗</a>}
        {mid && p?.round && (
          <a
            href={report}
            onClick={() => (sessionStorage.jump = mid + ":" + p.round)}
          >
            Максимум убийств · раунд {p.round} ↗
          </a>
        )}
        {p && (
          <>
            <a href={url + "dna"}>Player DNA ↗</a>
            <a href={url + "training"} onClick={() => choose(p.key)}>
              К тренировке ↗
            </a>
          </>
        )}
        <button
          onClick={async () => {
            try {
              await navigator.clipboard.writeText(
                item.answer +
                  (p?.action && !item.answer.includes(p.action)
                    ? "\n" + p.action
                    : ""),
              );
              result("Скопировано");
            } catch {
              result("Выдели текст вручную");
            }
          }}
        >
          <Copy size={16} /> {copied || "Копировать"}
        </button>
      </div>
    </div>
  );
}
export default function Coach({ s, game, mid, reload, choose }: Props) {
  const [share, setShare] = useState(false),
    [q, Q] = useState(""),
    [reply, R] = useState(""),
    [busy, B] = useState(false),
    [error, E] = useState("");
  const ctrl = useRef<AbortController | null>(null),
    area = useRef<HTMLTextAreaElement>(null),
    thread = useRef<HTMLDivElement>(null);
  const url = "#/app/" + game + "/",
    row = s.rows.find((x) => x.id === mid);
  const last = s.chat.at(-1),
    metric =
      game === "cs2" ? "ADR" : row?.role?.includes("support") ? "KP%" : "GPM";
  useEffect(() => () => ctrl.current?.abort(), []);
  useEffect(() => {
    const box = thread.current;
    if (box) {
      const newest = box.lastElementChild as HTMLElement | null;
      box.scrollTop = newest ? Math.max(0, newest.offsetTop - 20) : 0;
    }
  }, [last?.answer, reply, busy]);
  useEffect(() => {
    const a = area.current;
    if (a) {
      a.style.height = "auto";
      a.style.height = a.scrollHeight + "px";
    }
  }, [q]);
  async function ask() {
    if (!q.trim() || busy) return;
    const c = new AbortController();
    ctrl.current = c;
    B(true);
    E("");
    R("");
    setShare(false);
    try {
      const res = await call(
        game + "/coach",
        { q, mid: mid || "", include_note: share },
        c.signal,
      );
      const reader = res.body!.pipeThrough(new TextDecoderStream()).getReader();
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        R((x) => x + value);
      }
      await reload();
      Q("");
      R("");
    } catch (e) {
      E(c.signal.aborted ? "Ответ остановлен" : String(e));
    } finally {
      B(false);
    }
  }
  const prompts = [
    "Разбери " + (row === s.rows.at(-1) ? "последний" : "этот") + " матч",
    s.dna.some((x) => x.key === metric) ? "Как изменился " + metric + "?" : "",
    s.rows.length >= 5 ? "Сравни последние пять матчей" : "",
    s.errors.length ? "Найди главную проблему" : "Что улучшить?",
    s.dna.some((x) => x.before != null) ? "Сравни периоды" : "",
    Object.keys(s.drills).length ? "Подбери тренировку" : "",
    s.plans.some((x) => x.count >= (x.length ?? 5))
      ? "Оцени прошлую программу"
      : "",
  ].filter(Boolean);
  return (
    <section className="studio">
      <div className="coach-meta">
        <span>
          {s.ai
            ? "ИИ · вопрос, история и показатели передаются провайдеру"
            : "По правилам · без нейросети"}
        </span>
        {row && (
          <a href={url + "match/" + mid}>
            {row.title} · #{mid?.slice(0, 10)} <ArrowUpRight size={16} />
          </a>
        )}
      </div>
      <div
        ref={thread}
        className="thread"
        tabIndex={0}
        role="log"
        aria-label="История диалога"
      >
        {!last && !busy && (
          <div className="coach-welcome">
            <img src="./star.webp" alt="" />
            <h2>{row ? "Что разберём?" : "Начнём с матча"}</h2>
            <p>
              {row
                ? "Спроси про " +
                  metric +
                  " или выбери эпизод для разбора в отчёте."
                : "Добавь игру, чтобы получить персональный разбор."}
            </p>
            {!row && <a href={url + "upload"}>Добавить матч ↗</a>}
          </div>
        )}
        {s.chat.map((item, i) => (
          <div key={i + item.q}>
            <div className="question">{item.q}</div>
            <Reply item={item} url={url} choose={choose} />
          </div>
        ))}
        {busy && (
          <div>
            <div className="question">{q}</div>
            <div role="status" className="thinking">
              <img src="./star.webp" alt="" />
              <span>
                {reply
                  ? "Данные готовы. Проверяю рекомендацию…"
                  : "Сверяю с матчами…"}
              </span>
              {reply && (
                <div className="prose">
                  <Markdown
                    skipHtml
                    remarkPlugins={[gfm]}
                    components={{
                      a: ({ children }) => <>{children}</>,
                      img: () => null,
                    }}
                  >
                    {reply}
                  </Markdown>
                </div>
              )}
            </div>
          </div>
        )}
      </div>
      {error && (
        <div role="alert">
          {error} <button onClick={ask}>Повторить запрос ↗</button>
        </div>
      )}
      {row && (
        <>
          <div className="prompt-line">
            {prompts.map((t) => (
              <button
                key={t}
                disabled={busy}
                onClick={() => {
                  Q(t);
                  area.current?.focus();
                }}
              >
                {t}
              </button>
            ))}
          </div>
          {s.ai && mid && s.notes[mid] && (
            <label className="share">
              <input
                type="checkbox"
                checked={share}
                disabled={busy}
                onChange={(e) => setShare(e.target.checked)}
              />{" "}
              Приложить запись из журнала к этому вопросу. Ответ сохранится в
              чате.
            </label>
          )}
          <form
            className="composer"
            onSubmit={(e) => {
              e.preventDefault();
              ask();
            }}
          >
            <textarea
              ref={area}
              aria-label="Вопрос тренеру"
              rows={1}
              required
              maxLength={800}
              readOnly={busy}
              value={q}
              onChange={(e) => Q(e.target.value)}
              onKeyDown={(e) => {
                if (
                  e.key === "Enter" &&
                  !e.shiftKey &&
                  !e.nativeEvent.isComposing &&
                  !matchMedia("(pointer:coarse)").matches
                ) {
                  e.preventDefault();
                  ask();
                }
              }}
              placeholder={
                game === "cs2" ? "Как изменился ADR?" : "Что с моим GPM?"
              }
            />
            {busy ? (
              <button
                key="stop"
                type="button"
                aria-label="Остановить"
                onClick={() => ctrl.current?.abort()}
              >
                <Square fill="currentColor" />
              </button>
            ) : (
              <button key="send" disabled={!q.trim()}>
                <span>Отправить</span>
                <ArrowUp />
              </button>
            )}
          </form>
        </>
      )}
    </section>
  );
}
