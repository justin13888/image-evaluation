import { encoderName, formatName, type LosslessCheck, type LosslessRow, speedOf, speedText } from "../data.ts";
import { label, scale, svg, tag, ticks } from "./svg.ts";

const ROW = 28;
const LEFT = 220;

/** The smallest result of every lossless encoder that kept every pixel, as bits per pixel, and its speed. */
export function losslessChart(rows: LosslessRow[], checks: LosslessCheck[], width: number): string {
  const best = new Map<string, LosslessRow>();
  for (const row of rows) {
    const known = best.get(row.encoder);
    if (row.verdict === "identical" && row.bpp !== null && (!known || row.bpp < (known.bpp ?? Infinity))) best.set(row.encoder, row);
  }
  const shown = [...best.values()].sort((a, b) => (a.bpp ?? 0) - (b.bpp ?? 0));
  if (shown.length === 0) return "";
  const left = width < 560 ? 150 : LEFT;
  const right = width - 130;
  const high = Math.max(...shown.map((r) => r.bpp ?? 0));
  const x = scale([0, high], [left, right]);
  const height = shown.length * ROW + 40;
  const body = ticks(0, high, 5).flatMap((tick) => [
    tag("line", { x1: x(tick), x2: x(tick), y1: 0, y2: height - 36, stroke: "var(--line)" }),
    label(x(tick), height - 24, String(tick), { "text-anchor": "middle", class: "tick" }),
  ]);
  body.push(
    label((left + right) / 2, height - 7, "Bits per pixel (lower is better)", {
      "text-anchor": "middle", class: "tick",
    }),
  );
  shown.forEach((row, i) => {
    const [y, end] = [i * ROW, x(row.bpp ?? 0)];
    const value = (row.bpp ?? 0).toFixed(2);
    const check = checks.find((c) => c.encoder === row.encoder);
    const passed = check?.identical === check?.files;
    const slow = check?.over_limit ? [`${check.over_limit} files took too long and are left out`] : [];
    const time = row.ms_per_megapixel;
    const says = !passed ? "✗ not lossless" : time === null ? "not timed" : speedText(1000 / time);
    const tip = [encoderName(row.encoder), `${value} bits per pixel`, time === null ? "Encoding time: not measured" : `Encoding: ${speedOf(time)}`, `Setting: ${row.setting}`, `${row.images} photos`, `Identical after decoding: ${check?.identical} of ${check?.files} files`, ...slow];
    const [top, tall] = [y + 6, ROW - 12];
    body.push(
      tag(
        "g",
        { class: "mark", tabindex: 0, "data-tip": tip.join("\n"), "aria-label": tip.join(". ") },
        tag("rect", { x: 0, y, width, height: ROW, fill: "transparent", class: "hit" }),
        label(0, y + ROW / 2, encoderName(row.encoder)),
        label(left - 10, y + ROW / 2, formatName(row.format), { "text-anchor": "end", class: "tick" }),
        tag("path", {
          d: `M${left} ${top}H${end - 4}a4 4 0 0 1 4 4v${tall - 8}a4 4 0 0 1 -4 4H${left}z`,
          fill: "var(--series-1)",
        }),
        label(end + 6, y + ROW / 2, value, { class: "tick" }),
        label(width, y + ROW / 2, says, { "text-anchor": "end", class: passed ? "tick" : "bad" }),
      ),
    );
  });
  return svg(width, height, "Lossless file size by encoder", ...body);
}
