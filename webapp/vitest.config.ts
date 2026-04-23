/// <reference types="vitest" />
import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react-swc";

export default defineConfig({
  plugins: [react()],
  test: {
    silent: !process.env.CI,
    reporters: process.env.CI
      ? [
          "default",
          [
            "json",
            {
              outputFile: "./test-results/vitest-results.json",
            },
          ],
        ]
      : ["default"],
    globals: true,
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
    include: ["src/**/*.test.{ts,tsx}"],
  },
});
