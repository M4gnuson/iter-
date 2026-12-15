import { useEffect, useRef, useState } from "react";
import { Download, ArrowUpRight } from "lucide-react";
import type { State, Game, Axis } from "./api";

// A field of nested contour lines, displaced by the personal metric deltas.
function impression(ctx: CanvasRenderingContext2D, axes: Axis[]) {
  ctx.save();
  ctx.translate(964, 414);
  ctx.rotate(0.17);
  const change = axes.map(
    (a) => (a.sign * (a.now - a.median)) / Math.max(1, a.median),
  );
  ctx.beginPath();
  ctx.ellipse(0, 0, 181, 266, 0, 0, 2 * Math.PI);
  ctx.clip();
  ctx.lineWidth = 7;
  ctx.lineCap = "round";
  for (let ring = 1; ring < 37; ring++) {
    const k = change[ring % change.length] || 0;
    const gap = ring % 5 === 0 ? 0.12 : 0.018;
    const start = ring * 0.64 + gap;
    ctx.beginPath();
    for (let j = 0; j <= 250; j++) {
      const t = start + (j * (Math.PI * 2 - gap * 2)) / 250;
      const r = ring * 12;
      const y = Math.sin(t) * r * 1.22 + 64;
      const x =
        Math.cos(t) * r * (0.94 + 0.08 * Math.sin(t)) +
        25 * Math.sin(y * 0.018 + 0.4) +
        Math.sin(3 * t) * Math.max(-3, Math.min(3, k * 12));
      ctx.lineTo(x, y);
    }
    ctx.stroke();
  }
  ctx.restore();
}
function draw(canvas: HTMLCanvasElement, s: State, game: Game) {
  const c = canvas.getContext("2d")!;
  c.fillStyle = "#ffbfdf";
  c.fillRect(0, 0, 1200, 750);
  for (const [x, y, tint] of [
    [100, 0, "#c7abff"],
    [1100, 750, "#ff7329"],
    [1140, 0, "#ffdfa0"],
    [200, 720, "#ffaad6"],
  ] as const) {
    const g = c.createRadialGradient(x, y, 0, x, y, 840);
    g.addColorStop(0, tint);
    g.addColorStop(1, tint + "00");
    c.fillStyle = g;
    c.fillRect(0, 0, 1200, 750);
  }
  c.fillStyle = c.strokeStyle = "#121110";
  c.save();
  c.translate(55, 53);
  c.scale(2.6, 2.4);
  c.transform(1, 0, -0.42, 1, 12, 0);
  document
    .querySelectorAll<SVGPathElement>("aside .logo path")
    .forEach((p) => c.fill(new Path2D(p.getAttribute("d")!), "evenodd"));
  c.restore();
  function text(
    t: string,
    x: number,
    y: number,
    n: number,
    weight = 650,
    max = 1100,
  ) {
    c.font = weight + " " + n + 'px "Golos Text Variable", sans-serif';
    c.letterSpacing = -n * 0.027 + "px";
    c.fillText(t, x, y, max);
  }
  c.textAlign = "right";
  text(game === "cs2" ? "CS2" : "Dota 2", 1140, 114, 64, 750);
  c.textAlign = "left";
  const name = Array.from(s.account?.name || s.name);
  text(
    name.length > 16 ? name.slice(0, 15).join("") + "…" : name.join(""),
    54,
    327,
    134,
    730,
    670,
  );
  text(
    "PLAYER DNA    /    " +
      (s.demo ? "ДЕМО    /    " : "") +
      "МАТЧИ   " +
      s.rows.length,
    60,
    403,
    30,
    520,
  );
  c.fillRect(60, 459, 650, 3);
  s.dna.slice(0, 3).forEach(({ key, now }, i) => {
    const x = 60 + i * 230;
    text(key, x, 551, 36);
    text(String(now) + (key.includes("%") ? "%" : ""), x, 644, 71, 665, 194);
    if (i) c.fillRect(x - 18, 520, 2, 130);
  });
  if (s.dna.length) impression(c, s.dna);
  else text("Недостаточно данных", 60, 585, 46);
}
export function Passport({ s, game }: { s: State; game: Game }) {
  const ref = useRef<HTMLCanvasElement>(null);
  const [ready, setReady] = useState(false);
  useEffect(() => {
    let alive = true;
    document.fonts.ready.then(() => {
      if (alive && ref.current) {
        draw(ref.current, s, game);
        setReady(true);
      }
    });
    return () => {
      alive = false;
    };
  }, [s, game]);
  const save = () => {
    const link = document.createElement("a");
    link.href = ref.current!.toDataURL("image/png");
    link.download = "ITER-" + game + ".png";
    link.click();
  };
  const groups = [...new Set(s.rows.map((x) => x.title))];
  return (
    <div className="passport">
      <div>
        <canvas
          ref={ref}
          width={1200}
          height={750}
          aria-label={
            "Паспорт игрока " +
            (s.account?.name || s.name) +
            " · " +
            s.dna
              .slice(0, 3)
              .map((x) => x.key + " " + x.now)
              .join(", ")
          }
        />
        <div className="pass-actions">
          <button className="btn black" onClick={save} disabled={!ready}>
            <Download />
            Скачать PNG
          </button>
          <a href={"#/app/" + game + "/dna"}>
            Player DNA <ArrowUpRight size={19} />
          </a>
        </div>
        <small>
          Средние значения за последние 1–5 матчей с доступными данными. Файл
          сохраняется на твоём устройстве.
        </small>
      </div>
      <div>
        {groups.map((title) => {
          const rows = s.rows.filter((x) => x.title === title && x.win != null);
          const wins = rows.filter((x) => x.win).length;
          const rate = rows.length
            ? Math.round((wins / rows.length) * 1000) / 10
            : null;
          return (
            <div key={title} className="maprate">
              <b>{title}</b>
              <strong>{rate == null ? "—" : rate + "%"}</strong>
              <div>
                <i style={{ width: (rate || 0) + "%" }} />
              </div>
              <span>
                {rate == null
                  ? "Недостаточно данных"
                  : "Победы · " + wins + " из " + rows.length}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
