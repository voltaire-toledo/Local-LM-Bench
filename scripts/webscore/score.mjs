// Score generated pages: node score.mjs <results/web folder>. Appends to <folder>/scores.jsonl.
// Pages are untrusted: all network access is blocked while they run.
import { readFileSync, appendFileSync, mkdirSync } from "node:fs";
import { resolve, join, dirname } from "node:path";
import { pathToFileURL, fileURLToPath } from "node:url";
import { spawnSync } from "node:child_process";
import { writeFileSync } from "node:fs";
import { chromium } from "playwright";
import AxeBuilder from "@axe-core/playwright";
import { ESLint } from "eslint";
import { HtmlValidate } from "html-validate";
import stylelint from "stylelint";

// BENCH_TESTS points at another hidden-test module (for suites kept outside this repo).
const { tests } = await import(process.env.BENCH_TESTS ? pathToFileURL(resolve(process.env.BENCH_TESTS)).href : "./tests.mjs");
const here = dirname(fileURLToPath(import.meta.url));
const root = resolve(process.argv[2] ?? "../../results/web");
const inline = (html, tag) =>
  [...html.matchAll(new RegExp(`<${tag}\\b[^>]*>([\\s\\S]*?)</${tag}>`, "gi"))].map((m) => m[1]).join("\n");

async function lintJs(code) {
  const eslint = new ESLint({ cwd: here });
  const [res] = await eslint.lintText(code, { filePath: join(here, "page.js") });
  const count = (re) => res.messages.filter((m) => re.test(m.ruleId ?? "")).length;
  return {
    errors: res.errorCount, warnings: res.warningCount, security: count(/^security\//),
    complexity: count(/complexity|max-depth/), lines: code.split("\n").length,
  };
}

function semgrep(code, file) {
  writeFileSync(file, code);
  const r = spawnSync(process.env.SEMGREP ?? "semgrep", ["scan", "--config", "p/javascript", "--json", "--metrics=off", file], {
    encoding: "utf8",
    env: { ...process.env, PYTHONUTF8: "1", PATH: `${dirname(process.env.SEMGREP ?? "")};${process.env.PATH}` },
  });
  try { return JSON.parse(r.stdout).results.length; } catch { return null; }
}

async function browse(browser, file, task, shots) {
  const out = { pageErrors: 0, externalRequests: 0 };
  for (const [name, width, scheme] of [["desktop", 1440, "light"], ["mobile", 360, "dark"]]) {
    const context = await browser.newContext({ viewport: { width, height: 900 }, colorScheme: scheme });
    await context.route(/^(?!file:)/, (route) => { out.externalRequests += 1; return route.abort(); });
    const page = await context.newPage();
    page.setDefaultTimeout(5000);
    page.on("pageerror", () => { out.pageErrors += 1; });
    await page.goto(pathToFileURL(file).href);
    await page.screenshot({ path: `${shots}-${name}.png`, fullPage: true });
    out[`${name}Overflow`] = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
    out[`${name}Axe`] = (await new AxeBuilder({ page }).analyze()).violations.map((v) => v.id);
    if (name === "desktop" && tests[task]) out.tests = await tests[task](page);
    await context.close();
  }
  return out;
}

const records = readFileSync(join(root, "generations.jsonl"), "utf8").trim().split("\n").map(JSON.parse);
const browser = await chromium.launch();
mkdirSync(join(root, "shots"), { recursive: true });
for (const rec of records.filter((r) => r.file)) {
  const file = join(root, rec.file);
  const html = readFileSync(file, "utf8");
  const shots = join(root, "shots", rec.file.replace(/[/\\]/g, "__").replace(/\.html$/, ""));
  const score = { file: rec.file, task: rec.task, model: rec.model, rep: rec.rep, bytes: html.length };
  try {
    score.js = await lintJs(inline(html, "script"));
    score.semgrep = semgrep(inline(html, "script"), `${shots}.js`);
    score.html = (await new HtmlValidate({ extends: ["html-validate:recommended"] }).validateString(html)).errorCount;
    const css = await stylelint.lint({ code: inline(html, "style"), config: { extends: ["stylelint-config-standard"] }, configBasedir: here });
    score.css = css.results[0].warnings.length;
    Object.assign(score, await browse(browser, file, rec.task, shots));
  } catch (e) {
    score.error = String(e).slice(0, 300);
  }
  appendFileSync(join(root, "scores.jsonl"), `${JSON.stringify(score)}\n`);
  console.log(rec.file, score.error ?? `tests ${score.tests?.passed ?? "-"}/${score.tests?.total ?? "-"}`);
}
await browser.close();
