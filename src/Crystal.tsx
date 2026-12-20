import { useId } from "react";
import type { Axis } from "./api";

// Normalized distance from the player's own median. A missing measurement has no plate.
export function magnitude(x: Axis, val: number | null = x.now) {
  if (val == null) return null;
  return Math.min(
    1,
    Math.max(
      0.05,
      0.5 + (x.sign * (val - x.median)) / (2 * Math.max(1, x.median)),
    ),
  );
}
export const measure = (v: number | null) =>
  v == null ? "—" : v.toLocaleString("ru-RU", { maximumFractionDigits: 2 });
export const labels: Record<string, string> = {
  ADR: "Урон за раунд",
  "K/D": "Убийства к смертям",
  "KAST%": "Участие в раундах",
  "HS%": "В голову",
  "FD%": "Первые смерти",
  "Opening%": "Первые дуэли",
  "Survival%": "Выживаемость",
  "Utility/R": "Урон гранатами",
  GPM: "Золото в минуту",
  XPM: "Опыт в минуту",
  KDA: "Убийства и помощь на одну смерть",
  "LH/min": "Добивания",
  "D/10": "Смерти за 10 минут",
  "KP%": "Участие в убийствах",
  "Hero/min": "Урон героям",
  "Tower/min": "Урон башням",
  "Heal/min": "Лечение",
  "Wards/10": "Варды за 10 минут",
};
const ys = [83, 450, 817, 1188];
const outline =
  "M114 130 Q115 120 150 110 L470 5 Q508 -5 545 5 L865 110 Q901 120 902 130 L902 166 Q901 179 875 186 L555 289 Q511 305 463 289 L143 186 Q114 178 114 166Z";
