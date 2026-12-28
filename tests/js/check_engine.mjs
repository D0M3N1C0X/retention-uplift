// Holds web/engine.js to the Python package's answers on the sample file: node tests/js/check_engine.mjs
import { readFileSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { parseCsv } from "../../web/design/table.js";
import { analyse, flag, treatTop, segmentName, profile, METHODS } from "../../web/engine.js";
import { PyRandom } from "../../web/learners.js";

const ref = JSON.parse(execFileSync("python3", ["-m", "retention_uplift.tool_reference"], { encoding: "utf8", maxBuffer: 1 << 26 }));
const c = ref.config;
const { rows } = parseCsv(readFileSync(new URL("../../web/sample_pilot.csv", import.meta.url), "utf8"));
const res = analyse(rows, c);
let failed = 0, checks = 0;
const close = (label, a, b, tol = 1e-6) => {
  checks++;
  if (!(Math.abs(a - b) <= tol * Math.max(1, Math.abs(b)))) { failed++; console.error(`FAIL ${label}: js ${a} python ${b}`); }
};
close("overall effect", res.overall.effect, ref.overall.effect);
close("overall se", res.overall.se, ref.overall.se);
close("overall p", res.overall.p, ref.overall.p, 1e-5);

// The same random draws as Python, or the forest would not be the same forest.
const draws = JSON.parse(execFileSync("python3", ["-c", "import json,random;r=random.Random(7);print(json.dumps([r.sample(range(3000),1500),r.sample(range(13),5),r.sample(range(40),20),[r.getrandbits(32) for _ in range(1500)]]))"], { encoding: "utf8" }));
const rng = new PyRandom(7);
[rng.sample(3000, 1500), rng.sample(13, 5), rng.sample(40, 20), Array.from({ length: 1500 }, () => rng.next32())]
  .forEach((d, k) => d.forEach((v, i) => close(`random draw ${k}.${i}`, v, draws[k][i], 0)));

for (const m of METHODS) {
  ref.scores[m].forEach((v, i) => close(`${m} score[${i}]`, res.scores[m][i], v, 1e-9));
  close(`${m} qini`, res.methods[m].qini, ref.methods[m].qini, 1e-9);
  ref.methods[m].shares.forEach((p, i) => {
    const q = res.methods[m].shares[i];
    for (const [js, py] of [["share", "share"], ["offers", "offers"], ["prevented", "prevented"], ["se", "se"], ["gain", "gain"], ["gainSe", "gain_se"], ["p", "p"], ["pHolm", "p_holm"], ["pay", "pay"], ["paySe", "pay_se"]]) {
      close(`${m} at ${p.share}: ${js}`, q[js], p[py]);
    }
  });
  const chosen = profile(res.traits, treatTop(res.scores[m], 0.2));
  ref.profile[m].forEach((p, i) => { for (const k of ["chosen", "everyone", "gap"]) close(`${m} profile ${i} ${k}`, chosen[i][k], p[k]); });
}
ref.balance.forEach((p, i) => { for (const [js, py] of [["offered", "offered"], ["notOffered", "not_offered"], ["gap", "gap"], ["p", "p"], ["pHolm", "p_holm"]]) close(`balance ${i} ${js}`, res.balance[i][js], p[py]); });

// Files as companies send them: missing salaries, small segments, dates or blanks where 1 and 0 belong.
const check = (label, ok) => { checks++; if (!ok) { failed++; console.error(`FAIL ${label}`); } };
const half = rows.map((r, i) => (i % 2 ? { ...r, base_salary_eur: "" } : r));
check("a missing salary ignores the hidden average", analyse(half, { ...c, avgSalary: 1 }).methods.risk.shares[2].pay === analyse(half, { ...c, avgSalary: 1e6 }).methods.risk.shares[2].pay);
const small = analyse(rows, { ...c, segments: ["contract_type", "department", "country"] }).segments.map((s) => s.small);
check("segments too small to test come last", small.includes(true) && small.lastIndexOf(false) < small.indexOf(true));
check("half a person rounds as in Python", treatTop([1, 2, 3, 4, 5], 0.5).join("") === "11000");
const dated = analyse(rows.map((r) => ({ ...r, left_12m: r.left_12m === "1" ? "2026-03-04" : "" })), c);
check("a date instead of 1 is reported", dated.error === "events" && dated.skipped === 441 && dated.blanks === rows.length - 441);
check("a segment reads in the page's language", segmentName([{ col: "reparto", kind: "other" }], { other: "altro" }) === "reparto: altro");
// A pilot that was not random is noticed: the offer went to the lowest-paid half.
const pays = rows.map((r) => Number(r.base_salary_eur)).sort((a, b) => a - b), middle = pays[Math.floor(pays.length / 2)];
const tilted = analyse(rows.map((r) => ({ ...r, treated: Number(r.base_salary_eur) < middle ? 1 : 0 })), { ...c, describe: ["base_salary_eur", "gender"] });
check("an offer that was not random is noticed", tilted.balance.some((b) => b.pHolm < 0.05) && res.balance.every((b) => b.pHolm > 0.05));
if (failed) { console.error(`${failed} checks failed`); process.exit(1); }
console.log(`the page matches Python: ${checks} checks`);
