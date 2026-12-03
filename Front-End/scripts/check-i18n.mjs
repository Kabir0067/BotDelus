// Fails if any t("key") used in the code is missing in en.ts or ru.ts, or if the two locales differ.
import { readFileSync, readdirSync, statSync } from "node:fs";
import { dirname, join, relative } from "node:path";
import { fileURLToPath } from "node:url";
import { transformSync } from "esbuild";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");

function loadLocale(file) {
  const src = readFileSync(join(root, "src", "locales", file), "utf8");
  const code = transformSync(src, { loader: "ts", format: "cjs" }).code;
  const mod = { exports: {} };
  new Function("module", "exports", code)(mod, mod.exports);
  return mod.exports.default;
}

function flatten(obj, prefix = "", acc = {}) {
  for (const [k, v] of Object.entries(obj)) {
    const key = prefix ? `${prefix}.${k}` : k;
    if (v && typeof v === "object" && !Array.isArray(v)) flatten(v, key, acc);
    else acc[key] = v;
  }
  return acc;
}

function walk(dir, files = []) {
  for (const name of readdirSync(dir)) {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) walk(path, files);
    // locales hold the texts; guides.ts is bilingual content data (its link labels are site names, not keys)
    else if (/\.(tsx?|jsx?)$/.test(name) && !path.includes("locales") && !path.endsWith("guides.ts")) files.push(path);
  }
  return files;
}

const en = flatten(loadLocale("en.ts"));
const ru = flatten(loadLocale("ru.ts"));
const tg = flatten(loadLocale("tg.ts"));
const used = new Map();
const callRe = /\bt\(\s*(["'`])([^"'`]+?)\1/g;
const labelRe = /label:\s*"([a-z][a-zA-Z]+\.[a-zA-Z.]+)"/g;
for (const file of walk(join(root, "src"))) {
  const src = readFileSync(file, "utf8");
  for (const re of [callRe, labelRe]) {
    re.lastIndex = 0;
    let m;
    while ((m = re.exec(src))) {
      const key = re === callRe ? m[2] : m[1];
      if (key.includes("${") || !/^[a-zA-Z]+\.[\w.]+$/.test(key)) continue;
      if (!used.has(key)) used.set(key, relative(root, file));
    }
  }
}

const problems = [];
for (const [key, file] of used) {
  if (!(key in en)) problems.push(`missing in en.ts: ${key} (${file})`);
  if (!(key in ru)) problems.push(`missing in ru.ts: ${key} (${file})`);
  if (!(key in tg)) problems.push(`missing in tg.ts: ${key} (${file})`);
}
for (const key of Object.keys(en)) {
  if (!(key in ru)) problems.push(`ru.ts lacks ${key}`);
  if (!(key in tg)) problems.push(`tg.ts lacks ${key}`);
}
for (const key of Object.keys(ru)) if (!(key in en)) problems.push(`en.ts lacks ${key}`);
for (const key of Object.keys(tg)) if (!(key in en)) problems.push(`en.ts lacks ${key}`);

console.log(`i18n: ${used.size} keys used, ${Object.keys(en).length} in en, ${Object.keys(ru).length} in ru, ${Object.keys(tg).length} in tg`);
if (problems.length) {
  console.error(problems.join("\n"));
  process.exit(1);
}
console.log("i18n: OK — every text exists in English, Russian and Tajik");
