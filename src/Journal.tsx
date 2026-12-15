import { useState } from "react";
import { NotebookPen, Trash2 } from "lucide-react";
import { api, type Game, type Note } from "./api";

const blank: Note = { success: "", challenge: "", focus: "", rating: null };
const prompts = {
  success: "Что получилось?",
  challenge: "Где было сложно?",
  focus: "Над чем работал?",
};
export function Journal({
  note,
  game,
  mid,
  reload,
}: {
  note?: Note;
  game: Game;
  mid: string;
  reload: () => Promise<void>;
}) {
  const [entry, E] = useState(note || blank),
    [status, T] = useState(""),
    [busy, B] = useState(false);
  const dirty = Object.keys(entry).some(
    (k) => entry[k as keyof Note] !== (note || blank)[k as keyof Note],
  );
  async function save(value: Note) {
    B(true);
    T("");
    try {
      await api(game + "/journal/" + mid, value);
      E(value);
      await reload();
      T(value === blank ? "Запись удалена" : "Сохранено");
    } catch (e) {
      T(String(e));
    } finally {
      B(false);
    }
  }
  return (
    <details className="journal">
      <summary>
        <NotebookPen />
        Журнал матча {note && "· 1 запись"}
      </summary>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (
            !entry.rating &&
            ![entry.focus, entry.challenge, entry.success].some((x) => x.trim())
          ) {
            T("Заполни хотя бы одно поле");
            return;
          }
          save(entry);
        }}
      >
        {(Object.keys(prompts) as (keyof typeof prompts)[]).map((k) => (
          <label key={k}>
            {prompts[k]}
            <textarea
              name={k}
              maxLength={600}
              disabled={busy}
              value={entry[k]}
              onChange={(e) => {
                T("");
                E({ ...entry, [k]: e.target.value });
              }}
            />
          </label>
        ))}
        <fieldset disabled={busy}>
          <legend>Как оцениваешь свою игру?</legend>
          {[1, 2, 3, 4, 5].map((v) => (
            <button
              type="button"
              key={v}
              aria-pressed={entry.rating === v}
              onClick={() => {
                T("");
                E({ ...entry, rating: entry.rating === v ? null : v });
              }}
            >
              {v}
            </button>
          ))}
        </fieldset>
        <div className="pass-actions">
          <button disabled={busy || !dirty} className="btn black">
            {busy ? "Сохраняю…" : "Сохранить"}
          </button>
          {note && (
            <button
              type="button"
              disabled={busy}
              onClick={() => {
                if (confirm("Удалить запись к этому матчу?")) save(blank);
              }}
            >
              <Trash2 size={18} /> Удалить
            </button>
          )}
        </div>
        <span role="status">
          {status || (dirty ? "Есть несохранённые изменения" : "")}
        </span>
      </form>
    </details>
  );
}
