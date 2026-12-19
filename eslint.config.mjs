import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";

const eslintConfig = defineConfig([
  ...nextVitals,
  ...nextTs,
  // Override default ignores of eslint-config-next.
  globalIgnores([
    // Default ignores of eslint-config-next:
    ".next/**",
    "out/**",
    "build/**",
    "next-env.d.ts",
    // Tài nguyên OCR chép từ node_modules (npm run assets) và kết quả test.
    "public/vendor/**",
    "test-results/**",
    "playwright-report/**",
    // Landing page là dự án Next.js riêng (thư mục landing/, deploy riêng).
    "landing/**",
  ]),
]);

export default eslintConfig;
