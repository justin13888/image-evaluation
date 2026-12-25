/** Small helpers for drawing SVG as text, with no DOM. */

const ESCAPES: Record<string, string> = {
  "&": "&amp;",
  "<": "&lt;",
  ">": "&gt;",
  '"': "&quot;",
};
export const escape = (text: string) => text.replace(/[&<>"]/g, (c) => ESCAPES[c] ?? c);

export type Attributes = Record<string, string | number | undefined>;

export function tag(name: string, attributes: Attributes, ...children: string[]): string {
  const text = Object.entries(attributes)
    .filter(([, value]) => value !== undefined)
    .map(([key, value]) => {
      const shown = typeof value === "number" ? Math.round(value * 100) / 100 : escape(String(value));
      return ` ${key}="${shown}"`;
    })
    .join("");
  return `<${name}${text}>${children.join("")}</${name}>`;
}

export const label = (x: number, y: number, content: string, attributes: Attributes = {}) =>
  tag("text", { x, y, "dominant-baseline": "central", ...attributes }, escape(content));

/** Round numbers covering low..high. */
export function ticks(low: number, high: number, count = 5): number[] {
  const rough = (high - low) / count;
  const power = 10 ** Math.floor(Math.log10(rough));
  const step = ([1, 2, 5, 10].find((m) => m * power >= rough) ?? 10) * power;
  const values: number[] = [];
  for (let v = Math.ceil(low / step) * step; v <= high + step / 1e6; v += step) {
    values.push(Math.round(v / step) * step);
  }
  return values;
}

export const scale =
  (from: [number, number], to: [number, number]) =>
  (value: number): number =>
    to[0] + ((value - from[0]) / (from[1] - from[0])) * (to[1] - to[0]);

export function svg(width: number, height: number, title: string, ...body: string[]): string {
  return tag(
    "svg",
    {
      xmlns: "http://www.w3.org/2000/svg",
      viewBox: `0 0 ${width} ${height}`,
      role: "img",
      "aria-label": title,
      class: "chart",
    },
    ...body,
  );
}
