/** Draw one figure as a standalone SVG, for a blog post or slides. */
import { readFileSync, writeFileSync } from "node:fs";
import { extentOf, inOrder, type Options, pointsChart } from "../src/charts/points.ts";
import { losslessChart } from "../src/charts/lossless.ts";
import { qualityChart } from "../src/charts/quality.ts";
import { sizesChart } from "../src/charts/sizes.ts";
import { label, tag } from "../src/charts/svg.ts";
import { baseEncoder, compared, encoderName, formatName, isMain, photos, scoreText, type Site } from "../src/data.ts";

const [name = "", out = "", theme = "light", format = "jpeg"] = process.argv.slice(2);
const data: Site = JSON.parse(readFileSync(new URL("../src/data/run.json", import.meta.url), "utf8"));
const main = data.sizes.filter((r) => isMain(r) && compared(r));
const inFormat = data.sizes_in_format.filter((r) => isMain(r) && r.format === format && compared(r));

/** Every point of the usual settings of one format. */
function points(x: Options["x"]): string {
  const own = data.rate_distortion.filter((p) => p.format === format);
  const { all, formats } = inOrder(own, Object.values(data.usual));
  const shown = all.filter((e) => e === baseEncoder(e));
  const extent = extentOf(data.rate_distortion);
  return pointsChart(own, { x, y: "ssimulacra2", colorBy: "encoder", strong: shown, all, shown, formats, extent }, 860).svg;
}
const figures: Record<string, () => string> = {
  size: () => points("bpp"),
  time: () => points("ms_per_megapixel"),
  sizes: () => sizesChart(main, 860),
  "sizes-in-format": () => sizesChart(inFormat, 860),
  "by-quality": () => qualityChart(data.by_quality.filter((p) => p.format === format), 860),
  lossless: () => losslessChart(data.lossless, data.lossless_checks, 860),
};
const at = scoreText({ metric: "ssimulacra2", score: 70 });
const titles: Record<string, string> = {
  size: `${formatName(format)}: quality against file size`,
  time: `${formatName(format)}: quality against encoding time`,
  sizes: `File size against ${encoderName(main[0]?.against ?? "")} at ${at}`,
  "sizes-in-format": `${formatName(format)}: file size at ${at}`,
  "by-quality": `${formatName(format)}: file size difference as quality rises`,
  lossless: "Smallest lossless size each encoder reached, and its speed",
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
const HEAD = 40;
const FOOT = 34;
const { run } = data;
const preview = run.limits.length > 0 ? "Preview. " : "";
const extras = [
  tag("text", { x: 0, y: 8 - HEAD, "font-weight": 600, "font-size": 17 }, titles[name] ?? ""),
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
