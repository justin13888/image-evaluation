import { capital, encoderName, FORMAT_ORDER, formatName, METRIC_NAMES, type Score, scoreText, type SizeRow, signed } from "../data.ts";
import { sizeAxis, sizeLine } from "./axis.ts";
import { label, scale, svg, tag } from "./svg.ts";

const ROW = 26;
const HEADER = 30;
const VERDICT = 118;

interface Options {
  /** With it: one encoder per format, at each of these scores. Without: many encoders at one score. */
  scores?: Score[];
}

/** File size against a reference at one exact score: a dot with its 95% interval. */
export function sizesChart(rows: SizeRow[], width: number, { scores }: Options = {}): string {
  if (!rows.some((r) => r.percent !== null)) return "";
  const narrow = width < 560;
  const right = width - (narrow ? 12 : VERDICT);
  const place = (r: SizeRow) => (scores ? scores.findIndex((s) => s.metric === r.metric && s.score === r.score) : (r.percent ?? Infinity));
  const nameOf = (r: SizeRow) => (scores ? `${METRIC_NAMES[r.metric]} ${r.score}` : encoderName(r.encoder));
  // Room for the longest name.
  const left = 20 + 6.7 * Math.max(...rows.map((r) => nameOf(r).length));
  const axis = sizeAxis(rows.flatMap((r) => [r.percent, r.low, r.high].filter((v) => v !== null)), narrow ? 4 : 9);
  const x = scale(axis.range, [left + 8, right - 8]);
  const groups = FORMAT_ORDER.map((format) => ({
    format,
    rows: rows.filter((r) => r.format === format).sort((a, b) => place(a) - place(b)),
  })).filter((g) => g.rows.length > 0);

  const top = 26;
  const header = groups.length > 1 || scores ? HEADER : 0;
  const height = top + groups.length * header + rows.length * ROW + 26;
  const bottom = height - 26;
  const body = axis.ticks.map((tick) => sizeLine(tick, { x1: x(tick), x2: x(tick), y1: top, y2: bottom }, { x: x(tick), y: bottom + 14, anchor: "middle" }));
  body.push(
    label(x(0) - 8, 12, "← smaller files", { "text-anchor": "end", class: "tick" }),
    label(x(0) + 8, 12, "larger →", { class: "tick" }),
  );

  let y = top;
  for (const group of groups) {
    if (header) {
      const title = scores ? `${formatName(group.format)}: ${encoderName(group.rows[0]?.encoder ?? "")}` : formatName(group.format);
      body.push(label(0, y + header / 2 + 3, title, { class: "group" }));
    }
    y += header;
    for (const row of group.rows) {
      const { percent, low, high } = row;
      const middle = y + ROW / 2;
      const color = "var(--series-1)";
      const says = verdictText(row);
      const tip = [
        encoderName(row.encoder),
        `At ${scoreText(row)}`,
        percent === null ? capital(says) : `${signed(percent)} against ${encoderName(row.against)}${low !== null && high !== null ? ` (${signed(low)} to ${signed(high)})` : ""}`,
        `${row.images} photos`,
        `Tuned on: ${row.tuned_on}`,
      ];
      if (!row.over_limit.startsWith("0/")) tip.push(`Over the time limit: ${row.over_limit} encodes`);
      body.push(
        tag(
          "g",
          { class: "mark", tabindex: 0, "data-tip": tip.join("\n"), "aria-label": tip.join(". ") },
          tag("rect", { x: 0, y, width, height: ROW, fill: "transparent", class: "hit" }),
          label(12, middle, nameOf(row)),
          low !== null && high !== null ? tag("line", { x1: x(low), x2: x(high), y1: middle, y2: middle, stroke: color, "stroke-width": 2, "stroke-linecap": "round" }) : "",
          percent !== null ? tag("circle", { cx: x(percent), cy: middle, r: 5, fill: color, stroke: "var(--surface)", "stroke-width": 2 }) : "",
          narrow && percent !== null ? "" : label(width, middle, says, { "text-anchor": "end", class: "tick" }),
        ),
      );
      y += ROW;
    }
  }
  return svg(width, height, "File size compared at equal quality", ...body);
}

/** What is said next to a row. */
function verdictText({ verdict, percent }: SizeRow): string {
  if (verdict === "over the time limit") return "too slow";
  if (verdict === "too few images") return percent === null ? "does not reach it" : "too few photos";
  return verdict === "no clear difference" ? "unclear" : verdict;
}
