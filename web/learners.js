// retention-uplift · learners.js
// The six ways to choose who gets the offer, twin of the Python package's learners.py and compare.py. Nothing is
// approximate: the uplift forest draws its people with the same generator Python uses (Mersenne Twister and
// random.sample), so both grow the same hundred trees. Pure functions, no DOM.

export const FOLDS = 5;
export const PRIOR = 30;
export const METHODS = ["risk", "t", "x", "forest", "segments", "rule"];

// Python's round(): halves go to the even number, so both engines treat the same number of people.
export function roundEven(x) {
  const f = Math.floor(x), d = x - f;
  return d > 0.5 || (d === 0.5 && f % 2) ? f + 1 : f;
}

// ---------------------------------------------------------------- Python's random numbers

export class PyRandom {
  constructor(seed) {   // random.Random(seed) for a seed below 2^32
    const N = 624, mt = new Uint32Array(N);
    mt[0] = 19650218;
    for (let i = 1; i < N; i++) mt[i] = Math.imul(1812433253, mt[i - 1] ^ (mt[i - 1] >>> 30)) + i;
    let i = 1;
    const wrap = () => { if (++i >= N) { mt[0] = mt[N - 1]; i = 1; } };
    for (let k = 0; k < N; k++) { mt[i] = (mt[i] ^ Math.imul(mt[i - 1] ^ (mt[i - 1] >>> 30), 1664525)) + seed; wrap(); }
    for (let k = 0; k < N - 1; k++) { mt[i] = (mt[i] ^ Math.imul(mt[i - 1] ^ (mt[i - 1] >>> 30), 1566083941)) - i; wrap(); }
    mt[0] = 0x80000000;
    this.mt = mt; this.at = N;
  }
  next32() {
    const mt = this.mt, N = 624;
    if (this.at >= N) {
      for (let k = 0; k < N; k++) {
        const y = (mt[k] & 0x80000000) | (mt[(k + 1) % N] & 0x7fffffff);
        mt[k] = mt[(k + 397) % N] ^ (y >>> 1) ^ (y & 1 ? 0x9908b0df : 0);
      }
      this.at = 0;
    }
    let y = mt[this.at++];
    y ^= y >>> 11; y ^= (y << 7) & 0x9d2c5680; y ^= (y << 15) & 0xefc60000; y ^= y >>> 18;
    return y >>> 0;
  }
  below(n) {
    const bits = 32 - Math.clz32(n);
    let r = this.next32() >>> (32 - bits);
    while (r >= n) r = this.next32() >>> (32 - bits);
    return r;
  }
  sample(n, k) {   // random.sample(range(n), k)
    const out = new Array(k);
    let setsize = 21;
    if (k > 5) setsize += 4 ** Math.ceil(Math.log(k * 3) / Math.log(4));
    if (n <= setsize) {
      const pool = Array.from({ length: n }, (_, i) => i);
      for (let i = 0; i < k; i++) { const j = this.below(n - i); out[i] = pool[j]; pool[j] = pool[n - i - 1]; }
    } else {
      const seen = new Set();
      for (let i = 0; i < k; i++) { let j = this.below(n); while (seen.has(j)) j = this.below(n); seen.add(j); out[i] = j; }
    }
    return out;
  }
}

// ---------------------------------------------------------------- linear algebra and the penalised regressions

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

function standardiser(X) {
  const n = X.length, k = X[0].length;
  const mu = new Array(k).fill(0), sd = new Array(k).fill(0);
  for (const r of X) for (let j = 0; j < k; j++) mu[j] += r[j] / n;
  for (const r of X) for (let j = 0; j < k; j++) sd[j] += (r[j] - mu[j]) ** 2 / n;
  for (let j = 0; j < k; j++) sd[j] = Math.sqrt(sd[j]) > 1e-12 ? Math.sqrt(sd[j]) : 1;
  return (r) => [1, ...r.map((v, j) => (v - mu[j]) / sd[j])];
}
const dot = (a, b) => { let s = 0; for (let j = 0; j < a.length; j++) s += a[j] * b[j]; return s; };
const mirror = (H) => { for (let a = 0; a < H.length; a++) for (let b = 0; b < a; b++) H[a][b] = H[b][a]; };

