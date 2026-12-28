// The results as an Excel workbook: figures as numbers, net values as formulas on the two costs, group figures only.
import { METHODS } from "./engine.js";
import { writeXlsx } from "./design/xlsx.js";

const today = () => { const d = new Date(), z = (n) => String(n).padStart(2, "0"); return `${d.getFullYear()}-${z(d.getMonth() + 1)}-${z(d.getDate())}`; };

export function workbook({ result, method, share, costs, t, methodName, segName, file, interval, words, balance, who, reached }) {
  const o = result.overall, c = (v, s) => ({ v, s }), wide = (v) => [c(v, "wrap")];
  const k = (x) => c(x * 1000, "dec"), pts = (x) => c(x * 100, "signed");
  // Follows the costs above it: the cell with the net value of the method in use on the next sheet.
  const row = result.methods[method].shares.find((r) => r.share === share);
  const live = { v: row.pay * costs.share - row.offers * costs.offer, s: "eur", f: `'${t("x_methods")}'!K${METHODS.indexOf(method) + 2}` };
  const summary = [
    [c(t("title"), "title")],
    [],
    [c(t("x_file"), "bold"), file],
    [c(t("x_date"), "bold"), today()],
    [c(t("method"), "bold"), methodName(method)],
    [c(t("share"), "bold"), c(share, "pct")],
    [],
    [c(t("kN"), "bold"), c(result.n, "int")],
    [c(t("kWith"), "bold"), c(o.rateTreated, "pct")],
    [c(t("kWithout"), "bold"), c(o.rateControl, "pct")],
    [c(t("x_points"), "bold"), pts(o.effect), interval],
    [],
    [c(t("x_costs"), "bold")],
    [t("cost"), c(costs.offer, "inEur")],
    [t("repl"), c(costs.share, "inPct")],
    [`${t("cNet")}: ${methodName(method)}, ${t("share").toLowerCase()} ${Math.round(share * 100)}%`, live],
    [],
    [c(t("x_verdict"), "bold")],
    ...[balance, ...words].map(wide),
    [],
    [c(t("x_notes"), "bold")],
    ...["rule1", "rule2"].map((r) => wide(t(r))), wide(t("rule3").split(/<a [^>]*>|<\/a>/).join("")), wide(t("x_people")),
  ];
  const at = (label) => `'${t("x_summary")}'!$B$${summary.findIndex((r) => r[0] === t(label)) + 1}`;
  const offer = at("cost"), repl = at("repl");
  // Net value: the pay of the resignations prevented times the cost of one, minus the offers.
  const net = (r, pay, offers) => ({ v: r.pay * costs.share - r.offers * costs.offer, s: "eur", f: `${pay}*${repl}-${offers}*${offer}` });
  const pm = (x) => k(1.96 * x), i = result.methods.risk.shares.findIndex((r) => r.share === share);

  const methods = [[t("cMethod"), t("share"), t("cOffers"), t("cPrevented"), "± 95%", t("cGain"), "± 95%", t("cP"), t("x_pay"), t("x_payErr"), t("cNet"), t("x_qini"), ...(reached ? [t("cReached")] : [])],
    ...METHODS.map((m, j) => { const q = result.methods[m], r = q.shares[i], n = j + 2, base = m === "risk"; return [methodName(m), c(share, "pct"), c(r.offers, "int"), k(r.prevented), pm(r.se), base ? "" : k(r.gain), base ? "" : pm(r.gainSe), base ? "" : c(r.pHolm, "p"), c(r.pay, "eur"), c(1.96 * r.paySe, "eur"), net(r, `I${n}`, `C${n}`), k(q.qini), ...(reached ? [c(reached[m], "pct")] : [])]; })];
  const shares = [[t("cMethod"), t("share"), t("cOffers"), t("cPrevented"), "± 95%", t("x_pay"), t("x_payErr"), t("cNet")]];
  for (const m of METHODS) for (const r of result.methods[m].shares) { const n = shares.length + 1; shares.push([methodName(m), c(r.share, "pct"), c(r.offers, "int"), k(r.prevented), pm(r.se), c(r.pay, "eur"), c(1.96 * r.paySe, "eur"), net(r, `F${n}`, `C${n}`)]); }
  const segments = [[t("sSeg"), t("sN"), t("x_with"), t("sWithout"), t("x_points"), t("x_from"), t("x_to"), t("sP")],
    ...result.segments.map((s) => (s.small ? [segName(s), c(s.n, "int"), t("small")] : [segName(s), c(s.n, "int"), c(s.rateTreated, "pct"), c(s.rateControl, "pct"), pts(s.effect), pts(s.lo), pts(s.hi), c(s.pHolm, "p")]))];
  const val = (r, x) => c(x, r.level === null ? "dec" : "pct");
  const chosen = [[t("wWhat"), t("x_group"), t("wChosen"), t("wAll"), t("wGap"), t("wUsed")], ...who.map((r) => [r.col, r.level ?? "", val(r, r.chosen), val(r, r.everyone), c(r.gap, "dec"), t(r.used ? "yes" : "no")])];
  const groups = [[t("wWhat"), t("x_group"), t("x_offered"), t("x_notOffered"), t("wGap"), t("x_p"), t("sP")], ...result.balance.map((r) => [r.col, r.level ?? "", val(r, r.offered), val(r, r.notOffered), c(r.gap, "dec"), c(r.p, "p"), c(r.pHolm, "p")])];

  return writeXlsx([
    { name: t("x_summary"), rows: summary, widths: [72, 32, 36], header: false },
    { name: t("x_methods"), rows: methods, widths: [38, 12, 10, 14, 10, 16, 10, 12, 22, 16, 16, 16, 18] },
    { name: t("x_shares"), rows: shares, widths: [38, 12, 10, 14, 10, 22, 16, 16] },
    { name: t("x_segments"), rows: segments, widths: [64, 10, 14, 14, 16, 10, 10, 14] },
    { name: t("x_who"), rows: chosen, widths: [30, 24, 18, 14, 14, 16] },
    { name: t("x_groups"), rows: groups, widths: [30, 24, 14, 16, 14, 10, 14] },
  ]);
}
