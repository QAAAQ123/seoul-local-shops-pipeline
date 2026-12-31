import { defineConfig } from "vitest/config";

export default defineConfig({
  base: "/seoul-local-shops-pipeline/", // GitHub Pages 주소의 저장소 이름
  build: { target: "esnext" },
  optimizeDeps: { exclude: ["@duckdb/duckdb-wasm"] },
  test: { include: ["tests/unit/**/*.test.js"] },
});