export function fitLogit(X, y, l2 = 1, maxIter = 30) {
  const std = standardiser(X), Z = X.map(std), n = X.length, K = Z[0].length;
  const ybar = y.reduce((a, b) => a + b, 0) / n;
  let beta = new Array(K).fill(0);
  beta[0] = Math.log(Math.max(ybar, 1e-6) / Math.max(1 - ybar, 1e-6));
  for (let it = 0; it < maxIter; it++) {
    const H = Array.from({ length: K }, () => new Array(K).fill(0));
    const g = new Array(K).fill(0);
    for (let i = 0; i < n; i++) {
      const z = Z[i], p = sigmoid(dot(beta, z));
      const h = Math.max(p * (1 - p), 1e-9), res = y[i] - p;
      for (let a = 0; a < K; a++) {
        g[a] += z[a] * res;
        const hz = h * z[a], row = H[a];
        for (let b = a; b < K; b++) row[b] += hz * z[b];
      }
    }
    mirror(H);
    for (let a = 1; a < K; a++) { H[a][a] += l2; g[a] -= l2 * beta[a]; }
    const step = solve(H, g);
    beta = beta.map((b, j) => b + step[j]);
    if (Math.max(...step.map(Math.abs)) < 1e-7) break;
  }
  return { beta, predict: (rows) => rows.map((r) => sigmoid(dot(beta, std(r)))) };
}

// Ridge regression, the X-learner's second stage.
export function fitRidge(X, y, l2) {
  const std = standardiser(X), Z = X.map(std), K = Z[0].length;
  const H = Array.from({ length: K }, () => new Array(K).fill(0)), g = new Array(K).fill(0);
  Z.forEach((z, i) => { for (let a = 0; a < K; a++) { g[a] += z[a] * y[i]; for (let b = a; b < K; b++) H[a][b] += z[a] * z[b]; } });
  mirror(H);
  for (let a = 1; a < K; a++) H[a][a] += l2;
  const beta = solve(H, g);
  return { predict: (rows) => rows.map((r) => dot(beta, std(r))) };
}

// ---------------------------------------------------------------- the uplift forest (Wager and Athey, 2018)

export function fitForest(X, t, y, { trees = 100, maxDepth = 4, minLeaf = 40, bins = 12, prior = 10, seed = 7 } = {}) {
  const rng = new PyRandom(seed), n = X.length, k = X[0].length;
  const cuts = Array.from({ length: k }, (_, j) => {
    const vals = Float64Array.from(X, (r) => r[j]).sort();
    const cs = [];
    for (let q = 1; q < bins; q++) cs.push(vals[Math.floor((n * q) / bins)]);
    return [...new Set(cs)].filter((c) => c > vals[0]);   // already in order
  });
  const bin = (row) => row.map((v, j) => { let b = 0; while (b < cuts[j].length && v >= cuts[j][b]) b++; return b; });
  const B = X.map(bin), mtry = Math.max(3, roundEven(Math.sqrt(k) * 1.5));
  let nt = 0, yt = 0, yc = 0;
  for (let i = 0; i < n; i++) if (t[i]) { nt++; yt += y[i]; } else yc += y[i];
  const rateT = yt / Math.max(nt, 1), rateC = yc / Math.max(n - nt, 1);

  function grow(rows, depth) {
    const node = { leaf: true, s: [0, 0, 0, 0], effect: rateT - rateC };
    if (depth >= maxDepth) return node;
    let best = null;
    for (const j of rng.sample(k, Math.min(mtry, k))) {
      const nb = cuts[j].length + 1;
      if (nb < 2) continue;
      const st = new Int32Array(nb * 4), tot = [0, 0, 0, 0], l = [0, 0, 0, 0];
      for (const i of rows) { const c = t[i] ? 0 : 2, at = B[i][j] * 4 + c; st[at]++; st[at + 1] += y[i]; tot[c]++; tot[c + 1] += y[i]; }
      for (let b = 0; b < nb - 1; b++) {
        for (let c = 0; c < 4; c++) l[c] += st[b * 4 + c];
        const r = tot.map((v, c) => v - l[c]);
        if (Math.min(l[0], l[2], r[0], r[2]) < minLeaf) continue;
        const tl = l[1] / l[0] - l[3] / l[2], tr = r[1] / r[0] - r[3] / r[2], nl = l[0] + l[2], nr = r[0] + r[2];
        const gain = (nl * nr * (tl - tr) ** 2) / (nl + nr);
        if (!best || gain > best.gain) best = { gain, j, b };
      }
    }
    if (!best) return node;
    const { j, b } = best;
    const left = grow(rows.filter((i) => B[i][j] <= b), depth + 1);
    return { leaf: false, j, b, left, right: grow(rows.filter((i) => B[i][j] > b), depth + 1) };
  }
  const route = (node, b) => { while (!node.leaf) node = b[node.j] <= node.b ? node.left : node.right; return node; };
  const forest = [];
  for (let k2 = 0; k2 < trees; k2++) {
    const sample = rng.sample(n, Math.floor(n / 2)), half = Math.floor(sample.length / 2);
    const tree = grow(sample.slice(0, half), 0), reached = new Set();
    for (const i of sample.slice(half)) {   // honest: the effect in a leaf comes from people who did not draw its splits
      const leaf = route(tree, B[i]), c = t[i] ? 0 : 2;
      leaf.s[c]++; leaf.s[c + 1] += y[i]; reached.add(leaf);
    }
    for (const leaf of reached) { const s = leaf.s; leaf.effect = (s[1] + prior * rateT) / (s[0] + prior) - (s[3] + prior * rateC) / (s[2] + prior); }
    forest.push(tree);
  }
  return { predict: (rows) => rows.map((r) => { const b = bin(r); let s = 0; for (const tree of forest) s += route(tree, b).effect; return s / trees; }) };
}

