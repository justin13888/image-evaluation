import { signed } from "../data.ts";
import { label, tag, ticks } from "./svg.ts";

/** A file size axis in percent that holds every value drawn, and no difference. Nothing is cut off. */
export function sizeAxis(values: number[], count: number) {
  const [low, high] = [Math.min(0, ...values), Math.max(0, ...values)];
  const room = Math.max(2, (high - low) * 0.04);
  const range: [number, number] = [low - room, high + room];
  return { range, ticks: ticks(range[0], range[1], count) };
}

/** A line of the grid with its value. The one at no difference stands out. */
export function sizeLine(tick: number, line: { x1: number; x2: number; y1: number; y2: number }, at: { x: number; y: number; anchor: string }): string {
  const zero = tick === 0;
  return (
    tag("line", { ...line, stroke: zero ? "var(--muted)" : "var(--line)", "stroke-width": zero ? 1.5 : 1, "stroke-dasharray": zero ? "6 4" : undefined }) +
    label(at.x, at.y, signed(tick), { "text-anchor": at.anchor, class: "tick" })
  );
}
