// retention-uplift · engine.js
// The calculations of the browser page, the same as the Python package's: the pilot's average effect, the effect in
// segments named by the user, the six methods of learners.js compared at every share of offers by inverse probability
// weighting, whether the two groups were alike to begin with, and who a method would choose.
// Pure functions, no DOM: tests/js/check_engine.mjs runs them in Node against Python's answers.

import { numbers } from "./design/values.js";
import { METHODS, roundEven, scoreMethods } from "./learners.js";

export { METHODS, folds, roundEven } from "./learners.js";
export const SHARES = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0];
export const MIN_PER_ARM = 10;
const MAX_LEVELS = 12;

// ---------------------------------------------------------------- reading values

// The figures of one column, null where there is none: read together, because only the other cells tell what 1.234 means.
export function figures(rows, col, decimalComma = false) {
  const read = numbers(rows.map((r) => r[col]), decimalComma);
  return (r) => read(r[col]) ?? null;
}

const YES = new Set(["1", "yes", "y", "true", "si", "sì", "s", "treated", "offered", "left", "resigned", "x"]);
const NO = new Set(["0", "no", "n", "false", "control", "stayed", ""]);
export function flag(v) {
  const s = String(v ?? "").trim().toLowerCase();
  if (YES.has(s)) return 1;
  if (NO.has(s)) return 0;
  const x = Number(s);
  return x === 1 ? 1 : x === 0 ? 0 : null;
}

// A column is numeric when nine values in ten or more read as numbers.
export function describeColumn(rows, col, decimalComma) {
  const vals = rows.map((r) => r[col]).filter((v) => String(v ?? "").trim() !== "");
  const nums = rows.map(figures(rows, col, decimalComma)).filter((x) => x !== null);
  if (vals.length && nums.length >= 0.9 * vals.length) return { col, type: "numeric" };
  const counts = new Map();
  for (const v of vals) counts.set(String(v), (counts.get(String(v)) || 0) + 1);
  const levels = [...counts.entries()].sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : 1)).map(([k]) => k);
  return { col, type: "categorical", levels: levels.slice(0, MAX_LEVELS), count: levels.length, base: levels[0] };
}

// ---------------------------------------------------------------- encoding

export function makeEncoder(specs, rows, decimalComma) {
  const medians = new Map(), read = new Map();
  for (const s of specs) if (s.type === "numeric") {
    read.set(s.col, figures(rows, s.col, decimalComma));
    const v = rows.map(read.get(s.col)).filter((x) => x !== null).sort((a, b) => a - b);
    medians.set(s.col, v.length ? v[Math.floor(v.length / 2)] : 0);
  }
  return (r) => {
    const out = [];
    for (const s of specs) {
      if (s.type === "numeric") { const x = read.get(s.col)(r); out.push(x === null ? medians.get(s.col) : x); }
      else for (const lv of s.levels) if (lv !== s.base) out.push(String(r[s.col]) === lv ? 1 : 0);
    }
    return out;
  };
}

// Segments: numeric columns cut at their thirds, categorical columns by level (the rarest folded into "other").
export function makeSegmenter(specs, rows, decimalComma) {
  const cuts = new Map(), read = new Map();
  for (const s of specs) if (s.type === "numeric") {
    read.set(s.col, figures(rows, s.col, decimalComma));
    const v = rows.map(read.get(s.col)).filter((x) => x !== null).sort((a, b) => a - b);
    cuts.set(s.col, [v[Math.floor(v.length / 3)], v[Math.floor((2 * v.length) / 3)]]);
  }
  return (r) => specs.map((s) => {
    if (s.type === "numeric") {
      const x = read.get(s.col)(r), [a, b] = cuts.get(s.col);
      if (x === null) return { col: s.col, kind: "missing" };
      return x < a ? { col: s.col, kind: "below", b: a } : x < b ? { col: s.col, kind: "between", a, b } : { col: s.col, kind: "from", a: b };
    }
    const v = String(r[s.col] ?? "");
    return s.levels.slice(0, 6).includes(v) ? { col: s.col, kind: "level", value: v } : { col: s.col, kind: "other" };
  });
}

