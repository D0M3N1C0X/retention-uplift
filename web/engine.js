// retention-uplift · engine.js
// The calculations of the browser page, the same as the Python package's: the pilot's average effect, the effect in
// segments named by the user, a penalised logistic risk model, the "risk x segment response" rule, and the value of
// treating the top share of people, estimated from the randomised pilot by inverse probability weighting.
// Pure functions, no DOM: tests/js/check_engine.mjs runs them in Node against Python's answers.

export const FOLDS = 5;
export const L2 = 1.0;
export const PRIOR = 30;
export const SHARES = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0];
export const MIN_PER_ARM = 10;
const MAX_LEVELS = 12;

// ---------------------------------------------------------------- reading values

export function num(v, decimalComma = false) {
  if (typeof v === "number") return Number.isFinite(v) ? v : null;
  let s = String(v ?? "").trim().replace(/[\s€$£%]/g, "");
  if (!s) return null;
  s = decimalComma ? s.replace(/\./g, "").replace(",", ".") : s.replace(/,/g, "");
  const x = Number(s);
  return Number.isFinite(x) ? x : null;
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
  const nums = vals.map((v) => num(v, decimalComma)).filter((x) => x !== null);
  if (vals.length && nums.length >= 0.9 * vals.length) return { col, type: "numeric" };
  const counts = new Map();
  for (const v of vals) counts.set(String(v), (counts.get(String(v)) || 0) + 1);
  const levels = [...counts.entries()].sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : 1)).map(([k]) => k);
  return { col, type: "categorical", levels: levels.slice(0, MAX_LEVELS), base: levels[0] };
}

// ---------------------------------------------------------------- linear algebra and the logistic model

export function solve(a, b) {
  const n = b.length;
  const m = a.map((row, i) => [...row, b[i]]);
  for (let c = 0; c < n; c++) {
    let piv = c;
    for (let r = c + 1; r < n; r++) if (Math.abs(m[r][c]) > Math.abs(m[piv][c])) piv = r;
    if (Math.abs(m[piv][c]) < 1e-12) throw new Error("singular system");
    [m[c], m[piv]] = [m[piv], m[c]];
    for (let r = c + 1; r < n; r++) {
      const f = m[r][c] / m[c][c];
      if (f) for (let k = c; k <= n; k++) m[r][k] -= f * m[c][k];
    }
  }
  const x = new Array(n).fill(0);
  for (let r = n - 1; r >= 0; r--) {
    let s = m[r][n];
    for (let k = r + 1; k < n; k++) s -= m[r][k] * x[k];
    x[r] = s / m[r][r];
  }
  return x;
}

export const sigmoid = (x) => 1 / (1 + Math.exp(-Math.max(-35, Math.min(35, x))));

export function fitLogit(X, y, l2 = L2, maxIter = 30) {
  const n = X.length, k = X[0].length;
  const mu = new Array(k).fill(0), sd = new Array(k).fill(0);
  for (const r of X) for (let j = 0; j < k; j++) mu[j] += r[j] / n;
  for (const r of X) for (let j = 0; j < k; j++) sd[j] += (r[j] - mu[j]) ** 2 / n;
  for (let j = 0; j < k; j++) sd[j] = Math.sqrt(sd[j]) > 1e-12 ? Math.sqrt(sd[j]) : 1;
  const std = (r) => [1, ...r.map((v, j) => (v - mu[j]) / sd[j])];
  const Z = X.map(std);
  const K = k + 1;
  const ybar = y.reduce((a, b) => a + b, 0) / n;
  let beta = new Array(K).fill(0);
  beta[0] = Math.log(Math.max(ybar, 1e-6) / Math.max(1 - ybar, 1e-6));
  for (let it = 0; it < maxIter; it++) {
    const H = Array.from({ length: K }, () => new Array(K).fill(0));
    const g = new Array(K).fill(0);
    for (let i = 0; i < n; i++) {
      const z = Z[i];
      let eta = 0;
      for (let j = 0; j < K; j++) eta += beta[j] * z[j];
      const p = sigmoid(eta);
      const h = Math.max(p * (1 - p), 1e-9), res = y[i] - p;
      for (let a = 0; a < K; a++) {
        g[a] += z[a] * res;
        const hz = h * z[a];
        for (let b = a; b < K; b++) H[a][b] += hz * z[b];
      }
    }
    for (let a = 0; a < K; a++) {
      for (let b = 0; b < a; b++) H[a][b] = H[b][a];
      if (a) { H[a][a] += l2; g[a] -= l2 * beta[a]; }
    }
    const step = solve(H, g);
    beta = beta.map((b, j) => b + step[j]);
    if (Math.max(...step.map(Math.abs)) < 1e-7) break;
  }
  return { beta, predict: (rows) => rows.map((r) => { const z = std(r); let e = 0; for (let j = 0; j < K; j++) e += beta[j] * z[j]; return sigmoid(e); }) };
}

// ---------------------------------------------------------------- encoding

export function makeEncoder(specs, rows, decimalComma) {
  const medians = {};
  for (const s of specs) if (s.type === "numeric") {
    const v = rows.map((r) => num(r[s.col], decimalComma)).filter((x) => x !== null).sort((a, b) => a - b);
    medians[s.col] = v.length ? v[Math.floor(v.length / 2)] : 0;
  }
  return (r) => {
    const out = [];
    for (const s of specs) {
      if (s.type === "numeric") { const x = num(r[s.col], decimalComma); out.push(x === null ? medians[s.col] : x); }
      else for (const lv of s.levels) if (lv !== s.base) out.push(String(r[s.col]) === lv ? 1 : 0);
    }
    return out;
  };
}

