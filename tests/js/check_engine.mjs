// Holds web/engine.js to the Python package's answers on the sample file: node tests/js/check_engine.mjs
import { readFileSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { parseCsv } from "../../web/design/table.js";
import { analyse, crossFit, makeEncoder, makeSegmenter, describeColumn, flag, treatTop, segmentName } from "../../web/engine.js";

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
const keys = rows.map(makeSegmenter(ss, rows, false)).map((p) => JSON.stringify(p));
const { risk, score } = crossFit(X, keys, t, y);
ref.risk_first10.forEach((v, i) => close(`risk[${i}]`, risk[i], v));
ref.score_first10.forEach((v, i) => close(`score[${i}]`, score[i], v));
ref.curve.forEach((p, i) => {
  close(`curve ${p.share} risk`, res.curve[i].risk.mean, p.risk);
  close(`curve ${p.share} rule`, res.curve[i].rule.mean, p.rule);
  close(`curve ${p.share} rule se`, res.curve[i].rule.se, p.rule_se);
  close(`curve ${p.share} net`, res.curve[i].netRule, p.netRule, 1e-6);
});
// Files as companies send them: missing salaries, small segments, dates or blanks where 1 and 0 belong.
const check = (label, ok) => { if (!ok) { failed++; console.error(`FAIL ${label}`); } };
const half = rows.map((r, i) => (i % 2 ? { ...r, base_salary_eur: "" } : r));
check("a missing salary ignores the hidden average", analyse(half, { ...c, avgSalary: 1 }).curve[2].netRule === analyse(half, { ...c, avgSalary: 1e6 }).curve[2].netRule);
const small = analyse(rows, { ...c, segments: ["contract_type", "department", "country"] }).segments.map((s) => s.small);
check("segments too small to test come last", small.includes(true) && small.lastIndexOf(false) < small.indexOf(true));
check("half a person rounds as in Python", treatTop([1, 2, 3, 4, 5], 0.5).join("") === "11000");
const dated = analyse(rows.map((r) => ({ ...r, left_12m: r.left_12m === "1" ? "2026-03-04" : "" })), c);
check("a date instead of 1 is reported", dated.error === "events" && dated.skipped === 441 && dated.blanks === rows.length - 441);
check("a segment reads in the page's language", segmentName([{ col: "reparto", kind: "other" }], { other: "altro" }) === "reparto: altro");
if (failed) { console.error(`${failed} checks failed`); process.exit(1); }
console.log(`engine matches Python: ${3 + 20 + ref.curve.length * 4 + 5} checks`);