// A segment in words: its parts, in the reader's language and number format.
const WORDS = { missing: "missing", other: "other", number: (x) => x.toLocaleString("en-GB", { maximumFractionDigits: Math.abs(x) >= 100 ? 0 : 2 }) };
export function segmentName(parts, words = WORDS) {
  const f = words.number;
  return parts.map((p) => p.kind === "below" ? `${p.col} < ${f(p.b)}` : p.kind === "between" ? `${p.col} ${f(p.a)}–${f(p.b)}`
    : p.kind === "from" ? `${p.col} ≥ ${f(p.a)}` : `${p.col}: ${p.kind === "level" ? p.value : words[p.kind]}`).join(" · ");
}

// ---------------------------------------------------------------- statistics

export function diffCi(t, y) {
  let nt = 0, yt = 0, nc = 0, yc = 0;
  for (let i = 0; i < t.length; i++) { if (t[i]) { nt++; yt += y[i]; } else { nc++; yc += y[i]; } }
  const a = yt / nt, b = yc / nc;
  const se = Math.sqrt((a * (1 - a)) / nt + (b * (1 - b)) / nc);
  const d = a - b;
  return { nt, nc, rateTreated: a, rateControl: b, effect: d, se, lo: d - 1.96 * se, hi: d + 1.96 * se,
    p: se > 0 ? erfc(Math.abs(d / se) / Math.SQRT2) : 1 };
}

// Complementary error function (Numerical Recipes erfcc, relative error below 1.2e-7).
export function erfc(x) {
  const z = Math.abs(x), t = 1 / (1 + z / 2);
  const r = t * Math.exp(-z * z - 1.26551223 + t * (1.00002368 + t * (0.37409196 + t * (0.09678418 + t * (-0.18628806 +
    t * (0.27886807 + t * (-1.13520398 + t * (1.48851587 + t * (-0.82215223 + t * 0.17087277)))))))));
  return x >= 0 ? r : 2 - r;
}

export function holm(ps) {
  const m = ps.length, order = ps.map((_, i) => i).sort((a, b) => ps[a] - ps[b]);
  const out = new Array(m).fill(0);
  let run = 0;
  order.forEach((i, rank) => { run = Math.max(run, Math.min(1, (m - rank) * ps[i])); out[i] = run; });
  return out;
}

export function treatTop(scores, share, ascending = true) {
  const n = roundEven(scores.length * share);
  const order = scores.map((_, i) => i).sort((a, b) => (ascending ? scores[a] - scores[b] : scores[b] - scores[a]) || a - b);
  const chosen = new Array(scores.length).fill(0);
  for (const i of order.slice(0, n)) chosen[i] = 1;
  return chosen;
}

export function meanSe(v) {
  const n = v.length, m = v.reduce((a, b) => a + b, 0) / n;
  return [m, Math.sqrt(v.reduce((a, x) => a + (x - m) ** 2, 0) / (n - 1) / n)];
}

// Each person's part in the resignations a policy prevents, against offering the programme to nobody.
function contributions(policy, t, y) {
  const e = t.reduce((a, b) => a + b, 0) / t.length;
  return policy.map((pi, i) => (!pi ? 0 : t[i] ? -y[i] / e : y[i] / (1 - e)));
}

// Area between a method's Qini curve and random choice, in twenty steps.
export function qini(scores, t, y, points = 20) {
  const n = scores.length, order = scores.map((_, i) => i).sort((a, b) => scores[a] - scores[b] || a - b);
  const marks = new Map();
  for (let p = 0; p <= points; p++) marks.set(roundEven((n * p) / points), p / points);
  let nt = 0, nc = 0, yt = 0, yc = 0;
  const curve = [[0, 0]];
  order.forEach((i, pos) => {
    if (t[i]) { nt++; yt += y[i]; } else { nc++; yc += y[i]; }
    if (marks.has(pos + 1)) curve.push([marks.get(pos + 1), nc ? ((yc * nt) / nc - yt) / n : 0]);
  });
  const end = curve.at(-1)[1];
  let area = 0;
  for (let k = 1; k < curve.length; k++) {
    const [x0, q0] = curve[k - 1], [x1, q1] = curve[k];
    area += ((x1 - x0) * (q0 - x0 * end + (q1 - x1 * end))) / 2;
  }
  return area;
}

