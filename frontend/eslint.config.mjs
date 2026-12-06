import { dirname } from "path";
import { fileURLToPath } from "url";
import { FlatCompat } from "@eslint/eslintrc";
import boundaries from "eslint-plugin-boundaries";

const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);

const compat = new FlatCompat({
  baseDirectory: __dirname,
});

// Feature-sliced layers: app -> features -> entities | stores | shared.
// A feature never imports another feature.
const eslintConfig = [
  ...compat.extends("next/core-web-vitals", "next/typescript"),
  {
    files: ["src/**/*.{ts,tsx}"],
    plugins: { boundaries },
    settings: {
      "import/resolver": {
        typescript: { alwaysTryTypes: true, project: "./tsconfig.json" },
      },
      "boundaries/elements": [
        { type: "app", pattern: "src/app" },
        { type: "feature", pattern: "src/features/*", capture: ["featureName"] },
        { type: "entities", pattern: "src/entities" },
        { type: "stores", pattern: "src/stores" },
        { type: "shared", pattern: "src/shared" },
      ],
    },
    rules: {
      "boundaries/no-unknown-files": "error",
      "boundaries/dependencies": [
        "error",
        {
          default: "disallow",
          policies: [
            {
              from: { element: { type: "app" } },
              allow: { to: { element: { types: ["app", "feature", "entities", "stores", "shared"] } } },
            },
            {
              from: { element: { type: "feature" } },
              allow: { to: { element: { types: ["entities", "stores", "shared"] } } },
            },
            {
              from: { element: { type: "stores" } },
              allow: { to: { element: { types: ["stores", "entities", "shared"] } } },
            },
            {
              from: { element: { type: "shared" } },
              allow: { to: { element: { types: ["shared", "entities"] } } },
            },
            {
              from: { element: { type: "entities" } },
              allow: { to: { element: { types: ["entities"] } } },
            },
          ],
        },
      ],
    },
  },
  {
    ignores: [
      "node_modules/**",
      ".next/**",
      "out/**",
      "build/**",
      "coverage/**",
      "playwright-report/**",
      "test-results/**",
      "next-env.d.ts",
    ],
  },
];

export default eslintConfig;
