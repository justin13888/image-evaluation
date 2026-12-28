// Written by ./bench docs from bench_lib/analysis/columns.py. Do not edit.
export interface SizeRow {
  encoder: string;
  format: string;
  role: "usual" | "variant" | "speed" | "recommended";
  tuned_on: string;
  against: string;
  band: string;
  verdict: "smaller" | "larger" | "no clear difference" | "too few images" | "over the time limit";
  over_limit: string;
  judged_by: string;
  ssimulacra2_percent: number | null;
  ssimulacra2_low: number | null;
  ssimulacra2_high: number | null;
  ssimulacra2_images: string | null;
  iw_ssim_percent: number | null;
  iw_ssim_low: number | null;
  iw_ssim_high: number | null;
  iw_ssim_images: string | null;
  butteraugli_percent: number | null;
  butteraugli_low: number | null;
  butteraugli_high: number | null;
  butteraugli_images: string | null;
}
export interface QualityPoint {
  encoder: string;
  format: string;
  against: string;
  ssimulacra2: number;
  percent: number;
  images: string;
}
export interface RdPoint {
  photo: string;
  encoder: string;
  format: string;
  setting: string;
  bpp: number;
  ssimulacra2: number;
  iw_ssim: number;
  butteraugli: number;
  psnr: number | null;
}
export interface SpeedRow {
  codec: string;
  format: string;
  operation: "encode" | "decode";
  role: "usual" | "variant" | "speed" | "recommended";
  lossless: boolean | null;
  setting: string;
  verdict: "timed" | "failed" | "over the time limit";
  megapixels_per_second: number | null;
  spread_percent: number | null;
  bytes_per_pixel: number | null;
  images: string;
}
export interface LosslessRow {
  encoder: string;
  format: string;
  setting: string;
  verdict: "identical" | "pixels changed" | "failed" | "over the time limit";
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
  over_limit: number;
}
export interface DecoderRow {
  decoder: string;
  format: string;
  input: "lossless" | "lossy";
  verdict: "exact" | "differs, as the format allows" | "wrong pixels" | "failed" | "over the time limit";
  exact: string;
  largest_rgb_difference: number | null;
  lowest_psnr: number | null;
}
export interface CodecRow {
  name: string;
  codec: string;
  format: string;
  operation: "encode" | "decode";
  role: "usual" | "variant" | "speed" | "recommended";
  lossless: boolean | null;
  settings: string;
  varies: string;
  about: string;
  source: string;
  tuned_on: string | null;
  tuned_on_source: string | null;
  measured: number;
  over_limit: number;
  failed: number;
}
export interface ResultRow {
  encoder: string;
  format: string;
  setting: string;
  settings: string;
  photo: string;
  megapixels: number | null;
  lossless: boolean;
  bytes: number | null;
  bpp: number | null;
  ssimulacra2: number | null;
  iw_ssim: number | null;
  butteraugli: number | null;
  psnr: number | null;
  error: string | null;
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
  sensor: string | null;
  cfa: string | null;
  iso: number | null;
  recording: string | null;
  scene: string | null;
}
export interface Run {
  dataset: string;
  dataset_description: string;
  dataset_homepage: string | null;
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
  limit_s: number;
  libraries: Record<string, string>;
  limits: string[];
}
export interface Site {
  run: Run;
  bands: Band[];
  usual: Record<string, string>;
  codecs: CodecRow[];
  rate_distortion: RdPoint[];
  sizes: SizeRow[];
  sizes_in_format: SizeRow[];
  by_quality: QualityPoint[];
  lossless: LosslessRow[];
  lossless_checks: LosslessCheck[];
  speed: SpeedRow[];
  decoders: DecoderRow[];
}
