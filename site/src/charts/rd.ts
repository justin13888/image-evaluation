import { baseEncoder, encoderName, formatName, type Metric, type RdPoint } from "../data.ts";
import { label, scale, svg, tag } from "./svg.ts";

/** Distance to a perfect score, in decibels. IW-SSIM is near 1 for most files. */
const decibels = (v: number) => -10 * Math.log10(Math.max(1 - v, 1e-6));

interface Axis {
  name: string;
  /** Spreads the values so that equal steps look about equally big. */
  spread: (value: number) => number;
  /** Worst and best value drawn. The same for every format, photo and run. */
  full: [number, number];
  near: [number, number];
  ticks: number[];
  text: (value: number) => string;
}
export const METRICS: Record<Metric, Axis> = {
  ssimulacra2: {
    name: "SSIMULACRA2", spread: (v) => v, full: [0, 100], near: [50, 92],
    ticks: [0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100], text: (v) => v.toFixed(1),
  },
  iw_ssim: {
    name: "IW-SSIM", spread: decibels, full: [0.8, 0.9997], near: [0.94, 0.997],
    ticks: [0.8, 0.9, 0.95, 0.97, 0.98, 0.99, 0.995, 0.999], text: (v) => v.toFixed(4),
  },
  butteraugli: {
    name: "Butteraugli (lower is better)", spread: (v) => -Math.log2(v), full: [8, 0.125], near: [2.5, 0.35],
    ticks: [8, 4, 2, 1.5, 1, 0.7, 0.5, 0.35, 0.25, 0.125], text: (v) => v.toFixed(2),
  },
  psnr: {
    name: "PSNR (dB)", spread: (v) => v, full: [20, 50], near: [28, 44],
    ticks: [20, 24, 28, 32, 36, 40, 44, 48], text: (v) => v.toFixed(1),
  },
};
const BPP = { full: [0.05, 12], near: [0.15, 4] } as const;
const BPP_TICKS = [0.05, 0.1, 0.2, 0.3, 0.5, 1, 2, 3, 5, 10];

export interface RdOptions {
  metric: Metric;
  zoom: "full" | "near";
  /** `format` where formats are compared, `encoder` within one format. */
  colorBy: "format" | "encoder";
  /** Drawn heavier, with their names. */
  strong: string[];
  /** Encoders to draw, in the order that gives them their colours. */
  all: string[];
  shown: string[];
}

const DASHES = ["7 4", "2 4", "10 3 2 3", "1 6", "14 4", "4 2"];

/** An encoder keeps its colour whatever else is drawn. Its other settings share it, dashed. */
export function rdStyle(encoder: string, format: string, { colorBy, all }: Pick<RdOptions, "colorBy" | "all">) {
  const bases = [...new Set(all.map(baseEncoder))];
  const slot = bases.indexOf(baseEncoder(encoder)) + 1;
  const siblings = all.filter((e) => e !== baseEncoder(encoder) && baseEncoder(e) === baseEncoder(encoder));
  return {
    // Eight colours can be told apart. More encoders than that would need another chart.
    color: colorBy === "format" ? `var(--${format})` : slot <= 8 ? `var(--e${slot})` : "var(--muted)",
    // More settings than dashes share one; hovering tells them apart.
    dash: encoder === baseEncoder(encoder) ? undefined : DASHES[siblings.indexOf(encoder) % DASHES.length],
  };
}

