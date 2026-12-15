import init, { parseHeader, parseEvents, parseTicks } from "./demoparser.js";

const max = 512 * 1024 ** 2;
const events = [
  "player_death",
  "player_hurt",
  "round_end",
  "begin_new_match",
  "round_start",
  "cs_win_panel_match",
  "player_blind",
  "round_freeze_end",
  "weapon_fire",
];
const fields = [
  "tick",
  "event_name",
  "is_warmup_period",
  "winner",
  "attacker_steamid",
  "user_steamid",
  "assister_steamid",
  "attacker_team_num",
  "user_team_num",
  "weapon",
  "assistedflash",
  "headshot",
  "health",
  "dmg_health",
  "blind_duration",
];

async function read(file) {
  if (!file.size || file.size > max)
    throw Error("Слишком большой или пустой реплей");
  if (/\.dem$/i.test(file.name))
    return new Uint8Array(await file.arrayBuffer());
  if (/\.dem\.bz2$/i.test(file.name)) {
    const {unpack}=await import("./bzip.js");
    return unpack(new Uint8Array(await file.arrayBuffer()), max);
  }
  if (!/\.dem\.gz$/i.test(file.name)) throw Error("Выбери .dem или .dem.gz");
  let size = 0;
  const stream = file
    .stream()
    .pipeThrough(new DecompressionStream("gzip"))
    .pipeThrough(
      new TransformStream({
        transform(chunk, controller) {
          size += chunk.length;
          if (size > max) throw Error("После распаковки запись больше 512 МиБ");
          controller.enqueue(chunk);
        },
      }),
    );
  return new Uint8Array(await new Response(stream).arrayBuffer());
}

self.onmessage = async ({ data: file }) => {
  try {
    const bytes = await read(file);
    if (new TextDecoder().decode(bytes.subarray(0, 8)) !== "PBDEMS2\0")
      throw Error("Проверь формат записи CS2");
    const hash = await crypto.subtle.digest("SHA-256", bytes);
    const id = Array.from(new Uint8Array(hash), (x) =>
      x.toString(16).padStart(2, "0"),
    ).join("");
    await init();
    const map = parseHeader(bytes).get("map_name");
    postMessage({ stage: "Читаем события на устройстве…" });
    const rows = parseEvents(
      bytes,
      events,
      ["team_num"],
      ["total_rounds_played", "is_warmup_period"],
    ).map((e) => {
      const row = {};
      for (const field of fields)
        if (e.has(field) && e.get(field) != null) row[field] = e.get(field);
      return row;
    });
    const ticks = rows
      .filter((e) => ["round_end", "round_freeze_end"].includes(e.event_name))
      .map((e) => e.tick);
    if (!ticks.length || ticks.length > 320 || rows.length > 18000)
      throw Error("Нужна запись обычного матча CS2");
    postMessage({ stage: "Проверяем составы и раунды…" });
    const snapshots = parseTicks(
      bytes,
      ["team_num", "current_equip_value"],
      ticks,
    )
      .filter((s) => [2, 3].includes(s.get("team_num")) && s.get("steamid"))
      .map((s) =>
        ["tick", "steamid", "name", "team_num", "current_equip_value"].map(
          (k) => s.get(k),
        ),
      );
    const result = new File(
      [JSON.stringify({ id, map, snapshots, events: rows })],
      "match.events",
    );
    if (result.size > 4 * 1024 ** 2)
      throw Error("Слишком много событий для этого сервера");
    postMessage({ result });
  } catch (e) {
    postMessage({
      error: /[а-я]/i.test(e.message)
        ? e.message
        : "Не удалось прочитать запись CS2. Проверь файл и свободную память устройства.",
    });
  }
};
