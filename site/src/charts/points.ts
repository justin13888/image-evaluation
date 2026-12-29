import { baseEncoder, encoderName, FORMAT_ORDER, formatName, type RdPoint, speedOf } from "../data.ts";
import { label, scale, svg, tag, ticks } from "./svg.ts";

export type Metric = "ssimulacra2" | "iw_ssim" | "butteraugli" | "psnr";
export type AxisKey = Metric | "bpp" | "ms_per_megapixel";
/** One setting of one encoder: a real file, with what was measured of it. */
export type Point = Pick<RdPoint, "encoder" | "format" | "setting" | "bpp" | "ms_per_megapixel" | "timed_images"> &
  Partial<Pick<RdPoint, Metric>>;
type Span = [number, number];

interface Axis {
  name: string;
  /** Spreads the values so that equal steps look about equally big, and back. */
  spread: (value: number) => number;
  value: (spread: number) => number;
  /** On the vertical axis, better is up. On the horizontal one, lower is left. */
  lowerIsBetter?: boolean;
  text: (value: number) => string;
  /** Always on the axis, whatever was measured. */
  always?: Span;
  /** What "photos people would use" zooms to. */
  usable?: Span;
}
const same = (v: number) => v;
export const AXES: Record<AxisKey, Axis> = {
  ssimulacra2: { name: "SSIMULACRA2", spread: same, value: same, text: (v) => v.toFixed(1), always: [0, 100], usable: [30, 95] },
  // Distance to a perfect score, in decibels. Most files are close to 1.
  iw_ssim: {
    name: "IW-SSIM", spread: (v) => -10 * Math.log10(Math.max(1 - v, 1e-5)), value: (s) => 1 - 10 ** (-s / 10),
    text: (v) => v.toFixed(4), usable: [0.93, 0.9996],
  },
  butteraugli: { name: "Butteraugli", spread: Math.log10, value: (s) => 10 ** s, lowerIsBetter: true, text: (v) => v.toFixed(2), usable: [0.15, 3] },
  psnr: { name: "PSNR", spread: same, value: same, text: (v) => `${v.toFixed(1)} dB`, usable: [28, 50] },
  bpp: { name: "Bits per pixel", spread: Math.log10, value: (s) => 10 ** s, lowerIsBetter: true, text: (v) => `${v.toPrecision(3)} bits per pixel` },
  ms_per_megapixel: { name: "Encoding time, ms per megapixel", spread: Math.log10, value: (s) => 10 ** s, lowerIsBetter: true, text: speedOf },
};
export const METRICS: Metric[] = ["ssimulacra2", "iw_ssim", "butteraugli", "psnr"];

/** Both spans in spread units, low to high. */
export interface View {
  x: Span;
  y: Span;
}
export type Extent = Partial<Record<AxisKey, Span>>;
export interface Options {
  x: "bpp" | "ms_per_megapixel";
  y: AxisKey;
  /** `format`: a colour family for each format. `encoder`: a colour for each encoder. */
  colorBy: "format" | "encoder";
  /** Drawn heavier, with their names. */
  strong: string[];
  /** Encoders to draw, in the order that gives them their colours. */
  all: string[];
  shown: string[];
  /** Format of each encoder. */
  formats: Record<string, string>;
  /** The lowest and highest of the whole run, so that every chart of one kind has the same axes. By `x`. */
  extent: Record<Options["x"], Extent>;
  /** Unset: everything. */
  view?: View;
}

/** The lowest and highest value on every axis, of the points that can be drawn against each `x`. */
export const extentOf = (points: Point[]): Options["extent"] => ({
  bpp: spans(points),
  ms_per_megapixel: spans(points.filter((p) => p.ms_per_megapixel !== null)),
});
function spans(points: Point[]): Extent {
  const extent: Extent = {};
  for (const key of Object.keys(AXES) as AxisKey[]) {
    const values = points.flatMap((p) => p[key] ?? []);
    if (values.length > 0) extent[key] = [Math.min(...values), Math.max(...values)];
  }
  return extent;
}

const DASHES = ["7 4", "2 4", "10 3 2 3", "1 6", "14 4", "4 2"];