export function layer(index: number, n: number, v: number | null) {
  const type = [0, 1, 3, 2, 0, 2, 1, 3, 0, 2][index % 10];
  const scale = (0.68 + (v ?? 0.5) * 0.49) * Math.min(1.12, 1.42 - 0.065 * n);
  const center =
    500 + (index - (n - 1) / 2) * Math.min(212, 690 / Math.max(1, n - 1));
  return {
    x: 500 - 508 * scale,
    y: center - 149 * scale,
    scale,
    sy: ys[type],
    center,
  };
}
export function passportCore(
  ctx: CanvasRenderingContext2D,
  axes: Axis[],
  image: HTMLImageElement | null,
) {
  ctx.save();
  ctx.translate(735, 178);
  ctx.scale(0.446, 0.49);
  axes
    .map((x, i) => layer(i, axes.length, magnitude(x)))
    .reverse()
    .forEach(({ x, y, scale, sy }) => {
      ctx.save();
      ctx.translate(x, y);
      ctx.scale(scale, scale);
      const path = new Path2D(outline);
      ctx.clip(path);
      ctx.fillStyle = "#282429";
      ctx.fill(path);
      if (image) ctx.drawImage(image, 0, -sy, 1024, 1536);
      else {
        ctx.strokeStyle = "#ff8030";
        ctx.lineWidth = 12;
        ctx.stroke(path);
      }
      ctx.restore();
    });
  ctx.restore();
}
export function Print({
  values,
  active = 0,
  pick,
  keys,
}: {
  values: (number | null)[];
  active?: number;
  pick: (i: number) => void;
  keys?: string[];
}) {
  const id = useId();
  const layers = values.map((v, i) => ({
    ...layer(i, values.length, v),
    i,
    v,
  }));
  return (
    <svg
      className="print"
      viewBox="0 0 1000 1000"
      role="group"
      aria-label="Player DNA по показателям"
      onPointerMove={(e) => {
        if (
          e.pointerType !== "mouse" ||
          matchMedia("(prefers-reduced-motion: reduce)").matches
        )
          return;
        const svg = e.currentTarget;
        const r = svg.getBoundingClientRect();
        e.currentTarget.style.setProperty(
          "--tilt",
          Math.round(((e.clientX - r.left) / r.width - 0.5) * 8) + "deg",
        );
      }}
      onPointerLeave={(e) => e.currentTarget.style.removeProperty("--tilt")}
    >
      <defs>
        <clipPath id={id}>
          <path d={outline} />
        </clipPath>
      </defs>
      <path
        d="M500 20V980"
        stroke="currentColor"
        opacity=".34"
        strokeDasharray="5 8"
        strokeWidth="2"
      />
      <path
        d="M478 30h44m-22 -22v44M478 970h44m-22 -22v44"
        fill="none"
        stroke="currentColor"
        strokeWidth="3"
      />
      {layers
        .slice()
        .reverse()
        .map(({ i, v, x, y, scale, sy }) => {
          const chosen = i === active;
          return (
            <g
              key={i}
              style={{
                transform:
                  "translate(" + x + "px," + y + "px) scale(" + scale + ")",
              }}
              className={"slab" + (chosen ? " lit" : "")}
            >
              {/* Same contour, transform and paint order for input, clipping and light.
              The browser resolves depth and CSS perspective in screen space. */}
              <path
                className="pick"
                data-layer={i}
                d={outline}
                stroke={v == null ? "#fbead7" : "none"}
                strokeWidth={4}
                strokeDasharray={v == null ? "10 12" : undefined}
                fill={v == null ? "none" : "#322d33"}
                role="button"
                aria-label={
                  (keys?.[i] || "Слой " + (i + 1)) +
                  (v == null ? " · нет данных" : "")
                }
                tabIndex={chosen ? 0 : -1}
                aria-pressed={chosen}
                onPointerMove={(e) => {
                  if (e.pointerType === "mouse" && !chosen) pick(i);
                }}
                onClick={(e) => {
                  // Reject browser touch-target expansion into a nearby transparent gap.
                  if (
                    !e.detail ||
                    document.elementFromPoint(e.clientX, e.clientY) ===
                      e.currentTarget
                  )
                    pick(i);
                }}
                onKeyDown={(e) => {
                  const delta = ["ArrowUp", "ArrowLeft"].includes(e.key)
                    ? -1
                    : ["ArrowDown", "ArrowRight"].includes(e.key)
                      ? 1
                      : 0;
                  if (!delta && !["Enter", " "].includes(e.key)) return;
                  e.preventDefault();
                  const next = (i + delta + layers.length) % layers.length;
                  pick(next);
                  e.currentTarget.ownerSVGElement
                    ?.querySelector<SVGPathElement>(
                      '[data-layer="' + next + '"]',
                    )
                    ?.focus({ preventScroll: true });
                }}
              />
              {v != null && (
                <g clipPath={"url(#" + id + ")"}>
                  <image
                    href="./plates.webp"
                    y={-sy}
                    width="1024"
                    height="1536"
                    preserveAspectRatio="none"
                  />
                </g>
              )}
              {v != null && (
                <path
                  className="rim"
                  d={outline}
                  fill="none"
                  stroke={chosen ? "#ff8b38" : "#ffffff75"}
                  strokeWidth={chosen ? 6 : 2}
                />
              )}
              {chosen && (
                <g fill="#ff803b">
                  <circle cx="887" cy="158" r="13" />
                  <path
                    d={"M887 158H" + (950 - x) / scale}
                    stroke="#ff803b"
                    strokeWidth="5"
                  />
                </g>
              )}
            </g>
          );
        })}
      <g pointerEvents="none" aria-hidden="true">
        {layers.map(({ i, center }) => (
          <text
            key={i}
            x="2"
            y={center + 14}
            fontSize={42}
            fontFamily="monospace"
            fill={i === active ? "#ff8a4c" : "#cdc2bb"}
          >
            {String(i + 1).padStart(2, "0")}
          </text>
        ))}
      </g>
    </svg>
  );
}