// Every method at every share: resignations prevented per head, the difference from highest risk first on the same
// people (Holm over the five comparisons), and the annual pay of the resignations prevented.
export function compareMethods(scores, t, y, pay, shares = SHARES) {
  const n = t.length;
  const out = Object.fromEntries(METHODS.map((m) => [m, { qini: qini(scores[m], t, y), shares: [] }]));
  for (const share of shares) {
    const parts = Object.fromEntries(METHODS.map((m) => [m, contributions(treatTop(scores[m], share), t, y)]));
    const rows = METHODS.map((m) => {
      const [prevented, se] = meanSe(parts[m]);
      const [gain, gainSe] = meanSe(parts[m].map((c, i) => c - parts.risk[i]));
      const [p1, p2] = meanSe(parts[m].map((c, i) => c * pay[i]));
      return { share, offers: roundEven(n * share), prevented, se, gain, gainSe, p: gainSe ? erfc(Math.abs(gain / gainSe) / Math.SQRT2) : 1, pay: p1 * n, paySe: p2 * n };
    });
    const adjusted = holm(rows.slice(1).map((r) => r.p));
    METHODS.forEach((m, j) => out[m].shares.push({ ...rows[j], pHolm: j ? adjusted[j - 1] : 1 }));
  }
  return out;
}

// ---------------------------------------------------------------- the characteristics of the people in the file

// One entry per number column and per level of the others; levels with fewer than ten people are left out.
export function traits(rows, cols, decimalComma = false) {
  const out = [];
  for (const col of cols) {
    const d = describeColumn(rows, col, decimalComma);
    if (d.type === "numeric") out.push({ col, level: null, values: rows.map(figures(rows, col, decimalComma)) });
    else if (d.levels.length > 1 && d.count <= MAX_LEVELS) {
      for (const level of d.levels.length === 2 ? d.levels.slice(1) : d.levels) {   // of two levels, one says it all
        const values = rows.map((r) => (String(r[col] ?? "").trim() === "" ? null : String(r[col]) === level ? 1 : 0));
        if (values.filter((v) => v === 1).length >= MIN_PER_ARM) out.push({ col, level, values });
      }
    }
  }
  return out.filter((x) => new Set(x.values.filter((v) => v !== null)).size > 1);
}

function moments(v) {
  const n = v.length, m = v.reduce((a, b) => a + b, 0) / n;
  return { n, m, v: n > 1 ? v.reduce((a, x) => a + (x - m) ** 2, 0) / (n - 1) : 0 };
}

// Were the two groups alike before the offer? With random assignment, any difference is chance.
export function balance(list, t) {
  const rows = list.map(({ col, level, values }) => {
    const a = moments(values.filter((v, i) => v !== null && t[i])), b = moments(values.filter((v, i) => v !== null && !t[i]));
    const se = Math.sqrt(a.v / a.n + b.v / b.n), sd = Math.sqrt((a.v + b.v) / 2);
    return { col, level, offered: a.m, notOffered: b.m, gap: sd ? (a.m - b.m) / sd : 0, p: se ? erfc(Math.abs((a.m - b.m) / se) / Math.SQRT2) : a.m === b.m ? 1 : 0 };
  }).filter((r) => Number.isFinite(r.p));
  holm(rows.map((r) => r.p)).forEach((p, i) => { rows[i].pHolm = p; });
  return rows;
}

