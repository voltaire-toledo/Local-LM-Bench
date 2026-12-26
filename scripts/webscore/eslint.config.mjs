import sonarjs from "eslint-plugin-sonarjs";
import security from "eslint-plugin-security";
import globals from "globals";
import js from "@eslint/js";

export default [
  js.configs.recommended,
  sonarjs.configs.recommended,
  security.configs.recommended,
  {
    languageOptions: { sourceType: "script", globals: globals.browser },
    rules: { "no-eval": "error", complexity: ["warn", 10], "sonarjs/cognitive-complexity": ["warn", 15], "max-depth": ["warn", 4] },
  },
];
