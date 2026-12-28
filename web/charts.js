// The page's two charts, drawn as SVG at the width they have on screen. Every value is also in a table beside them.
const r1 = (x) => Math.round(x * 10) / 10;
const text = (x, y, s, cls = "", at = "start") => `<text x="${r1(x)}" y="${r1(y)}" text-anchor="${at}" class="${cls}">${s}</text>`;
const line = (x1, y1, x2, y2, cls) => `<line x1="${r1(x1)}" y1="${r1(y1)}" x2="${r1(x2)}" y2="${r1(y2)}" class="${cls}"/>`;
const svg = (W, H, title, body) => `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="${title}">${body}</svg>`;

function ticks(lo, hi, count) {
  const raw = (hi - lo) / count, mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 5, 10].map((m) => m * mag).find((s) => s >= raw * 0.999);
  const out = [];
  for (let v = Math.ceil(lo / step - 1e-9) * step; v <= hi + step * 1e-6; v += step) out.push(Math.abs(v) < step * 1e-6 ? 0 : v);
  return out;
}

// One row per method: the estimate and its 95% interval. rows: { name, value, lo, hi, main, tip }, names already escaped.
export function intervals({ rows, W, title, axis, fmt }) {
  const over = W < 620, lab = over ? 0 : 270, h = over ? 54 : 44, top = 6, end = top + rows.length * h, H = end + 44;
  const lo = Math.min(0, ...rows.map((r) => r.lo)), hi = Math.max(0, ...rows.map((r) => r.hi)), pad = (hi - lo) * 0.04 || 1;
  const x = (v) => lab + 8 + ((v - lo + pad) / (hi - lo + 2 * pad)) * (W - lab - 16);
  return svg(W, H, title, ticks(lo - pad, hi + pad, over ? 5 : 8).map((v) => line(x(v), top, x(v), end, v === 0 ? "zero" : "grid") + text(x(v), end + 18, fmt(v), "tick", "middle")).join("")
    + rows.map((r, i) => {
      const y = top + i * h + (over ? 38 : h / 2), c = r.main ? "main" : "other";
      return `${text(0, over ? y - 16 : y + 5, r.name, r.main ? "name strong" : "name")}${line(x(r.lo), y, x(r.hi), y, `whisker ${c}`)}
        <circle cx="${r1(x(r.value))}" cy="${y}" r="7" class="dot ${c}"/><rect x="0" y="${r1(top + i * h)}" width="${W}" height="${h}" class="hit" data-tip="${r.tip}"/>`;
    }).join("") + text(lab + 8 + (W - lab - 16) / 2, H - 6, axis, "tick", "middle"));
}

// Resignations prevented as more people are offered it. series: { cls, values[11], band? }, at shares 0, 10 ... 100%.
export function curves({ series, W, title, xName, yName, fmt, pct, share, tips }) {
  const H = W < 620 ? 280 : 340, L = 44, R = 12, T = 30, B = 46, n = 10;
  const all = series.flatMap((s) => [...s.values, ...(s.band ? s.band.flat() : [])]), lo = Math.min(0, ...all), hi = Math.max(...all, lo + 1), pad = (hi - lo) * 0.05;
  const x = (i) => L + (i / n) * (W - L - R), y = (v) => T + (1 - (v - lo + pad) / (hi - lo + 2 * pad)) * (H - T - B);
  const path = (pts) => pts.map(([a, b], i) => `${i ? "L" : "M"}${r1(a)} ${r1(b)}`).join("");
  const marks = [...Array(n + 1).keys()];
  return svg(W, H, title, ticks(lo - pad, hi + pad, 5).map((v) => line(L, y(v), W - R, y(v), v === 0 ? "zero" : "grid") + text(L - 8, y(v) + 4, fmt(v), "tick", "end")).join("")
    + marks.filter((i) => W >= 620 || i % 2 === 0).map((i) => text(x(i), H - B + 20, pct(i / n), "tick", i === n ? "end" : "middle")).join("")
    + text(0, 14, yName, "tick") + text(L + (W - L - R) / 2, H - 6, xName, "tick", "middle")
    + line(x(share * n), T, x(share * n), H - B, "chosen")
    + series.map((s) => (s.band ? `<path d="${path(s.band.map((b, i) => [x(i), y(b[1])]))}L${s.band.map((b, i) => `${r1(x(i))} ${r1(y(b[0]))}`).reverse().join("L")}Z" class="band"/>` : "")
      + `<path d="${path(s.values.map((v, i) => [x(i), y(v)]))}" class="curve ${s.cls}"/>`).join("")
    + series.filter((s) => s.cls === "main").map((s) => `<circle cx="${r1(x(share * n))}" cy="${r1(y(s.values[Math.round(share * n)]))}" r="6" class="dot main"/>`).join("")
    + marks.slice(1).map((i) => `<rect x="${r1(x(i - 0.5))}" y="${T}" width="${r1(Math.min((W - L - R) / n, W - x(i - 0.5)))}" height="${H - T - B}" class="hit" data-tip="${tips[i]}"/>`).join(""));
}