// The people a method would choose, against everyone.
export function profile(list, chosen) {
  return list.map(({ col, level, values }) => {
    const all = moments(values.filter((v) => v !== null)), some = moments(values.filter((v, i) => v !== null && chosen[i]));
    return { col, level, chosen: some.m, everyone: all.m, gap: all.v ? (some.m - all.m) / Math.sqrt(all.v) : 0 };
  }).filter((r) => Number.isFinite(r.chosen));
}

// ---------------------------------------------------------------- the whole analysis

export function analyse(rows, { treated, left, salary, features = [], segments = [], describe = [], decimalComma = false, avgSalary = null }, onStep) {
  const errors = [];
  const clean = [];
  let blanks = 0;   // an empty cell reads as "no": the page says how many there were
  const empty = (v) => String(v ?? "").trim() === "";
  rows.forEach((r, i) => {
    const t = flag(r[treated]), y = flag(r[left]);
    if (t === null || y === null) { if (errors.length < 3) errors.push({ row: i + 2, value: t === null ? r[treated] : r[left] }); return; }
    if (empty(r[treated]) || empty(r[left])) blanks++;
    clean.push({ r, t, y });
  });
  const t = clean.map((c) => c.t), y = clean.map((c) => c.y);
  const nt = t.reduce((a, b) => a + b, 0), nc = t.length - nt;
  if (nt < 20 || nc < 20) return { error: "arms", nt, nc, blanks, skipped: rows.length - clean.length, errors };
  if (y.reduce((a, b) => a + b, 0) < 10) return { error: "events", blanks, skipped: rows.length - clean.length, errors };

  const R = clean.map((c) => c.r);
  const featSpecs = features.map((c) => describeColumn(R, c, decimalComma));
  const segSpecs = segments.map((c) => describeColumn(R, c, decimalComma));
  const enc = makeEncoder(featSpecs, R, decimalComma);
  const seg = makeSegmenter(segSpecs, R, decimalComma);
  const X = featSpecs.length ? R.map(enc) : R.map(() => [0]);
  const parts = R.map(seg);
  const keys = parts.map((p) => JSON.stringify(p));
  // A person without a salary counts at the average of the others; the page's own figure is for files with no pay column.
  const paid = R.map(salary ? figures(R, salary, decimalComma) : () => null);
  const known = paid.filter((x) => x !== null);
  const average = known.length ? known.reduce((a, b) => a + b, 0) / known.length : avgSalary ?? 0;
  const sal = paid.map((x) => x ?? average);

  const overall = diffCi(t, y);

  const byKey = new Map();
  keys.forEach((k, i) => { const g = byKey.get(k) || []; g.push(i); byKey.set(k, g); });
  let segRows = [...byKey.entries()].map(([k, idx]) => {
    const tt = idx.map((i) => t[i]), yy = idx.map((i) => y[i]);
    const ntt = tt.reduce((a, b) => a + b, 0);
    const who = { segment: segmentName(parts[idx[0]]), parts: parts[idx[0]], n: idx.length };
    if (ntt < MIN_PER_ARM || tt.length - ntt < MIN_PER_ARM) return { ...who, small: true };
    return { ...who, small: false, ...diffCi(tt, yy) };
  });
  const tested = segRows.filter((s) => !s.small);
  holm(tested.map((s) => s.p)).forEach((a, j) => { tested[j].pHolm = a; });
  segRows = segRows.sort((a, b) => (Number(a.small) - Number(b.small)) || ((a.effect ?? 0) - (b.effect ?? 0)) || (a.segment < b.segment ? -1 : 1));

  const scores = scoreMethods(X, keys, t, y, onStep);
  const list = traits(R, describe, decimalComma);
  return { n: t.length, skipped: rows.length - clean.length, blanks, errors, overall, segments: segRows, t, scores,
    methods: compareMethods(scores, t, y, sal), traits: list, balance: balance(list, t),
    features: featSpecs.map((s) => s.col), segmentColumns: segSpecs.map((s) => s.col), salaryKnown: !!salary };
}
