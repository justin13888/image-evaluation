import type { Site } from "./data.ts";
import json from "./data/run.json";

export const data = json as unknown as Site;
export const REPO = "https://github.com/justin13888/image-evaluation";