/** An encoder keeps its colour whatever else is drawn. Its other settings share it, dashed. */
export function styleOf(encoder: string, { colorBy, all, formats }: Pick<Options, "colorBy" | "all" | "formats">) {
  const base = baseEncoder(encoder);
  const format = formats[encoder] ?? "";
  const bases = [...new Set(all.filter((e) => colorBy === "encoder" || formats[e] === format).map(baseEncoder))];
  const slot = bases.indexOf(base);
  let color = slot < 8 ? `var(--e${slot + 1})` : "var(--muted)";
  if (colorBy === "format") {
    // The usual encoder comes first and has the format's own colour. The others are
    // shades to both sides of it.
    const step = (Math.ceil(slot / 2) / Math.max(1, Math.floor(bases.length / 2))) * (slot % 2 ? 1 : -1);
    color = slot === 0 ? `var(--${format})` : `oklch(from var(--${format}) calc(l + ${(step * 0.13).toFixed(3)}) c calc(h + ${Math.round(step * 26)}))`;
  }
  const siblings = all.filter((e) => e !== base && baseEncoder(e) === base);
  // More settings than dashes share one; hovering tells them apart.
  return { color, dash: encoder === base ? undefined : DASHES[siblings.indexOf(encoder) % DASHES.length] };
}

/** Round values between two spread ones, no more than fit. */
function axisTicks(axis: Axis, [low, high]: Span, most: number): number[] {
  if (axis.spread === same) return ticks(low, high, most);
  // IW-SSIM is logarithmic in its distance to 1.
  const mirrored = axis === AXES.iw_ssim;
  const ends = [axis.value(low), axis.value(high)].map((v) => (mirrored ? 1 - v : v));
  const [from, to] = [Math.min(...ends), Math.max(...ends)];
  const digits = [[1], [1, 2, 5], [1, 1.5, 2, 3, 4, 5, 7], Array.from({ length: 90 }, (_, i) => 1 + i / 10)];
  let best: number[] = [];
  for (const set of digits) {
    const found: number[] = [];
    for (let power = Math.floor(Math.log10(from)); 10 ** power <= to; power++) {
      for (const digit of set) {
        const v = Number((digit * 10 ** power).toPrecision(3));
        if (v >= from * 0.999 && v <= to * 1.001) found.push(mirrored ? Number((1 - v).toPrecision(6)) : v);
      }
    }
    if (found.length > most && best.length > 1) break;
    best = found;
    if (best.length >= most / 2) break;
  }
  const every = Math.ceil(best.length / most);
  return best.filter((_, i) => i % every === 0);
}

/** Where the plot is inside the drawing. */
export function frame(width: number) {
  const plot = Math.round(Math.min(680, Math.max(380, width * 0.56)));
  return { left: 58, right: width - 14, top: 14, bottom: plot };
}

/** The whole range of an axis: all of the run, and what is drawn. */
function whole(key: AxisKey, extent: Extent, points: Point[]): Span {
  const axis = AXES[key];
  const ends = [...(extent[key] ?? []), ...(axis.always ?? []), ...points.flatMap((p) => p[key] ?? [])].map(axis.spread);
  if (ends.length === 0) return [0, 1];
  const [low, high] = [Math.min(...ends), Math.max(...ends)];
  const room = (high - low || 1) * 0.03;
  // A score cannot be above the best one.
  return [low - room, axis.always?.[1] === axis.value(high) ? high : high + room];
}

const drawable = (p: Point, { x, y }: Options) => p[x] != null && p[y] != null;

export function fullView(options: Options, points: Point[]): View {
  const { x, y, extent } = options;
  const own = points.filter((p) => drawable(p, options));
  return { x: whole(x, extent[x], own), y: whole(y, extent[x], own) };
}

/** Only the qualities people use, and the sizes or times that go with them. */
export function usableView(options: Options, points: Point[]): View {
  const { x, y, shown } = options;
  const [a, b] = AXES[y].usable ?? [0, 0];
  const own = points.filter((p) => shown.includes(p.encoder) && drawable(p, options) && (p[y] ?? 0) >= a && (p[y] ?? 0) <= b);
  if (own.length === 0) return fullView(options, points);
  const xs = own.map((p) => AXES[x].spread(p[x] ?? 0));
  const [low, high] = [Math.min(...xs), Math.max(...xs)];
  const room = (high - low || 1) * 0.05;
  return { x: [low - room, high + room], y: [AXES[y].spread(a), AXES[y].spread(b)] };
}

