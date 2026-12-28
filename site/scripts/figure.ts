/** Draw one figure as a standalone SVG, for a blog post or slides. */
import { readFileSync, writeFileSync } from "node:fs";
import { losslessChart } from "../src/charts/lossless.ts";
import { qualityChart } from "../src/charts/quality.ts";
import { AGAINST_JPEG, IN_FORMAT } from "../src/charts/axis.ts";
import { speedChart, speedPoints, speedRange } from "../src/charts/speed.ts";
import { sizesChart, sizesLegend } from "../src/charts/sizes.ts";
import { label, tag } from "../src/charts/svg.ts";
import { FORMAT_ORDER, formatName, photos, type RunData, WEB_BAND } from "../src/data.ts";

const [name = "", out = "", theme = "light", format = "jpeg"] = process.argv.slice(2);
const data: RunData = JSON.parse(readFileSync(new URL("../src/data/run.json", import.meta.url), "utf8"));
const inBand = data.sizes.filter((r) => r.band === WEB_BAND && r.series === "main");
const inFormat = data.sizes_in_format.filter((r) => r.band === WEB_BAND && r.format === format && r.series === "main");
const figures: Record<string, () => string> = {
  sizes: () => sizesChart(inBand, 860, { axis: AGAINST_JPEG }),
  "sizes-in-format": () => sizesChart(inFormat, 860, { axis: IN_FORMAT }),
  "by-quality": () => qualityChart(data.by_quality.filter((p) => p.format === format), 860),
  speed: () => speedChart(speedPoints(data, format), speedRange(FORMAT_ORDER.flatMap((f) => speedPoints(data, f))), 860),
  lossless: () => losslessChart(data.lossless, data.lossless_checks, 860),
};
const titles: Record<string, string> = {
  sizes: "File size against libjpeg-turbo at equal quality",
  "sizes-in-format": `${formatName(format)}: file size at equal quality`,
  "by-quality": `${formatName(format)}: file size difference as quality rises`,
  speed: `${formatName(format)}: encoding speed and file size`,
  lossless: "Smallest lossless size each encoder reached",
};
const drawn = figures[name]?.();
if (!drawn || !out || !["light", "dark"].includes(theme)) {
  console.error(`usage: figure ${Object.keys(figures).join("|")} OUT.svg [light|dark] [format]`);
  console.error(drawn === "" ? "This run has no data for that figure." : "");
  process.exit(1);
}
// The page's own stylesheet, with each light-dark() pair settled for one theme.
const css = readFileSync(new URL("../src/styles/global.css", import.meta.url), "utf8");
const pick = theme === "light" ? "$1" : "$2";
const rules = [
  /:root \{[^}]*\}/.exec(css)?.[0].replace(":root", "svg").replace("color-scheme: light dark;", ""),
  ...css.split("\n").filter((line) => /^\.chart (text|\.tick|\.group|\.line \.stroke) \{/.test(line)),
  "svg { font: 13px var(--sans); }",
]
  .join("\n")
  .replace(/light-dark\((#\w+), (#\w+)\)/g, pick);
const box = /viewBox="0 0 (\S+) (\S+)"/.exec(drawn);
const [width, height] = [Number(box?.[1]), Number(box?.[2])];

// On its own, a figure must still say what it shows and where it came from.
const HEAD = name.startsWith("sizes") ? 64 : 40;
const FOOT = 34;
const { run } = data;
const keys = name.startsWith("sizes")
  ? sizesLegend(inBand).flatMap((key, i) => [
      tag("circle", { cx: 5 + i * 130, cy: 34 - HEAD, r: 4.5, fill: key.color }),
      label(16 + i * 130, 34 - HEAD, key.name),
    ])
  : [];
const preview = run.limits.length > 0 ? "Preview. " : "";
const extras = [
  tag("text", { x: 0, y: 8 - HEAD, "font-weight": 600, "font-size": 17 }, titles[name] ?? ""),
  ...keys,
  label(0, height + FOOT - 10, `${preview}${photos(run.images)}, 8-bit sRGB, ${run.date}. imageeval.justinchung.net`, { class: "tick" }),
].join("");
const [x, y, w, h] = [-24, -HEAD - 20, width + 48, height + HEAD + FOOT + 32];
writeFileSync(
  out,
  drawn
    .replace(/viewBox="[^"]*"/, `width="${w}" height="${h}" viewBox="${x} ${y} ${w} ${h}"`)
    .replace(/ (tabindex|data-tip)="[^"]*"/g, "")
    .replace(">", `><style>${rules}</style><rect x="${x}" y="${y}" width="${w}" height="${h}" fill="var(--surface)"/>`)
    .replace(/<\/svg>$/, `${extras}</svg>`),
);
console.log(`✓ ${out}`);
