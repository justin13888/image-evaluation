export type * from "./tables.ts";
import type { CodecRow, Score, SizeRow } from "./tables.ts";

const FORMATS: Record<string, string> = {
  jpeg: "JPEG",
  webp: "WebP",
  avif: "AVIF",
  jxl: "JPEG XL",
  png: "PNG",
};
export const FORMAT_ORDER = ["jpeg", "webp", "avif", "jxl", "png"];
export const formatName = (format: string) => FORMATS[format] ?? format;

/** What follows an @ is a setting of the encoder before it. */
export const baseEncoder = (id: string) => id.split("@")[0] ?? id;

/** `name-encode@setting` is shown as `name (setting)`. */
export function encoderName(id: string): string {
  const [base = id, variant] = id.split("@");
  const name = base.replace(/-(en|de)code$/, "").replace(/-lossless$/, "");
  return variant ? `${name} (${variant})` : name;
}

/** Shown in the encoder comparisons. Faster and slower settings are in the charts of every point. */
export const compared = (row: SizeRow) => row.role !== "speed";

/** How measuring something went, in words. */
export function outcome({ measured, over_limit, failed }: CodecRow, limit: number): string {
  const parts = [];
  if (over_limit > 0) parts.push(`${over_limit} over ${limit} s`);
  if (failed > 0) parts.push(`${failed} failed`);
  if (parts.length === 0) return "✓ all measured";
  return `${measured} measured, ${parts.join(", ")}`;
}

export const METRIC_NAMES: Record<SizeRow["metric"], string> = { ssimulacra2: "SSIMULACRA2", iw_ssim: "IW-SSIM", butteraugli: "Butteraugli" };
type At = Pick<Score, "metric" | "score">;
/** The score that size comparisons start with: "high" quality, by the metric's authors. */
export const isMain = ({ metric, score }: At) => metric === "ssimulacra2" && score === 70;
export const scoreText = ({ metric, score }: At) => `${METRIC_NAMES[metric]} ${score}`;
/** With what its authors call it. */
export const scoreName = (s: Score) => scoreText(s) + (s.name && ` (${s.name})`);
export const capital = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);

export const speedText = (mp: number) =>
  `${mp >= 10 ? Math.round(mp).toLocaleString("en") : mp.toPrecision(2)} MP/s`;

/** An encoding time, both ways round. */
export const speedOf = (ms: number) => `${Number(ms.toPrecision(3)).toLocaleString("en")} ms per megapixel (${speedText(1000 / ms)})`;

export const photos = (n: number) => `${n} photo${n === 1 ? "" : "s"}`;

export const signed = (percent: number) => {
  const whole = Math.round(percent);
  return whole === 0 ? "0%" : `${whole > 0 ? "+" : "−"}${Math.abs(whole)}%`;
};
