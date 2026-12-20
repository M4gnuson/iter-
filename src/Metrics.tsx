import { useState } from "react";
import { labels, measure } from "./Crystal";
import type { Match } from "./api";
export const definitions: Record<string, string> = {
  ADR: "Средний урон по соперникам за раунд. Сравнивай с учётом стороны и закупки.",
  "K/D":
    "Убийства, делённые на смерти. При нуле смертей отношение не определено.",
  "KAST%":
    "Доля раундов с убийством, помощью, выживанием или разменом твоей смерти.",
  "HS%":
    "Процент убийств попаданием в голову. Состав оружия влияет на результат.",
  "FD%":
    "Доля раундов, в которых ты первым погиб в дуэли. Учитывай роль на выходе.",
  "Opening%": "Процент побед в начальных дуэлях, в которых ты участвовал.",
  "Survival%":
    "Доля раундов, в которых ты остался жив. Сверяй с вкладом в командный результат.",
  "Utility/R":
    "Урон гранатами в среднем за раунд. Польза дыма и ослеплений сюда не входит.",
  KDA: "Сумма убийств и помощи на одну смерть. При нуле смертей делим на один.",
  GPM: "Золото в минуту. Для сравнения важны герой, роль и режим.",
  XPM: "Опыт в минуту. Показывает темп получения уровней.",
  "D/10":
    "Смерти в пересчёте на десять минут. Не каждая смерть означает ошибку.",
  "LH/min": "Число добитых крипов за минуту. Сравнивай в одной роли.",
  "KP%": "Доля командных убийств с твоим участием.",
  "Wards/10":
    "Число установленных Observer Ward за десять минут. Не учитывает качество обзора.",
  "Hero/min": "Урон вражеским героям за минуту.",
  "Tower/min": "Урон строениям за минуту.",
  "Heal/min": "Лечение героев за минуту.",
};
const glossary: Record<string, string> = {
  K: "Убийства соперников",
  D: "Смерти",
  A: "Помощь в убийствах",
  HS: "Убийства в голову",
  FD: "Первые смерти в раундах",
  FK: "Первые убийства в раундах",
  KAST: "Раунды с вкладом или выживанием",
  damage: "Суммарный урон по соперникам",
  shots: "Выстрелы из огнестрельного оружия",
  hits: "События урона из оружия. Один выстрел может дать несколько попаданий.",
  trades: "Убийства в ответ на потерю союзника за 5 секунд",
  traded: "Твои смерти, разменянные союзниками за 5 секунд",
  clutch: "Раунды, когда ты остался один против соперников",
  clutchWon: "Победы в таких раундах",
  flashAssists: "Помощь ослеплением",
  "Kill assists": "Помощь без ослепления",
  utility: "Урон осколочными и огнём",
  blind: "Суммарные секунды ослепления соперников",
  friendly: "Ослепления союзников",
  Rounds: "Раунды с известной стороной",
  won: "Выигранные раунды",
  "T ADR": "Средний урон в атаке",
  "CT ADR": "Средний урон в защите",
  "Low ADR": "Средний урон при снаряжении дешевле $2 000",
  "Mid ADR": "Средний урон при снаряжении от $2 000 до $3 999",
  "Full ADR": "Средний урон при снаряжении от $4 000",
  LH: "Последние удары по крипам",
  denies: "Добивания своих крипов",
  Hero: "Урон героям",
  Tower: "Урон строениям",
  Heal: "Лечение героев",
  obs_placed: "Установлено Observer Ward",
  sen_placed: "Установлено Sentry Ward",
  net_worth: "Стоимость имущества",
  "Gold share%": "Доля твоего GPM в сумме GPM команды",
};
const phases = [
  ["Early", "До 10 мин"],
  ["Mid", "10–25 мин"],
  ["Late", "С 25 мин"],
];
export function Metrics({ match: r }: { match: Match }) {
  const [active, set] = useState("");
  const keys = Object.keys(r.metrics).filter(
    (k) => !/^(Early|Mid|Late) (gold\/min|LH\/min|deaths)$/.test(k),
  );
  const stages = phases.filter(([prefix]) =>
    ["gold/min", "LH/min", "deaths"].some(
      (key) => r.metrics[prefix + " " + key] != null,
    ),
  );
  const rounds = r.rounds ?? [];
  const [group, select] = useState("side");
  const split = group === "side" ? ["T", "CT"] : ["< 2k", "2–4k", "4k+"];
  const groups = split
    .map((name) => ({
      name,
      rows: rounds.filter(
        (x) =>
          name ===
          (group === "side"
            ? x.side
            : x.equipment == null
              ? ""
              : +x.equipment < 2000
                ? "< 2k"
                : +x.equipment < 4000
                  ? "2–4k"
                  : "4k+"),
      ),
    }))
    .filter((g) => g.rows.length);
  return (
    <>
      {rounds.length > 0 && (
        <div className="lab">
          <div className="switch">
            <button
              aria-pressed={group === "side"}
              onClick={() => select("side")}
            >
              Стороны
            </button>
            <button
              disabled={!rounds.some((x) => x.equipment != null)}
              aria-pressed={group === "buy"}
              onClick={() => select("buy")}
            >
              Снаряжение
            </button>
          </div>
          {groups.map(({ name, rows }) => {
            const sum = (k: string) =>
              rows.every((x) => typeof x[k] === "number")
                ? rows.reduce((s, x) => s + Number(x[k]), 0)
                : null;
            const damage = sum("damage");
            return (
              <section key={name}>
                <b>{name}</b>
                <span>{rows.length} раунд.</span>
                <span>
                  ADR{" "}
                  <strong>
                    {damage == null || r.metrics.ADR == null
                      ? "—"
                      : measure(damage / rows.length)}
                  </strong>
                </span>
                <span>
                  FK / FD{" "}
                  <strong>
                    {measure(sum("FK"))} / {measure(sum("FD"))}
                  </strong>
                </span>
                <nav aria-label={"Раунды " + name}>
                  {rows.map((x) => (
                    <button
                      key={x.round}
                      className={x.won ? "win" : ""}
                      title={
                        "Раунд " +
                        x.round +
                        " · " +
                        x.K +
                        " / " +
                        x.D +
                        " / " +
                        x.A
                      }
                      onClick={() =>
                        document.getElementById("round-" + x.round)?.focus()
                      }
                    >
                      {x.round}
                    </button>
                  ))}
                </nav>
              </section>
            );
          })}
          <small>
            Цветом отмечены победы. Выбери номер для перехода к раунду.{" "}
            {group === "buy" &&
              "Группы по стоимости твоего снаряжения в долларах. Раунды без оценки пропущены."}
          </small>
        </div>
      )}
      {stages.length > 0 && (
        <div className="lab">
          <h4>Темп по стадиям</h4>
          {stages.map(([prefix, title]) => (
            <section key={prefix}>
              <b>{title}</b>
              {["gold/min", "LH/min", "deaths"].map((k, i) => (
                <span key={k}>
                  {["Золото/мин", "Крипы/мин", "Смерти"][i]}{" "}
                  <strong>{measure(r.metrics[prefix + " " + k])}</strong>
                </span>
              ))}
            </section>
          ))}
          <small>
            Темп рассчитан по минутным срезам. Прочерк означает, что
            подтверждённых данных нет.
          </small>
        </div>
      )}
      <div className="metrics">
        {keys.map((k) => (
          <div key={k}>
            <button
              aria-pressed={active === k}
              onClick={() => set(active === k ? "" : k)}
            >
              {k} <span>ⓘ</span>
              {r.metrics[k] == null ? (
                <small>Недостаточно данных</small>
              ) : (
                <b>{measure(r.metrics[k])}</b>
              )}
            </button>
            {active === k && (
              <p>
                {definitions[k] ||
                  glossary[k] ||
                  labels[k] ||
                  "Значение из записи матча."}
              </p>
            )}
          </div>
        ))}
      </div>
    </>
  );
}
