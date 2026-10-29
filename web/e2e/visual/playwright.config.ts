import { defineConfig, devices } from "@playwright/test";
import path from "node:path";
import { fileURLToPath } from "node:url";

const directory = path.dirname(fileURLToPath(import.meta.url));

export default defineConfig({
  testDir: directory,
  testMatch: ["**/*.spec.ts"],
  fullyParallel: true,
  reporter: [["list"]],
  use: {
    ...devices["Desktop Chrome"],
    viewport: { width: 390, height: 844 },
  },
  expect: {
    toHaveScreenshot: {
      maxDiffPixelRatio: 0.01,
      animations: "disabled",
    },
  },
  webServer: {
    command: "npx next build guest && npx next start guest -p 3000",
    cwd: path.resolve(directory, "../.."),
    port: 3000,
    reuseExistingServer: false,
    timeout: 180_000,
  },
});
