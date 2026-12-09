// Holds web/engine.js to the Python package's answers on the sample file: node tests/js/check_engine.mjs
import { readFileSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { parseCsv } from "../../web/design/table.js";
import { analyse, crossFit, makeEncoder, makeSegmenter, describeColumn, flag } from "../../web/engine.js";

const ref = JSON.parse(execFileSync("python3", ["-m", "retention_uplift.tool_reference"], { encoding: "utf8" }));
const c = ref.config;
const { rows } = parseCsv(readFileSync(new URL("../../web/sample_pilot.csv", import.meta.url), "utf8"));
const res = analyse(rows, { ...c });
let failed = 0;
const close = (label, a, b, tol = 1e-6) => {
  const ok = Math.abs(a - b) <= tol * Math.max(1, Math.abs(b));
  if (!ok) { failed++; console.error(`FAIL ${label}: js ${a} python ${b}`); }
};
close("overall effect", res.overall.effect, ref.overall.effect);
close("overall se", res.overall.se, ref.overall.se);
close("overall p", res.overall.p, ref.overall.p, 1e-5);

const t = rows.map((r) => flag(r[c.treated])), y = rows.map((r) => flag(r[c.left]));
const fs = c.features.map((col) => describeColumn(rows, col, false));
const ss = c.segments.map((col) => describeColumn(rows, col, false));
const X = rows.map(makeEncoder(fs, rows, false));
const keys = rows.map(makeSegmenter(ss, rows, false));
const { risk, score } = crossFit(X, keys, t, y);
ref.risk_first10.forEach((v, i) => close(`risk[${i}]`, risk[i], v));
ref.score_first10.forEach((v, i) => close(`score[${i}]`, score[i], v));
ref.curve.forEach((p, i) => {
  close(`curve ${p.share} risk`, res.curve[i].risk.mean, p.risk);
  close(`curve ${p.share} rule`, res.curve[i].rule.mean, p.rule);
  close(`curve ${p.share} rule se`, res.curve[i].rule.se, p.rule_se);
  close(`curve ${p.share} net`, res.curve[i].netRule, p.netRule, 1e-6);
});
if (failed) { console.error(`${failed} checks failed`); process.exit(1); }
console.log(`engine matches Python: ${3 + 20 + ref.curve.length * 4} checks`);