/** Turns places in the plot into spread values, for zooming to a rectangle. */
export function viewAt(view: View, y: AxisKey, width: number, [x1, x2]: Span, [y1, y2]: Span): View {
  const { left, right, top, bottom } = frame(width);
  const h = scale([left, right], view.x);
  const v = scale(AXES[y].lowerIsBetter ? [top, bottom] : [bottom, top], view.y);
  const sorted = (a: number, b: number): Span => (a < b ? [a, b] : [b, a]);
  return { x: sorted(h(x1), h(x2)), y: sorted(v(y1), v(y2)) };
}

/** The third value of a point, as the area of a circle around it. */
const BUBBLES = {
  bpp: { key: "ms_per_megapixel", grow: 0.6, shown: [10, 100, 1000], text: (v: number) => `${v.toLocaleString("en")} ms`, name: "Circle: encoding time per megapixel" },
  ms_per_megapixel: { key: "bpp", grow: 10, shown: [0.2, 1, 3], text: String, name: "Circle: bits per pixel" },
} as const;

export interface Drawn {
  svg: string;
  /** What a reader cannot see in it, in words. Empty if nothing is missing. */
  note: string;
}

/** Every measured setting: quality against size or time. Up and to the left is better. */
export function pointsChart(points: Point[], options: Options, width: number): Drawn {
  const { x: xKey, y: yKey, strong, shown } = options;
  const [xAxis, yAxis] = [AXES[xKey], AXES[yKey]];
  const view = options.view ?? fullView(options, points);
  const { left, right, top, bottom } = frame(width);
  const x = scale(view.x, [left, right]);
  const y = scale(view.y, yAxis.lowerIsBetter ? [top, bottom] : [bottom, top]);
  const lossless = yKey === "bpp";
  const bubble = lossless ? undefined : BUBBLES[xKey];
  const small = width < 600;
  const radius = (p: Point) => (bubble ? (small ? 0.6 : 1) * bubble.grow * Math.sqrt(p[bubble.key] ?? 0) : 0);

  const body: string[] = [];
  for (const tick of axisTicks(yAxis, view.y, 10)) {
    const at = y(yAxis.spread(tick));
    if (at < top - 1 || at > bottom + 1) continue;
    const zero = tick === 0;
    body.push(
      tag("line", { x1: left, x2: right, y1: at, y2: at, stroke: zero ? "var(--muted)" : "var(--line)" }),
      label(left - 8, at, String(tick).replace("-", "−"), { "text-anchor": "end", class: "tick" }),
    );
  }
  for (const tick of axisTicks(xAxis, view.x, small ? 6 : 12)) {
    const at = x(xAxis.spread(tick));
    if (at < left - 1 || at > right + 1) continue;
    body.push(
      tag("line", { x1: at, x2: at, y1: top, y2: bottom, stroke: "var(--line)" }),
      label(at, bottom + 16, tick.toLocaleString("en"), { "text-anchor": "middle", class: "tick" }),
    );
  }
  body.push(
    label((left + right) / 2, bottom + 36, `← ${xKey === "bpp" ? "smaller files" : "faster"} · ${xAxis.name}${small ? "" : " (logarithmic)"}`, { "text-anchor": "middle", class: "tick" }),
    label(left + 8, top + 10, `↑ ${lossless ? "smaller files" : "better"} · ${yAxis.name}`, { class: "tick" }),
  );

  const inside = (px: number, py: number) => px >= left - 1 && px <= right + 1 && py >= top - 1 && py <= bottom + 1;
  let [outside, untimed, total] = [0, 0, 0];
  const lines = options.all.filter((e) => shown.includes(e)).flatMap((encoder) => {
    const mine = points.filter((p) => p.encoder === encoder && p[yKey] != null);
    total += mine.length;
    untimed += mine.filter((p) => p.ms_per_megapixel === null).length;
    // Along the setting: from the smallest file to the largest.
    const own = mine.filter((p) => drawable(p, options)).sort((a, b) => a.bpp - b.bpp);
    const spots = own.map((p) => ({ p, px: x(xAxis.spread(p[xKey] ?? 1)), py: y(yAxis.spread(p[yKey] ?? 1)) }));
    outside += spots.filter((s) => !inside(s.px, s.py)).length;
    return own.length > 0 ? [{ encoder, own, spots, heavy: strong.includes(encoder), ...styleOf(encoder, options) }] : [];
  });
  // Heavy lines last, so they are on top.
  const stacked = [...lines].sort((a, b) => Number(a.heavy) - Number(b.heavy));
  // The page draws a wide and a narrow one, and each needs its own.
  const clip = `clip-${xKey}-${yKey}-${width}-${options.all.length}-${options.colorBy}`;
  body.push(tag("clipPath", { id: clip }, tag("rect", { x: left, y: top - 1, width: right - left, height: bottom - top + 2 })));

  for (const line of stacked) {
    const path = line.spots.map(({ px, py }, i) => `${i ? "L" : "M"}${px.toFixed(1)} ${py.toFixed(1)}`).join("");
    const name = encoderName(line.encoder);
    const dots = line.spots.flatMap(({ p, px, py }) => {
      if (!inside(px, py)) return [];
      const timed = p.ms_per_megapixel !== null;
      const tip = [
        `${name}, ${p.setting}`,
        formatName(p.format),
        AXES.bpp.text(p.bpp),
        timed ? `Encoding: ${speedOf(p.ms_per_megapixel ?? 0)}` : "Encoding time: not measured",
        ...METRICS.filter((m) => p[m] !== undefined).map((m) => {
          const value = p[m];
          return `${AXES[m].name}: ${value == null ? "identical" : AXES[m].text(value)}`;
        }),
      ];
      const r = line.heavy ? 4 : 3;
      return [
        tag(
          "g",
          { class: "mark", "data-tip": tip.join("\n"), tabindex: line.heavy ? 0 : undefined, "aria-label": tip.join(". ") },
          tag("circle", { cx: px, cy: py, r: 11, fill: "transparent" }),
          bubble && timed ? tag("circle", { cx: px, cy: py, r: radius(p), fill: line.color, "fill-opacity": 0.22, stroke: line.color, "stroke-opacity": 0.6 }) : "",
          timed
            ? tag("circle", { cx: px, cy: py, r, fill: line.color, stroke: "var(--surface)", "stroke-width": 1 })
            : tag("circle", { cx: px, cy: py, r: r - 0.5, fill: "var(--surface)", stroke: line.color, "stroke-width": 1.5 }),
        ),
      ];
    });
    body.push(
      tag(
        "g",
        { class: "line", "data-encoder": line.encoder, "clip-path": `url(#${clip})` },
        tag("path", { d: path, stroke: "transparent", "stroke-width": 12, fill: "none", "data-tip": `${name} (${formatName(line.own[0]?.format ?? "")})` }),
        tag("path", {
          d: path, stroke: line.color, "stroke-width": line.heavy ? 2.5 : 1.5, fill: "none",
          "stroke-dasharray": line.dash, "stroke-linejoin": "round", "pointer-events": "none",
        }),
        ...dots,
      ),
    );
  }

  const halo = { stroke: "var(--surface)", "stroke-width": 4, "stroke-linejoin": "round", "paint-order": "stroke", "pointer-events": "none" } as const;
  let height = bottom + 48;
  if (xKey === "bpp") {
    // The curves rise from the lower left, which leaves the other corner free for the
    // key. A phone has no room there, so the key goes below.
    const values = (line: (typeof lines)[number]) => line.own.map((p) => [p.bpp, p[yKey]].join()).join(";");
    const key = lines
      .filter((l) => l.heavy)
      .filter((l, i, heavy) => heavy.findIndex((other) => values(other) === values(l)) === i)
      .map((l) => ({ ...l, names: [l, ...lines.filter((o) => o !== l && values(o) === values(l))].map((o) => encoderName(o.encoder)).join(" = ") }));
    const longest = Math.max(0, ...key.map((k) => k.names.length));
    const keyLeft = small ? left + 32 : right - 12 - longest * 7.5;
    key.forEach((k, i) => {
      const ky = small ? height + 10 + i * 20 : bottom - 16 - (key.length - 1 - i) * 20;
      body.push(
        tag("line", { x1: keyLeft - 32, x2: keyLeft - 8, y1: ky, y2: ky, stroke: k.color, "stroke-width": 3, "stroke-dasharray": k.dash }),
        label(keyLeft, ky, k.names, { class: "group", ...halo }),
      );
    });
    if (small) height += key.length * 20 + 8;
  } else {
    // By time, most encoders are a point or a short line, so names go next to them. A
    // name keeps away from the dots of others, or it would seem to be theirs.
    const dots = lines.flatMap((l) => l.spots.filter((s) => inside(s.px, s.py)).map((s) => ({ ...s, encoder: l.encoder, r: Math.max(6, radius(s.p)) })));
    const texts: string[] = [];
    const names: { x: number; y: number; w: number }[] = [];
    for (const line of [...lines].sort((a, b) => Number(b.heavy) - Number(a.heavy))) {
      const spot = line.spots.findLast((s) => inside(s.px, s.py));
      if (!spot) continue;
      const name = encoderName(line.encoder);
      const w = name.length * (line.heavy ? 7.4 : 6.8);
      const { px, py } = spot;
      const r = Math.max(6, radius(spot.p)) + 4;
      const places = [[px + r, py], [px - r - w, py]];
      for (const away of [16, 30, 44, 58, 72]) {
        for (const side of [-1, 1]) for (const start of [px - w / 2, px + 6, px - 6 - w]) places.push([start, py + side * (r + away - 8)]);
      }
      const free = places.find(
        ([sx = 0, sy = 0]) =>
          sx > left + 2 && sx + w < right && sy > top + 22 && sy < bottom - 8 &&
          names.every((t) => sx + w < t.x - 4 || sx > t.x + t.w + 4 || Math.abs(sy - t.y) > 15) &&
          dots.every((d) => {
            const room = d.r + (d.encoder === line.encoder ? 2 : 8);
            return sx + w < d.px - room || sx > d.px + room || Math.abs(sy - d.py) > room + 6;
          }),
      );
      // Without room there is no name. The dot still has one when pointed at.
      if (!free) continue;
      const [sx = 0, sy = 0] = free;
      names.push({ x: sx, y: sy, w });
      // Unless it is right beside its dot, a line leads to it.
      if (sy !== py) {
        body.push(tag("line", { x1: px, y1: py, x2: Math.min(sx + w - 4, Math.max(sx + 4, px)), y2: sy + (sy < py ? 7 : -7), stroke: "var(--muted)", "stroke-width": 1, "pointer-events": "none" }));
      }
      texts.push(label(sx, sy, name, { class: line.heavy ? "group" : undefined, ...halo }));
    }
    body.push(...texts);
  }

  if (bubble && lines.some((l) => l.own.some((p) => p[bubble.key] !== null))) {
    let at = left;
    const row = height + 16;
    body.push(label(at, row, bubble.name, { class: "tick" }));
    at += bubble.name.length * 6.4 + 12;
    if (small) at = left;
    const under = small ? row + 26 : row;
    for (const value of bubble.shown) {
      const r = (small ? 0.6 : 1) * bubble.grow * Math.sqrt(value);
      body.push(
        tag("circle", { cx: at + r, cy: under, r, fill: "var(--muted)", "fill-opacity": 0.22, stroke: "var(--muted)", "stroke-opacity": 0.6 }),
        label(at + 2 * r + 5, under, bubble.text(value), { class: "tick" }),
      );
      at += 2 * r + 5 + bubble.text(value).length * (small ? 6 : 7) + (small ? 7 : 14);
    }
    if (xKey === "bpp" && untimed > 0) {
      body.push(
        tag("circle", { cx: at + 4, cy: under, r: 3.5, fill: "var(--surface)", stroke: "var(--muted)", "stroke-width": 1.5 }),
        label(at + 13, under, "not timed", { class: "tick" }),
      );
    }
    height = under + 20;
  }

  const notes = [];
  if (outside > 0) notes.push(`Zoomed in: ${outside} of ${total} points are outside this view.`);
  if (untimed > 0 && xKey === "ms_per_megapixel") notes.push(`${untimed} of ${total} points are not here, because their encoding time was not measured.`);
  return { svg: svg(width, height, `${yAxis.name} against ${xAxis.name.toLowerCase()}`, ...body), note: notes.join(" ") };
}

/** Every encoder in the order of its colours: by format, the usual one first, each followed by its own other settings. */
export function inOrder(points: Point[], usual: string[]) {
  // The lossless encoder of a library is another series, but gets the same colour.
  const isUsual = (e: string) => usual.includes(e.replace("-lossless", ""));
  const formats = Object.fromEntries(points.map((p) => [p.encoder, p.format]));
  const all = Object.keys(formats).sort((a, b) => {
    const [x, y] = [baseEncoder(a), baseEncoder(b)];
    const [f, g] = [a, b].map((e) => FORMAT_ORDER.indexOf(formats[e] ?? "")) as Span;
    return f - g || Number(isUsual(y)) - Number(isUsual(x)) || x.localeCompare(y) || a.length - b.length || a.localeCompare(b);
  });
  return { all, formats };
}