// Segments: numeric columns cut at their thirds, categorical columns by level (the rarest folded into "other").
export function makeSegmenter(specs, rows, decimalComma) {
  const cuts = {};
  for (const s of specs) if (s.type === "numeric") {
    const v = rows.map((r) => num(r[s.col], decimalComma)).filter((x) => x !== null).sort((a, b) => a - b);
    cuts[s.col] = [v[Math.floor(v.length / 3)], v[Math.floor((2 * v.length) / 3)]];
  }
  return (r) => specs.map((s) => {
    if (s.type === "numeric") {
      const x = num(r[s.col], decimalComma), [a, b] = cuts[s.col];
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

// Within each arm, in file order, the i-th person goes to fold i mod 5.
export function folds(t, k = FOLDS) {
  const seen = [0, 0];
  return t.map((ti) => seen[ti]++ % k);
}

function segmentEffects(keys, t, y, prior = PRIOR) {
  const cells = new Map();
  let nt = 0, yt = 0, nc = 0, yc = 0;
  keys.forEach((k, i) => {
    const c = cells.get(k) || [0, 0, 0, 0];
    if (t[i]) { c[0]++; c[1] += y[i]; nt++; yt += y[i]; } else { c[2]++; c[3] += y[i]; nc++; yc += y[i]; }
    cells.set(k, c);
  });
  const rt = yt / nt, rc = yc / nc;
  const relative = new Map();
  for (const [k, c] of cells) {
    const pt = (c[1] + prior * rt) / (c[0] + prior), pc = (c[3] + prior * rc) / (c[2] + prior);
    relative.set(k, pc > 0 ? (pt - pc) / pc : 0);
  }
  return { relative, fallback: rc ? (rt - rc) / rc : 0 };
}

// Out-of-fold risk (without the plan) and risk x segment response for every person.
export function crossFit(X, keys, t, y) {
  const f = folds(t);
  const risk = new Array(X.length).fill(0), score = new Array(X.length).fill(0);
  for (let k = 0; k < FOLDS; k++) {
    const train = [], test = [];
    f.forEach((fi, i) => (fi === k ? test : train).push(i));
    const control = train.filter((i) => !t[i]);
    const model = fitLogit(control.map((i) => X[i]), control.map((i) => y[i]));
    const seg = segmentEffects(train.map((i) => keys[i]), train.map((i) => t[i]), train.map((i) => y[i]));
    const p = model.predict(test.map((i) => X[i]));
    test.forEach((i, j) => {
      risk[i] = p[j];
      score[i] = p[j] * (seg.relative.has(keys[i]) ? seg.relative.get(keys[i]) : seg.fallback);
    });
  }
  return { risk, score };
}

// Python's round(): halves go to the even number, so both engines treat the same number of people.
export function roundEven(x) {
  const f = Math.floor(x), d = x - f;
  return d > 0.5 || (d === 0.5 && f % 2) ? f + 1 : f;
}

export function treatTop(scores, share, ascending = true) {
  const n = roundEven(scores.length * share);
  const order = scores.map((_, i) => i).sort((a, b) => (ascending ? scores[a] - scores[b] : scores[b] - scores[a]) || a - b);
  const chosen = new Array(scores.length).fill(0);
  for (const i of order.slice(0, n)) chosen[i] = 1;
  return chosen;
}

// Resignations prevented per head against treating nobody, and its standard error (same as the Python package).
export function ipwPrevented(policy, t, y) {
  const e = t.reduce((a, b) => a + b, 0) / t.length;
  const c = policy.map((pi, i) => {
    const none = !t[i] ? y[i] / (1 - e) : 0;
    const pol = pi ? (t[i] ? y[i] / e : 0) : (!t[i] ? y[i] / (1 - e) : 0);
    return none - pol;
  });
  const n = c.length, m = c.reduce((a, b) => a + b, 0) / n;
  const se = Math.sqrt(c.reduce((a, v) => a + (v - m) ** 2, 0) / (n - 1) / n);
  return { mean: m, se };
}

export function ipwNetValue(policy, t, y, salary, replacementShare, planCost) {
  const e = t.reduce((a, b) => a + b, 0) / t.length;
  let saved = 0, treated = 0;
  policy.forEach((pi, i) => {
    if (!pi) return;
    treated++;
    saved += replacementShare * salary[i] * (!t[i] ? y[i] / (1 - e) : -(y[i] / e));
  });
  return saved - planCost * treated;
}

// ---------------------------------------------------------------- the whole analysis

export function analyse(rows, { treated, left, salary, features = [], segments = [], decimalComma = false,
  avgSalary = null, replacementShare = 0.21, planCost = 600 }) {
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
  const paid = R.map((r) => (salary ? num(r[salary], decimalComma) : null));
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

  const { risk, score } = crossFit(X, keys, t, y);
  const negRisk = risk.map((v) => -v);
  const curve = SHARES.map((share) => {
    const pr = treatTop(negRisk, share), ps = treatTop(score, share);
    const a = ipwPrevented(pr, t, y), b = ipwPrevented(ps, t, y);
    return { share, risk: a, rule: b, random: share * -overall.effect,
      netRule: ipwNetValue(ps, t, y, sal, replacementShare, planCost),
      netRisk: ipwNetValue(pr, t, y, sal, replacementShare, planCost) };
  });
  const best = curve.reduce((a, c) => (c.netRule > a.netRule ? c : a), curve[0]);

  return { n: t.length, skipped: rows.length - clean.length, blanks, errors, overall, segments: segRows, curve, best,
    features: featSpecs.map((s) => s.col), segmentColumns: segSpecs.map((s) => s.col), salaryKnown: !!salary };
}
