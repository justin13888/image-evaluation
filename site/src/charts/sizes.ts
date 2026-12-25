import { encoderName, FORMAT_ORDER, formatName, type SizeRow, signed } from "../data.ts";
import { label, scale, svg, tag, ticks } from "./svg.ts";

const METRICS = [
  { key: "ssimulacra2", name: "SSIMULACRA2", color: "var(--series-1)" },
  { key: "iw_ssim", name: "IW-SSIM", color: "var(--series-2)" },
] as const;

const ROW = 34;
const HEADER = 30;
const LEFT = 150;
const VERDICT = 92;

/** File size against a reference at equal quality: a dot per metric with its 95% interval. */
export function sizesChart(rows: SizeRow[], width: number): string {
  const shown = rows.filter((r) => r.ssimulacra2_percent !== null || r.iw_ssim_percent !== null);
  if (shown.length === 0) return "";
  const narrow = width < 560;
  const left = narrow ? 118 : LEFT;
  const right = width - (narrow ? 10 : VERDICT);
  const ends = shown.flatMap((r) =>
    METRICS.flatMap((m) => [r[`${m.key}_low`], r[`${m.key}_high`], r[`${m.key}_percent`]]),
  );
  const values = ends.filter((v) => v !== null);
  const low = Math.min(-10, ...values);
  const high = Math.max(10, ...values);
  const x = scale([low, high], [left + 8, right - 8]);

  const groups = FORMAT_ORDER.map((format) => ({
    format,
    rows: shown
      .filter((r) => r.format === format)
      .sort((a, b) => (a.ssimulacra2_percent ?? Infinity) - (b.ssimulacra2_percent ?? Infinity)),
  })).filter((g) => g.rows.length > 0);

  const top = 26;
  const header = groups.length > 1 ? HEADER : 0;
  const height = top + groups.length * header + shown.length * ROW + 26;
  const bottom = height - 26;
  const body: string[] = [];
  for (const tick of ticks(low, high, narrow ? 4 : 7)) {
    const zero = tick === 0;
    body.push(
      tag("line", {
        x1: x(tick), x2: x(tick), y1: top, y2: bottom,
        stroke: zero ? "var(--muted)" : "var(--line)",
        "stroke-width": zero ? 1.5 : 1,
        "stroke-dasharray": zero ? "6 4" : undefined,
      }),
      label(x(tick), bottom + 14, signed(tick), { "text-anchor": "middle", class: "tick" }),
    );
  }
  body.push(
    label(x(0) - 8, 12, "← smaller files", { "text-anchor": "end", class: "tick" }),
    label(x(0) + 8, 12, "larger →", { class: "tick" }),
  );

  let y = top;
  for (const group of groups) {
    if (header) body.push(label(0, y + header / 2 + 3, formatName(group.format), { class: "group" }));
    y += header;
    for (const row of group.rows) {
      const middle = y + ROW / 2;
      const marks = METRICS.flatMap((m, i) => {
        const at = middle + (i === 0 ? -6 : 6);
        const [value, from, to] = [
          row[`${m.key}_percent`], row[`${m.key}_low`], row[`${m.key}_high`],
        ];
        if (value === null) return [];
        const line =
          from !== null && to !== null
            ? tag("line", {
                x1: x(from), x2: x(to), y1: at, y2: at,
                stroke: m.color, "stroke-width": 2, "stroke-linecap": "round",
              })
            : "";
        return [
          line,
          tag("circle", {
            cx: x(value), cy: at, r: 4.5, fill: m.color,
            stroke: "var(--surface)", "stroke-width": 2,
          }),
        ];
      });
      const tip = METRICS.map((m) => {
        const value = row[`${m.key}_percent`];
        if (value === null) return `${m.name}: not measured at this quality`;
        const [from, to] = [row[`${m.key}_low`], row[`${m.key}_high`]];
        const range = from !== null && to !== null ? ` (${signed(from)} to ${signed(to)})` : "";
        return `${m.name}: ${signed(value)}${range}, ${row[`${m.key}_images`]} photos`;
      });
      tip.unshift(encoderName(row.encoder));
      tip.push(`Tuned on: ${row.tuned_on}`);
      body.push(
        tag(
          "g",
          { class: "mark", tabindex: 0, "data-tip": tip.join("\n"), "aria-label": tip.join(". ") },
          tag("rect", { x: 0, y, width, height: ROW, fill: "transparent", class: "hit" }),
          label(12, middle, encoderName(row.encoder)),
          ...marks,
          narrow ? "" : label(width, middle, VERDICTS[row.verdict], { "text-anchor": "end", class: "tick" }),
        ),
      );
      y += ROW;
    }
  }
  return svg(width, height, "File size compared at equal quality", ...body);
}

const VERDICTS: Record<SizeRow["verdict"], string> = {
  smaller: "smaller",
  larger: "larger",
  "no clear difference": "unclear",
  "too few images": "too few photos",
};

export const sizesLegend = METRICS.map((m) => ({ name: m.name, color: m.color }));