// ---------------------------------------------------------------- the pilot's effect by segment

export function segmentResponses(keys, t, y, prior = PRIOR) {
  const cells = new Map();
  let nt = 0, yt = 0, nc = 0, yc = 0;
  keys.forEach((k, i) => {
    const c = cells.get(k) || [0, 0, 0, 0];
    if (t[i]) { c[0]++; c[1] += y[i]; nt++; yt += y[i]; } else { c[2]++; c[3] += y[i]; nc++; yc += y[i]; }
    cells.set(k, c);
  });
  const rt = yt / nt, rc = yc / nc, effect = new Map(), relative = new Map();
  for (const [k, c] of cells) {
    const pt = (c[1] + prior * rt) / (c[0] + prior), pc = (c[3] + prior * rc) / (c[2] + prior);
    effect.set(k, pt - pc);
    relative.set(k, pc > 0 ? (pt - pc) / pc : 0);
  }
  return { effect, relative, effectDefault: rt - rc, relativeDefault: rc ? (rt - rc) / rc : 0 };
}

// ---------------------------------------------------------------- everyone scored by models that never saw them

// Within each arm, in file order, the i-th person goes to fold i mod 5.
export function folds(t, k = FOLDS) {
  const seen = [0, 0];
  return t.map((ti) => seen[ti]++ % k);
}

// Lowest score first: whoever comes first is offered the programme first.
export function scoreMethods(X, keys, t, y, onStep = () => {}) {
  const f = folds(t), n = X.length;
  const out = Object.fromEntries(METHODS.map((m) => [m, new Array(n).fill(0)]));
  for (let k = 0; k < FOLDS; k++) {
    const train = [], test = [];
    f.forEach((fi, i) => (fi === k ? test : train).push(i));
    const pick = (idx, a) => idx.map((i) => a[i]);
    const tr = train.filter((i) => t[i]), co = train.filter((i) => !t[i]), Xo = pick(test, X);
    const Xt = pick(tr, X), Xc = pick(co, X), yt = pick(tr, y), yc = pick(co, y);
    const m0 = fitLogit(Xc, yc), m1 = fitLogit(Xt, yt);
    const p0 = m0.predict(Xo), p1 = m1.predict(Xo);
    const tau1 = fitRidge(Xt, m0.predict(Xt).map((p, i) => yt[i] - p), 50).predict(Xo);
    const tau0 = fitRidge(Xc, m1.predict(Xc).map((p, i) => p - yc[i]), 50).predict(Xo);
    const share = tr.length / train.length;
    const forest = fitForest(pick(train, X), pick(train, t), pick(train, y)).predict(Xo);
    const seg = segmentResponses(pick(train, keys), pick(train, t), pick(train, y));
    test.forEach((i, j) => {
      out.risk[i] = -p0[j];
      out.t[i] = p1[j] - p0[j];
      out.x[i] = share * tau0[j] + (1 - share) * tau1[j];
      out.forest[i] = forest[j];
      out.segments[i] = seg.effect.get(keys[i]) ?? seg.effectDefault;
      out.rule[i] = p0[j] * (seg.relative.get(keys[i]) ?? seg.relativeDefault);
    });
    onStep((k + 1) / FOLDS);
  }
  return out;
}
