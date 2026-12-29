import { encoderName, type Site, signed, speedText, WEB_BAND } from "../data.ts";
import { AGAINST_JPEG, sizeMark, sizeScale, sizeTicks } from "./axis.ts";
import { label, scale, svg, tag } from "./svg.ts";

const USUAL = "usual setting";

export interface SpeedPoint {
  /** The encoder without its speed setting, so its points can be joined. */
  family: string;
  setting: string;
  speed: number;
  percent: number;
}

/** Joins speed with size at equal quality, for the lossy encoders of one format. */
export function speedPoints(data: Site, format: string): SpeedPoint[] {
  const sizes = new Map(
    data.sizes.filter((r) => r.band === WEB_BAND).map((r) => [r.encoder, r]),
  );
  return data.speed.flatMap((r) => {
    if (r.operation !== "encode" || r.format !== format) return [];
    const size = sizes.get(r.codec);
    // What the others are compared with has no row itself.
    const percent = r.codec === data.sizes[0]?.against ? 0 : size?.ssimulacra2_percent;
    if (percent === undefined || percent === null || r.megapixels_per_second === null) return [];
    const effort = r.role === "speed";
    const [base = r.codec, setting = ""] = r.codec.split("@");
    return [{
      family: effort ? base : r.codec,
      setting: effort ? setting.replace("-", " ") : USUAL,
      speed: r.megapixels_per_second,
      percent,
    }];
  });
}

const TOP = 20;
const BOTTOM = 40;
const LEFT = 52;

/** The slowest and fastest of all formats, so that their charts share one axis. */
export const speedRange = (all: SpeedPoint[]): [number, number] => {
  const speeds = all.map((p) => p.speed);
  return [Math.min(...speeds) / 1.4, Math.max(...speeds) * 1.4];
};

/** Speed against size at equal quality. Up and to the left is better. */
export function speedChart(points: SpeedPoint[], range: [number, number], width: number, height = 320): string {
  if (points.length === 0) return "";
  const right = width - 20;
  const x = sizeScale(AGAINST_JPEG, [LEFT + 8, right - 8]);
  const [slow, fast] = [Math.log10(range[0]), Math.log10(range[1])];
  const log = scale([slow, fast], [height - BOTTOM, TOP]);
  const y = (speed: number) => log(Math.log10(speed));

  const body: string[] = [];
  for (let power = Math.floor(slow); power <= fast; power++) {
    for (const digit of fast - slow > 2 ? [1] : [1, 2, 5]) {
      const speed = digit * 10 ** power;
      const at = y(speed);
      if (at > height - BOTTOM || at < TOP) continue;
      body.push(
        tag("line", { x1: LEFT, x2: right, y1: at, y2: at, stroke: "var(--line)" }),
        label(LEFT - 8, at, speed >= 1 ? speed.toLocaleString("en") : String(Number(speed.toPrecision(1))), {
          "text-anchor": "end", class: "tick",
        }),
      );
    }
  }
  for (const tick of sizeTicks(AGAINST_JPEG, width < 560 ? 20 : 10)) {
    if (tick === 0) {
      body.push(tag("line", { x1: x(0), x2: x(0), y1: TOP, y2: height - BOTTOM, stroke: "var(--muted)", "stroke-dasharray": "6 4" }));
    }
    body.push(label(x(tick), height - BOTTOM + 16, signed(tick), { "text-anchor": "middle", class: "tick" }));
  }
  body.push(
    label((LEFT + right) / 2, height - 8, "← smaller · file size against libjpeg-turbo · larger →", {
      "text-anchor": "middle", class: "tick",
    }),
  );

  body.push(label(LEFT - 8, 6, "MP/s", { "text-anchor": "end", class: "tick" }));

  const families = [...new Set(points.map((p) => p.family))];
  // Names keep clear of every dot and of each other.
  const taken = points.map((p) => ({ x: x(p.percent) - 6, y: y(p.speed), w: 12 }));
  for (const family of families) {
    const own = points.filter((p) => p.family === family).sort((a, b) => b.speed - a.speed);
    const anchor = own.find((p) => p.setting === USUAL) ?? own[0];
    if (!anchor) continue;
    // The usual setting is missing if it took too long.
    const usual = anchor.setting === USUAL;
    const name = usual ? encoderName(family) : `${encoderName(family)} (${anchor.setting})`;
    const w = name.length * 7;
    // The first free spot around the usual setting.
    const [ax, ay] = [x(anchor.percent), y(anchor.speed)];
    const spots = [
      [ax + 10, ay], [ax - 10 - w, ay], [ax + 8, ay - 14], [ax + 8, ay + 14],
      [ax - 8 - w, ay - 14], [ax - 8 - w, ay + 14], [ax + 10, ay - 28], [ax + 10, ay + 28],
    ] as const;
    const free = spots.find(
      ([sx, sy]) =>
        sx > LEFT && sx + w < right + 16 && sy > 6 && sy < height - BOTTOM - 4 &&
        taken.every((t) => sx + w < t.x || sx > t.x + t.w || Math.abs(sy - t.y) > 13),
    );
    const dots = own.map((p) => ({ px: x(p.percent), py: y(p.speed), percent: p.percent, usual: usual && p === anchor }));
    if (free) taken.push({ x: free[0], y: free[1], w });
    const path = dots.map((d, i) => `${i ? "L" : "M"}${d.px.toFixed(1)} ${d.py.toFixed(1)}`).join("");
    const tip = [name, ...own.map((p) => `${p.setting}: ${speedText(p.speed)}, ${signed(p.percent)} size`)];
    body.push(
      tag(
        "g",
        { class: "mark line", tabindex: 0, "data-tip": tip.join("\n"), "aria-label": tip.join(". ") },
        ...(dots.length > 1
          ? [
              tag("path", { d: path, stroke: "transparent", "stroke-width": 16, fill: "none", class: "hit" }),
              tag("path", { d: path, class: "stroke", fill: "none", "stroke-width": 2, opacity: 0.5 }),
            ]
          : []),
        ...dots.flatMap((d) => [
          tag("circle", { cx: d.px, cy: d.py, r: 12, fill: "transparent" }),
          sizeMark(AGAINST_JPEG, d.percent, d.px, d.py, d.usual ? 5 : 3.5, "var(--series-1)"),
        ]),
        free
          ? label(free[0], free[1], name, {
              stroke: "var(--surface)", "stroke-width": 4, "stroke-linejoin": "round", "paint-order": "stroke",
            })
          : "",
      ),
    );
  }
  return svg(width, height, "Encoding speed against file size at equal quality", ...body);
}
