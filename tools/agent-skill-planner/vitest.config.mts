import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    environment: "node",
    include: ["lib/**/*.test.ts", "workflows/**/*.test.ts", "app/**/*.test.ts"],
    testTimeout: 20000,
  },
});
