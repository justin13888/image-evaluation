import { type Band, encoderName, FORMAT_ORDER, formatName, type SizeRow, signed } from "../data.ts";
import { clamp, type SizeAxis, sizeMark, sizeScale, sizeTicks } from "./axis.ts";
import { label, svg, tag } from "./svg.ts";

const METRICS = [
  { key: "ssimulacra2", name: "SSIMULACRA2", color: "var(--series-1)" },
  { key: "iw_ssim", name: "IW-SSIM", color: "var(--series-2)" },
  { key: "butteraugli", name: "Butteraugli", color: "var(--series-3)" },
] as const;

const GAP = 11;
const HEADER = 30;
const LEFT = 150;
const VERDICT = 92;

interface Options {
  axis: SizeAxis;
  /** Draw one encoder per format over these ranges, instead of many over one range. */
  bands?: Band[];
}

/** File size against a reference at equal quality: a dot per metric with its 95% interval. */
export function sizesChart(rows: SizeRow[], width: number, { axis, bands }: Options): string {
  const shown = rows.filter((r) => METRICS.some((m) => r[`${m.key}_percent`] !== null));
  if (shown.length === 0) return "";
  const narrow = width < 560;
  const left = narrow ? 118 : LEFT;
  const right = width - (narrow ? 10 : VERDICT);
  const x = sizeScale(axis, [left + 8, right - 8]);
  const place = (r: SizeRow) =>
    bands ? bands.findIndex((b) => b.name === r.band) : (r.ssimulacra2_percent ?? Infinity);
  const rowName = (r: SizeRow) => (bands ? r.band.charAt(0).toUpperCase() + r.band.slice(1) : encoderName(r.encoder));
  const judged = (r: SizeRow) => METRICS.filter((m) => r[`${m.key}_images`] !== null);
  const tall = (r: SizeRow) => 12 + judged(r).length * GAP;

  const groups = FORMAT_ORDER.map((format) => ({
    format,
    rows: shown.filter((r) => r.format === format).sort((a, b) => place(a) - place(b)),
  })).filter((g) => g.rows.length > 0);

  const top = 26;
  const header = groups.length > 1 || bands ? HEADER : 0;
  const height = top + groups.length * header + shown.reduce((sum, r) => sum + tall(r), 0) + 26;
  const bottom = height - 26;
  const body: string[] = [];
  for (const tick of sizeTicks(axis, narrow ? 20 : 10)) {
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
    if (header) {
      const title = bands ? `${formatName(group.format)}: ${encoderName(group.rows[0]?.encoder ?? "")}` : formatName(group.format);
      body.push(label(0, y + header / 2 + 3, title, { class: "group" }));
    }
    y += header;
    for (const row of group.rows) {
      const size = tall(row);
      const middle = y + size / 2;
      const metrics = judged(row);
      const marks = metrics.flatMap((m, i) => {
        const at = middle + (i - (metrics.length - 1) / 2) * GAP;
        const [value, from, to] = [row[`${m.key}_percent`], row[`${m.key}_low`], row[`${m.key}_high`]];
        if (value === null) return [];
        const line =
          from !== null && to !== null && clamp(axis, value) === value
            ? tag("line", {
                x1: x(from), x2: x(to), y1: at, y2: at,
                stroke: m.color, "stroke-width": 2, "stroke-linecap": "round",
              })
            : "";
        return [line, sizeMark(axis, value, x(value), at, 4.5, m.color)];
      });
      const tip = metrics.map((m) => {
        const value = row[`${m.key}_percent`];
        if (value === null) return `${m.name}: not every encoder reaches this quality`;
        const [from, to] = [row[`${m.key}_low`], row[`${m.key}_high`]];
        const range = from !== null && to !== null ? ` (${signed(from)} to ${signed(to)})` : "";
        return `${m.name}: ${signed(value)}${range}, ${row[`${m.key}_images`]} photos`;
      });
      tip.unshift(bands ? `${encoderName(row.encoder)}, ${row.band}` : encoderName(row.encoder));
      tip.push(`Tuned on: ${row.tuned_on}`);
      if (!row.over_limit.startsWith("0/")) tip.push(`Over the time limit: ${row.over_limit} encodes`);
      body.push(
        tag(
          "g",
          { class: "mark", tabindex: 0, "data-tip": tip.join("\n"), "aria-label": tip.join(". ") },
          tag("rect", { x: 0, y, width, height: size, fill: "transparent", class: "hit" }),
          label(12, middle, rowName(row)),
          ...marks,
          narrow ? "" : label(width, middle, VERDICTS[row.verdict], { "text-anchor": "end", class: "tick" }),
        ),
      );
      y += size;
    }
  }
  return svg(width, height, "File size compared at equal quality", ...body);
}

const VERDICTS: Record<SizeRow["verdict"], string> = {
  smaller: "smaller",
  larger: "larger",
  "no clear difference": "unclear",
  "too few images": "too few photos",
  "over the time limit": "too slow",
};

export const sizesLegend = (rows: SizeRow[]) =>
  METRICS.filter((m) => rows.some((r) => r[`${m.key}_images`] !== null)).map((m) => ({ name: m.name, color: m.color }));
