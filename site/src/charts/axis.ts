import { signed } from "../data.ts";
import { label, scale, tag } from "./svg.ts";

/**
 * File size axes, in percent. They are fixed: every chart of one kind has the same
 * one, so distances can be compared between formats and between runs. What lies
 * beyond an end is drawn at the end, as an arrow with its value.
 */
export interface SizeAxis {
  low: number;
  high: number;
}
/** Against libjpeg-turbo, where newer formats are far ahead. */
export const AGAINST_JPEG: SizeAxis = { low: -70, high: 40 };
/** Against the usual encoder of the same format. */
export const IN_FORMAT: SizeAxis = { low: -40, high: 40 };

export const clamp = (axis: SizeAxis, percent: number) => Math.min(axis.high, Math.max(axis.low, percent));

export function sizeTicks(axis: SizeAxis, step: number): number[] {
  const values: number[] = [];
  for (let v = axis.low; v <= axis.high; v += step) values.push(v);
  return values.includes(0) ? values : [...values, 0];
}

export const sizeScale = (axis: SizeAxis, to: [number, number]) => {
  const at = scale([axis.low, axis.high], to);
  return (percent: number) => at(clamp(axis, percent));
};

/** A dot, or an arrow with the value if it lies beyond the axis. */
export function sizeMark(axis: SizeAxis, percent: number, x: number, y: number, r: number, color: string): string {
  if (clamp(axis, percent) === percent) {
    return tag("circle", { cx: x, cy: y, r, fill: color, stroke: "var(--surface)", "stroke-width": 2 });
  }
  const way = percent > axis.high ? 1 : -1;
  return (
    tag("path", { d: `M${x + 6 * way} ${y}L${x - 3 * way} ${y - 5}V${y + 5}z`, fill: color }) +
    label(x - 8 * way, y, signed(percent), { "text-anchor": way > 0 ? "end" : "start", class: "tick" })
  );
}
