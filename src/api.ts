export type Game = "cs2" | "dota";
export type Match = {
  role?: string;
  complete?: boolean;
  source: string;
  time_source: string;
  played_at?: number | null;
  analyzed_at?: number;
  imported_at?: number;
  title: string;
  time: number;
  mode: string;
  win: boolean | null;
  metrics: Record<string, number | null>;
  id: string;
  rounds?: Record<string, number | string>[];
  weapons?: Record<string, number>;
  items?: [number, string][];
  gold?: (number | null)[];
  advanced?: boolean;
  minutes?: number;
  duration_seconds?: number;
  lane?: number;
};
export type Axis = {
  key: string;
  now: number;
  n: number;
  before: number | null;
  median: number;
  spread: number | null;
  quartiles: number[];
  sign: number;
};
export type Plan = Axis & {
  short?: boolean;
  evaluated?: string[];
  cancelled?: boolean;
  controls?: Record<string, number>;
  role?: string;
  context?: string;
  length?: number;
  mode?: string;
  lane?: number;
  started: number;
  after?: number;
  target: number;
  count: number;
  exercise: string;
  result: number | null;
  status: string;
};
export type Note = {
  success: string;
  challenge: string;
  focus: string;
  rating: number | null;
};
export type State = {
  notes: Record<string, Note>;
  demo: boolean;
  cli_only?: boolean;
  account: null | {
    uid: string;
    name: string;
    preferences?: { goal: string; role: string; favorite: string };
  };
  name: string;
  version: string;
  rows: Match[];
  dna: Axis[];
  errors: (Axis & {
    exercise: string;
    examples: string[];
    values?: { id: string; value: number }[];
    confidence: string;
    threshold: number;
    context?: string;
  })[];
  drills: Record<string, string>;
  plans: Plan[];
  ai: boolean;
  chat: {
    proof?: {
      key: string;
      kind: "match" | "series" | "window";
      now: number;
      before: number | null;
      sign: number;
      n: number;
      goal?: { target: number; count: number; length: number };
      action?: string;
      round?: number;
      points?: { mid: string; value: number }[];
    };
    mode?: string;
    q: string;
    answer: string;
    mid?: string;
  }[];
};
export const base = (import.meta.env.VITE_API_URL || "") + "/api/";
export const headers = (): Record<string, string> =>
  sessionStorage.iter ? { Authorization: "Bearer " + sessionStorage.iter } : {};
export async function call(
  path: string,
  body?: object,
  signal?: AbortSignal,
  method?: string,
) {
  const r = await fetch(base + path, {
    method: method || (body ? "POST" : "GET"),
    headers: { ...headers(), "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify(body),
    signal,
  });
  if (!r.ok) {
    const msg = (await r.json().catch(() => ({}))).detail;
    throw Error(
      typeof msg === "string"
        ? msg
        : r.status === 422
          ? "Проверь формат полей"
          : "Сервер недоступен. Повтори позже.",
    );
  }
  return r;
}
export async function api(path: string, body?: object, method?: string) {
  return (await call(path, body, undefined, method)).json();
}
export const date = (time: number) =>
  !time
    ? "Без даты"
    : new Date(time * 1000).toLocaleDateString("ru", {
        day: "numeric",
        month: "short",
      });
export function send(file: File, tick: (v: number) => void): Promise<string> {
  return new Promise((resolve, reject) => {
    const ext = file.name
      .toLowerCase()
      .match(/\.(dem(?:\.gz|\.bz2)?|json|events)$/)?.[1];
    if (
      !ext ||
      !file.size ||
      file.size > (ext === "json" || ext === "events" ? 4 : 512) * 1024 ** 2
    )
      return reject(Error("Проверь формат и размер файла"));
    const x = new XMLHttpRequest();
    x.open("POST", base + "upload?ext=" + ext);
    x.withCredentials = true;
    if (sessionStorage.iter)
      x.setRequestHeader("Authorization", "Bearer " + sessionStorage.iter);
    x.upload.onprogress = (e) => tick(Math.round((100 * e.loaded) / file.size));
    x.responseType = "json";
    x.onload = () =>
      x.status === 200
        ? resolve(x.response)
        : reject(Error(x.response?.detail || "Не удалось загрузить файл"));
    x.onerror = () => reject(Error("Проверь соединение"));
    x.send(file);
  });
}
