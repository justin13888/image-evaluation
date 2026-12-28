export interface SizeRow {
  encoder: string;
  format: string;
  series: "main" | "effort";
  tuned_on: string;
  against: string;
  band: string;
  verdict: "smaller" | "larger" | "no clear difference" | "too few images";
  ssimulacra2_percent: number | null;
  ssimulacra2_low: number | null;
  ssimulacra2_high: number | null;
  ssimulacra2_images: string;
  iw_ssim_percent: number | null;
  iw_ssim_low: number | null;
  iw_ssim_high: number | null;
  iw_ssim_images: string;
  butteraugli_percent: number | null;
  butteraugli_low: number | null;
  butteraugli_high: number | null;
  butteraugli_images: string | null;
}
export interface Band {
  name: string;
  low: number;
  high: number;
  metrics: string[];
}
export interface Photo {
  camera: string;
  file: string;
  sensor?: string;
  cfa?: string;
  iso?: number;
  recording?: string;
  scene?: string;
}
export interface SpeedRow {
  codec: string;
  format: string;
  operation: "encode" | "decode";
  setting: string;
  megapixels_per_second: number;
  spread_percent: number;
  bytes_per_pixel: number | null;
  images: number;
}
export type Metric = "ssimulacra2" | "iw_ssim" | "butteraugli" | "psnr";
export interface RdPoint extends Record<Metric, number | null> {
  photo: string;
  encoder: string;
  format: string;
  setting: string;
  bpp: number;
}
export interface QualityPoint {
  encoder: string;
  format: string;
  against: string;
  ssimulacra2: number;
  percent: number;
  images: string;
}
export interface LosslessRow {
  encoder: string;
  format: string;
  setting: string;
  verdict: "identical" | "pixels changed" | "failed";
  identical: string;
  bpp: number | null;
  images: string;
}
export interface LosslessCheck {
  encoder: string;
  format: string;
  files: number;
  identical: number;
  pixels_changed: number;
  failed: number;
}
export interface DecoderRow {
  decoder: string;
  format: string;
  input: "lossless" | "lossy";
  verdict: "exact" | "differs, as the format allows" | "not checked" | "wrong pixels" | "failed";
  exact: string | null;
  largest_rgb_difference: number | null;
  lowest_psnr: number | null;
}
export interface RunData {
  run: {
    dataset: string;
    dataset_description: string;
    dataset_homepage: string;
    dataset_license: string;
    processing: string[];
    photos: Photo[];
    images: number;
    image_names: string[];
    measurements: number;
    date: string;
    commit: string;
    cpu: string;
    virtual_machine: boolean | null;
    libraries: Record<string, string>;
    limits: string[];
  };
  bands: Band[];
  targets: Record<string, { tuned_on: string; evidence: string }>;
  rate_distortion: RdPoint[];
  sizes: SizeRow[];
  sizes_in_format: SizeRow[];
  by_quality: QualityPoint[];
  lossless: LosslessRow[];
  lossless_checks: LosslessCheck[];
  speed: SpeedRow[];
  decoders: DecoderRow[];
}

const FORMATS: Record<string, string> = {
  jpeg: "JPEG",
  webp: "WebP",
  avif: "AVIF",
  jxl: "JPEG XL",
  png: "PNG",
};
export const FORMAT_ORDER = ["jpeg", "webp", "avif", "jxl", "png"];
export const formatName = (format: string) => FORMATS[format] ?? format;

/** What most software already uses for each format. */
export const USUAL = ["mozjpeg-encode", "libwebp-encode", "libavif-encode", "libjxl-encode"];
/** `jpegli-encode@xyb` is a setting of `jpegli-encode`. */
export const baseEncoder = (id: string) => id.split("@")[0] ?? id;

/** `jpegli-encode@xyb` is shown as `jpegli (xyb)`. */
export function encoderName(id: string): string {
  const [base = id, variant] = id.split("@");
  const name = base.replace(/-(en|de)code$/, "").replace(/-lossless$/, "");
  return variant ? `${name} (${variant})` : name;
}

/** The range of the results a reader should look at first: photos on the web. */
export const WEB_BAND = "high to very high";
/** `(70 to 80)` */
export const scores = (band: Band) => `${band.low} to ${band.high}`;
export const capital = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);

export const speedText = (mp: number) =>
  `${mp >= 10 ? Math.round(mp).toLocaleString("en") : mp.toPrecision(2)} MP/s`;

export const photos = (n: number) => `${n} photo${n === 1 ? "" : "s"}`;

export const signed = (percent: number) => {
  const whole = Math.round(percent);
  return whole === 0 ? "0%" : `${whole > 0 ? "+" : "−"}${Math.abs(whole)}%`;
};
