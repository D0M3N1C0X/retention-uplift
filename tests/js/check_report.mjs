// The results workbook: it opens, its formulas give the page's net values, and it names nobody.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { parseCsv } from "../../web/design/table.js";
import { readXlsx } from "../../web/design/xlsx.js";
import { analyse, segmentName, profile, treatTop, METHODS } from "../../web/engine.js";
import { workbook } from "../../web/report.js";
import { T } from "../../web/text.js";

// Both languages say the same things: same keys, same blanks to fill.
const blanks = (s) => [...s.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort().join();
assert.deepEqual(Object.keys(T.it).sort(), Object.keys(T.en).sort());
for (const k of Object.keys(T.en)) assert.equal(blanks(T.it[k]), blanks(T.en[k]), k);
const html = readFileSync(new URL("../../web/index.html", import.meta.url), "utf8");
for (const [, k] of html.matchAll(/data-i18n(?:-html)?="(\w+)"/g)) assert.ok(k in T.en, `text for ${k}`);

const { rows } = parseCsv(readFileSync(new URL("../../web/sample_pilot.csv", import.meta.url), "utf8"));
const result = analyse(rows, { treated: "treated", left: "left_12m", salary: "base_salary_eur", features: ["compa_ratio", "engagement_score"], segments: ["compa_ratio"], describe: ["gender", "age"] });
const costs = { share: 0.21, offer: 600 }, share = 0.3;
for (const lang of ["en", "it"]) {
  const t = (key, vars = {}) => T[lang][key].replace(/\{(\w+)\}/g, (_, k) => vars[k] ?? `{${k}}`);
  const who = profile(result.traits, treatTop(result.scores.rule, share)).map((r) => ({ ...r, used: false }));
  const bytes = workbook({ result, method: "rule", share, costs, t, methodName: (m) => t(`m_${m}`), segName: (s) => segmentName(s.parts), file: "pilot.csv", interval: "", words: ["=1+1"], balance: "", who, reached: null });
  const book = await readXlsx(bytes.buffer), text = new TextDecoder().decode(bytes);
  assert.deepEqual(book.map((s) => s.name), ["summary", "methods", "shares", "segments", "who", "groups"].map((k) => t(`x_${k}`)));
  const [summary, methods, shares] = book.map((s) => s.rows);
  const cell = (ref) => summary[Number(ref) - 1][1];
  // The formulas point at the two cost cells and give the figures on the page.
  const formula = [...text.matchAll(/<f>I(\d+)\*'[^']+'!\$B\$(\d+)-C\1\*'[^']+'!\$B\$(\d+)<\/f>/g)];
  assert.equal(formula.length, METHODS.length);
  for (const [, row, repl, offer] of formula) {
    const r = methods[row - 1];
    assert.equal(cell(repl), costs.share); assert.equal(cell(offer), costs.offer);
    assert.ok(Math.abs(r[8] * costs.share - r[2] * costs.offer - r[10]) < 1e-6);
  }
  assert.match(text, new RegExp(`<f>'${t("x_methods")}'!K${METHODS.indexOf("rule") + 2}</f>`));
  assert.equal(shares.length, 1 + METHODS.length * 10);
  assert.ok(!/E0\d{4}/.test(text), "no employee is named");
  assert.ok(!text.includes("<f>1+1"), "words stay words");
}
console.log("The results workbook: all checks passed");
