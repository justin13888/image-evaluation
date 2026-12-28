import { encoderName, type SpeedRow, speedText } from "../data.ts";
import { label, scale, svg, tag } from "./svg.ts";

const ROW = 28;

/** Speed of each codec as bars, fastest first. `fastest` is of all formats, so bars compare across charts. */
export function speedBars(rows: SpeedRow[], fastest: number, width: number): string {
  if (rows.length === 0) return "";
  const shown = [...rows].sort((a, b) => b.megapixels_per_second - a.megapixels_per_second);
  const left = width < 560 ? 104 : 150;
  const x = scale([0, fastest], [left, width - 84]);
  const body = shown.map((row, i) => {
    const y = i * ROW;
    const end = Math.max(left + 4, x(row.megapixels_per_second));
    const [top, tall] = [y + 6, ROW - 12];
    const name = encoderName(row.codec);
    const tip = [name, speedText(row.megapixels_per_second), `Varies by up to ${row.spread_percent.toFixed(1)}%`];
    if (row.bytes_per_pixel !== null) tip.push(`Peak memory: ${row.bytes_per_pixel.toFixed(1)} bytes per pixel`);
    return tag(
      "g",
      { class: "mark", tabindex: 0, "data-tip": tip.join("\n"), "aria-label": tip.join(". ") },
      tag("rect", { x: 0, y, width, height: ROW, fill: "transparent", class: "hit" }),
      label(0, y + ROW / 2, name),
      tag("path", {
        d: `M${left} ${top}H${end - 4}a4 4 0 0 1 4 4v${tall - 8}a4 4 0 0 1 -4 4H${left}z`,
        fill: "var(--series-1)",
      }),
      label(end + 6, y + ROW / 2, speedText(row.megapixels_per_second), { class: "tick" }),
    );
  });
  return svg(width, shown.length * ROW, "Decoding speed", ...body);
}
