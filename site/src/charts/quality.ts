import { encoderName, type QualityPoint, signed } from "../data.ts";
import { clamp, IN_FORMAT, sizeScale, sizeTicks } from "./axis.ts";
import { label, scale, svg, tag } from "./svg.ts";

const TOP = 14;
const BOTTOM = 40;
const LEFT = 46;
/** Names on the SSIMULACRA2 scale. The axis is the same for every format. */
const SCORES = [30, 50, 70, 80, 90];
const [WORST, BEST] = [20, 92];

/** One format: how each encoder's file size compares with the usual one as quality rises. */
export function qualityChart(points: QualityPoint[], width: number, height = 300): string {
  const encoders = [...new Set(points.map((p) => p.encoder))];
  if (encoders.length === 0) return "";
  const right = width - Math.min(150, width * 0.32);
  const x = scale([WORST, BEST], [LEFT, right]);
  const y = sizeScale(IN_FORMAT, [height - BOTTOM, TOP]);
  const body: string[] = [];
  for (const tick of sizeTicks(IN_FORMAT, 20)) {
    const zero = tick === 0;
    body.push(
      tag("line", {
        x1: LEFT, x2: right, y1: y(tick), y2: y(tick),
        stroke: zero ? "var(--muted)" : "var(--line)",
        "stroke-width": zero ? 1.5 : 1,
        "stroke-dasharray": zero ? "6 4" : undefined,
      }),
      label(LEFT - 8, y(tick), signed(tick), { "text-anchor": "end", class: "tick" }),
    );
  }
  for (const score of SCORES) {
    body.push(label(x(score), height - BOTTOM + 16, String(score), { "text-anchor": "middle", class: "tick" }));
  }
  body.push(
    label((LEFT + right) / 2, height - 8, "SSIMULACRA2 (higher is better)", {
      "text-anchor": "middle", class: "tick",
    }),
  );

  const lines = encoders.map((encoder) => {
    const own = points.filter((p) => p.encoder === encoder);
    const last = own[own.length - 1] as QualityPoint;
    return { encoder, own, last, at: y(last.percent) };
  });
  // Names sit at the line ends, spread apart where they would overlap, with a
  // leader line back to the line they belong to.
  const spots = [
    ...lines.map((l) => ({ line: l as (typeof lines)[number] | null, want: l.at, at: l.at })),
    { line: null, want: y(0), at: y(0) },
  ].sort((a, b) => a.want - b.want);
  const gap = 16;
  for (let i = 1; i < spots.length; i++) {
    const [above, here] = [spots[i - 1], spots[i]];
    if (above && here) here.at = Math.max(here.at, above.at + gap);
  }
  const overflow = Math.max(0, (spots.at(-1)?.at ?? 0) - (height - BOTTOM));
  for (let i = spots.length - 1, limit = height - BOTTOM; i >= 0 && overflow > 0; i--) {
    const spot = spots[i];
    if (!spot) continue;
    spot.at = Math.min(spot.at, limit);
    limit = spot.at - gap;
  }
  for (const { line, want, at } of spots) {
    const leader = tag("path", {
      d: `M${right + 3} ${want}L${right + 14} ${at}`, stroke: "var(--line)", fill: "none",
    });
    if (!line) {
      const against = points[0]?.against ?? "";
      body.push(leader, label(right + 18, at, encoderName(against), { class: "tick" }));
      continue;
    }
    const path = line.own.map((p, i) => `${i ? "L" : "M"}${x(p.ssimulacra2).toFixed(1)} ${y(p.percent).toFixed(1)}`).join("");
    const picks = SCORES.map((q) => line.own.find((p) => p.ssimulacra2 === q)).filter((p) => p !== undefined);
    const extreme = Math.max(...line.own.map((p) => p.percent));
    const beyond = clamp(IN_FORMAT, extreme) === extreme ? "" : ` (up to ${signed(extreme)})`;
    const tip = [
      encoderName(line.encoder),
      ...picks.map((p) => `At ${p.ssimulacra2}: ${signed(p.percent)}`),
      `${line.last.images} photos`,
    ];
    body.push(
      tag(
        "g",
        { class: "mark line", tabindex: 0, "data-tip": tip.join("\n"), "aria-label": tip.join(". ") },
        tag("path", { d: path, stroke: "transparent", "stroke-width": 16, fill: "none", class: "hit" }),
        tag("path", {
          d: path, class: "stroke", fill: "none", "stroke-width": 2,
          "stroke-linejoin": "round", "stroke-linecap": "round",
        }),
        leader,
        label(right + 18, at, encoderName(line.encoder) + beyond),
      ),
    );
  }
  return svg(width, height, "File size against the format's usual encoder, by quality", ...body);
}
