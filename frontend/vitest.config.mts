import path from "node:path";

import { defineConfig } from "vitest/config";

// Unit tests for pure frontend logic (validation, security helpers). UI flows are covered by the
// e2e suites in scripts/. Coverage (lcov) is uploaded to SonarQube by the CI pipeline.
export default defineConfig({
  resolve: {
    alias: {
      "@": path.resolve(__dirname),
      // "server-only" throws outside a React Server environment; irrelevant for unit tests.
      "server-only": path.resolve(__dirname, "tests/server-only-stub.ts"),
    },
  },
  test: {
    include: ["tests/**/*.test.ts"],
    environment: "node",
    coverage: {
      provider: "v8",
      include: ["lib/seo.ts", "lib/security-headers.ts", "lib/auth-config.ts", "lib/validation/**"],
      reporter: ["text-summary", "lcov"],
      reportsDirectory: "coverage",
      thresholds: { lines: 80, functions: 80, branches: 70 },
    },
  },
});