/** Rate-distortion curves: quality against bits per pixel. Up and to the left is better. */
export function rdChart(points: RdPoint[], options: RdOptions, width: number): string {
  const { metric, zoom, strong } = options;
  const axis = METRICS[metric];
  const height = Math.round(Math.min(680, Math.max(380, width * 0.6)));
  const [left, right, top, bottom] = [54, width - 12, 12, height - 44];
  const [low, high] = BPP[zoom];
  const x = scale([Math.log(low), Math.log(high)], [left, right]);
  const y = scale([axis.spread(axis[zoom][0]), axis.spread(axis[zoom][1])], [bottom, top]);
  const at = (p: RdPoint) => [x(Math.log(p.bpp)), y(axis.spread(p[metric] ?? 0))] as const;
  const inside = (px: number, py: number) => px >= left && px <= right && py >= top - 1 && py <= bottom + 1;

  const body: string[] = [];
  for (const tick of axis.ticks) {
    const ty = y(axis.spread(tick));
    if (ty < top - 1 || ty > bottom + 1) continue;
    body.push(
      tag("line", { x1: left, x2: right, y1: ty, y2: ty, stroke: "var(--line)" }),
      label(left - 8, ty, String(tick), { "text-anchor": "end", class: "tick" }),
    );
  }
  for (const tick of BPP_TICKS) {
    const tx = x(Math.log(tick));
    if (tx < left - 1 || tx > right + 1) continue;
    body.push(
      tag("line", { x1: tx, x2: tx, y1: top, y2: bottom, stroke: "var(--line)" }),
      label(tx, bottom + 16, String(tick), { "text-anchor": "middle", class: "tick" }),
    );
  }
  body.push(
    label((left + right) / 2, height - 8, "Bits per pixel, logarithmic (smaller files to the left)", { "text-anchor": "middle", class: "tick" }),
    label(left + 8, top + 10, `↑ ${axis.name}`, { class: "tick" }),
  );

  const lines = options.shown.flatMap((encoder) => {
    // A missing score means identical pixels, which is beyond every axis.
    const own = points.filter((p) => p.encoder === encoder && p[metric] !== null).sort((a, b) => a.bpp - b.bpp);
    return own[0] ? [{ encoder, own, heavy: strong.includes(encoder), ...rdStyle(encoder, own[0].format, options) }] : [];
  });
  // Heavy lines last, so they are on top.
  lines.sort((a, b) => Number(a.heavy) - Number(b.heavy));
  const clip = `rd-${metric}-${zoom}-${width}`;
  body.push(tag("clipPath", { id: clip }, tag("rect", { x: left, y: top - 1, width: right - left, height: bottom - top + 2 })));
  for (const line of lines) {
    const spots = line.own.map(at);
    const path = spots.map(([px, py], i) => `${i ? "L" : "M"}${px.toFixed(1)} ${py.toFixed(1)}`).join("");
    const name = encoderName(line.encoder);
    const dots = line.own.flatMap((p, i) => {
      const [px, py] = spots[i] ?? [0, 0];
      if (!inside(px, py)) return [];
      const tip = [
        `${name}, ${p.setting}`,
        `${p.bpp.toPrecision(3)} bits per pixel`,
        ...(Object.keys(METRICS) as Metric[]).map((m) => {
          const value = p[m];
          return `${METRICS[m].name.replace(/ \(.*/, "")}: ${value === null ? "identical" : METRICS[m].text(value)}`;
        }),
      ];
      return [
        tag(
          "g",
          { class: "mark", "data-tip": tip.join("\n"), tabindex: line.heavy ? 0 : undefined, "aria-label": tip.join(". ") },
          tag("circle", { cx: px, cy: py, r: 11, fill: "transparent" }),
          tag("circle", { cx: px, cy: py, r: line.heavy ? 4 : 2.5, fill: line.color, stroke: "var(--surface)", "stroke-width": 1 }),
        ),
      ];
    });
    body.push(
      tag(
        "g",
        { class: "line", "clip-path": `url(#${clip})` },
        tag("path", { d: path, stroke: "transparent", "stroke-width": 12, fill: "none", "data-tip": `${name} (${formatName(line.own[0]?.format ?? "")})` }),
        tag("path", {
          d: path, stroke: line.color, "stroke-width": line.heavy ? 2.5 : 1.5, fill: "none",
          "stroke-dasharray": line.dash, "stroke-linejoin": "round", "pointer-events": "none",
        }),
        ...dots,
      ),
    );
  }
  // The curves rise from the lower left, which leaves the other corner free for the
  // key. A phone has no room there, so the key goes below.
  const scores = (line: (typeof lines)[number]) => line.own.map((p) => [p.bpp, p[metric]].join()).join(";");
  const key = lines
    .filter((l) => l.heavy)
    .sort((a, b) => options.all.indexOf(a.encoder) - options.all.indexOf(b.encoder))
    .filter((l, i, heavy) => heavy.findIndex((other) => scores(other) === scores(l)) === i)
    .map((l) => ({ ...l, names: [l, ...lines.filter((o) => o !== l && scores(o) === scores(l))].map((o) => encoderName(o.encoder)) }));
  const longest = Math.max(0, ...key.map((k) => k.names.join(" = ").length));
  const below = width < 600;
  const keyLeft = below ? left + 32 : right - 12 - longest * 7.5;
  key.forEach((k, i) => {
    const ky = below ? height + 10 + i * 20 : bottom - 16 - (key.length - 1 - i) * 20;
    body.push(
      tag("line", { x1: keyLeft - 32, x2: keyLeft - 8, y1: ky, y2: ky, stroke: k.color, "stroke-width": 3, "stroke-dasharray": k.dash }),
      label(keyLeft, ky, k.names.join(" = "), { class: "group", stroke: "var(--surface)", "stroke-width": 4, "stroke-linejoin": "round", "paint-order": "stroke" }),
    );
  });
  return svg(width, height + (below ? key.length * 20 + 4 : 0), `Quality by ${axis.name} against bits per pixel`, ...body);
}
