// @ts-check
import { defineConfig } from "astro/config";

export default defineConfig({
  site: "https://imageeval.justinchung.net",
  // Pages are complete without JavaScript; the only script adds tooltips.
  build: { inlineStylesheets: "auto" },
});
