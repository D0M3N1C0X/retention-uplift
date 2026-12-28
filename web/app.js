// The "who to keep" page: read the pilot, match its columns, run web/engine.js, show the results.
import { createI18n } from "./design/i18n.js";
import { readTable, matchColumns, savedMapping, rememberMapping, normalise } from "./design/table.js";
import { analyse, METHODS, SHARES, segmentName, treatTop, profile } from "./engine.js";
import { intervals, curves } from "./charts.js";
import { workbook } from "./report.js";
import { T } from "./text.js";

const FIELDS = [
  { key: "treated", required: true, aliases: ["treatment", "offered", "trattato", "offerto", "programme", "program", "arm"] },
  { key: "left", required: true, aliases: ["left_12m", "resigned", "quit", "exit", "dimesso", "uscito", "dimissioni"] },
  { key: "salary", required: false, aliases: ["base_salary_eur", "salary_eur", "base_salary", "pay", "retribuzione", "ral", "stipendio"] },
];
const PROTECTED = /^(gender|sex|sesso|genere|age|eta|nationality|nazionalita|citizenship|ethnicity|disability|employee_id|id|matricola|name|nome)$/;
const IDENTIFIER = /^(employee_?(id|code|number)|id|matricola|codice|badge|name|nome|surname|cognome|e_?mail)$/;
const DEFAULT_SEGMENTS = ["months_since_promotion", "compa_ratio"];

const i18n = createI18n(T, "en");
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
let table = null, mapping = {}, result = null, segChoice = [], featChoice = [], evidence = null, fileName = "";
let method = "rule", share = 0.2;
const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
const reveal = (id) => $(id).scrollIntoView({ behavior: still ? "auto" : "smooth", block: "start" });
const message = (id, text) => { const el = $(id); el.textContent = text || ""; el.classList.toggle("is-shown", !!text); };
const points = (x) => `${x > 0 ? "+" : x < 0 ? "−" : ""}${i18n.number(Math.abs(x) * 100, 1)}`;
const pct = (x, d = 1) => i18n.percent(x, d);
const money = (x) => i18n.money(Math.round(x), 0);

function others() {
  return table.headers.filter((h) => !Object.values(mapping).includes(h));
}

async function load(fileOrText, name) {
  message("errore", "");
  let read;
  try {
    read = typeof fileOrText === "string" ? await readTable(new File([fileOrText], name, { type: "text/csv" }), { fields: FIELDS, loose: true }) : await readTable(fileOrText, { fields: FIELDS, loose: true });
  } catch (err) { message("errore", i18n.t("errRead", { msg: err.message })); return; }
  if (!read.rows.length) { message("errore", i18n.t("errEmpty")); return; }
  table = read;
  fileName = name || fileOrText.name;
  $("file-name").textContent = fileName;
  result = null; job++;
  $("drop").classList.add("is-done");
  mapping = matchColumns(table.headers, FIELDS, savedMapping("uplift", table.headers), { loose: true }).mapping;
  const rest = others();
  segChoice = rest.filter((h) => DEFAULT_SEGMENTS.includes(normalise(h))).slice(0, 2);
  featChoice = rest.filter((h) => !PROTECTED.test(normalise(h)));
  drawMapping();
  $("colonne").style.display = "block";
  $("risultati").style.display = "none";
  reveal("colonne");
}

function drawMapping() {
  const opts = (sel) => `<option value="">${esc(i18n.t("none"))}</option>` +
    table.headers.map((h) => `<option${h === sel ? " selected" : ""}>${esc(h)}</option>`).join("");
  $("mappa").innerHTML = FIELDS.map((f) => `<div class="s-map-row${f.required && !mapping[f.key] ? " is-missing" : ""}">
      <label class="need" for="m-${f.key}">${esc(i18n.t(`f_${f.key}`))}${f.required ? " *" : ""}<small>${esc(i18n.t(`h_${f.key}`))}</small></label>
      <select class="s-select" id="m-${f.key}" data-key="${f.key}">${opts(mapping[f.key])}</select></div>`).join("");
  $("mappa").querySelectorAll("select").forEach((s) => s.addEventListener("change", () => {
    mapping[s.dataset.key] = s.value || undefined;
    const rest = others();
    segChoice = segChoice.filter((h) => rest.includes(h));
    featChoice = featChoice.filter((h) => rest.includes(h));
    drawMapping();
  }));
  const box = (id, chosen) => {
    $(id).innerHTML = others().map((h, i) => `<label><input type="checkbox" data-col="${esc(h)}" id="${id}-${i}"${chosen.includes(h) ? " checked" : ""}> ${esc(h)}</label>`).join("");
  };
  box("seg-cols", segChoice);
  box("feat-cols", featChoice);
  $("campo-stip").style.display = mapping.salary ? "none" : "";
}

async function run() {
  message("avviso", "");
  const missing = FIELDS.filter((f) => f.required && !mapping[f.key]).map((f) => i18n.t(`f_${f.key}`));
  if (missing.length) { message("avviso", i18n.t("errMissing", { cols: missing.join(", ") })); return; }
  segChoice = [...$("seg-cols").querySelectorAll("input:checked")].map((c) => c.dataset.col);
  featChoice = [...$("feat-cols").querySelectorAll("input:checked")].map((c) => c.dataset.col);
  if (segChoice.length > 3) { message("avviso", i18n.t("errTooMany")); return; }
  rememberMapping("uplift", table.headers, mapping, { device: true });
  const config = { treated: mapping.treated, left: mapping.left, salary: mapping.salary, features: featChoice, segments: segChoice,
    describe: table.headers.filter((h) => h !== mapping.treated && h !== mapping.left && !IDENTIFIER.test(normalise(h))),
    decimalComma: table.decimalComma, avgSalary: Number($("stipendio").value) || 0 };
  const mine = ++job;
  busy(0);
  try {
    const res = await compute({ id: mine, rows: table.rows, config }, busy);
    if (mine !== job) return;
    result = res;
  } catch (err) {
    if (mine === job) { message("avviso", i18n.t("errRun", { msg: err.message })); $("risultati").style.display = "none"; }
    return;
  } finally { if (mine === job) busy(null); }
  const notes = [];
  if (result.error === "arms") notes.push(i18n.t("errArms", { nt: result.nt, nc: result.nc }));
  if (result.error === "events") notes.push(i18n.t("errEvents"));
  if (result.skipped) notes.push(i18n.t("errSkip", { n: i18n.number(result.skipped), row: result.errors[0]?.row, value: result.errors[0]?.value }));
  if (result.blanks) notes.push(i18n.t("errBlank", { n: i18n.number(result.blanks) }));
  message("avviso", notes.join(" "));
  if (result.error) { $("risultati").style.display = "none"; return; }
  $("risultati").style.display = "block";
  draw();
  reveal("risultati");
}

// The calculations run in a worker, started with the page so that it works offline; without one, on the page itself.
let job = 0, worker = null;
const waiting = new Map();
try {
  worker = new Worker("worker.js", { type: "module" });
  worker.onmessage = ({ data }) => {
    const w = waiting.get(data.id);
    if (!w) return;
    if (data.share !== undefined) { w.onStep(data.share); return; }
    waiting.delete(data.id);
    if (data.error) w.reject(new Error(data.error)); else w.resolve(data.result);
  };
  worker.onerror = () => {
    worker = null;
    for (const [id, w] of waiting) { waiting.delete(id); w.fallback(); }
  };
} catch { worker = null; }

function compute({ id, rows, config }, step) {
  const here = () => new Promise((ok, no) => setTimeout(() => { try { ok(analyse(rows, config)); } catch (err) { no(err); } }, 30));
  const onStep = (x) => { if (id === job) step(x); };
  if (!worker) return here();
  return new Promise((resolve, reject) => {
    waiting.set(id, { resolve, reject, onStep, fallback: () => here().then(resolve, reject) });
    worker.postMessage({ id, rows, config });
  });
}

function busy(x) {
  $("calcola").disabled = x !== null;
  $("calcola").textContent = x === null ? i18n.t("run") : i18n.t("running", { share: pct(x, 0) });
}

const segName = (s) => segmentName(s.parts, { missing: i18n.t("missing"), other: i18n.t("other"), number: (x) => i18n.number(x, Math.abs(x) >= 100 || Number.isInteger(x) ? 0 : 2) }) || i18n.t("everyone");
const methodName = (m) => i18n.t(`m_${m}`);
const per = (x, d = 0) => i18n.number(Math.round(x * 1000 * 10 ** d) / 10 ** d + 0, d);
const signed = (x) => { const n = Math.round(x * 1000); return `${n > 0 ? "+" : n < 0 ? "−" : ""}${i18n.number(Math.abs(n))}`; };
const costs = () => ({ share: (Number($("sostituzione").value) || 0) / 100, offer: Number($("costo").value) || 0 });
const net = (row, c = costs()) => { const v = row.pay * c.share - row.offers * c.offer, e = 1.96 * row.paySe * c.share; return { v, lo: v - e, hi: v + e }; };
const at = (m, s = share) => result.methods[m].shares[SHARES.indexOf(s)];
const head = (cells) => `<thead><tr>${cells.map(([t, left]) => `<th${left ? "" : ' class="num"'}>${esc(t)}</th>`).join("")}</tr></thead>`;

// The simulated pilots closest in size to this one.
const closest = (sizes, n) => Object.keys(sizes).map(Number).sort((a, b) => Math.abs(Math.log(a / n)) - Math.abs(Math.log(b / n)))[0];

function verdict() {
  const out = [], s = pct(share, 0), o = result.overall;
  if (o.lo <= 0 && o.hi >= 0) out.push(i18n.t("vNoEffect"));
  if (share === 1) return [...out, i18n.t("vAll")];
  const clear = METHODS.filter((m) => m !== "risk" && at(m).pHolm < 0.05);
  for (const m of clear) out.push(i18n.t(at(m).gain > 0 ? "vBetter" : "vWorse", { m: methodName(m) }));
  if (!clear.length) out.push(i18n.t("vSame", { share: s }));
  const top = METHODS.reduce((a, m) => (at(m).prevented > at(a).prevented ? m : a));
  if (evidence && at(top).prevented > at(method).prevented && !(clear.includes(top) && at(top).gain > 0)) {
    const n = closest(evidence.choosing, result.n), c = evidence.choosing[n];
    out.push(i18n.t("vTop", { m: methodName(top), pilots: c.pilots, n: i18n.number(n), promised: i18n.number(c.kept_promised), delivered: i18n.number(c.kept_delivered), named: i18n.number(c.named_delivered), risk: i18n.number(c.methods.risk.delivered) }));
  }
  return out;
}

function balanceNote() {
  const bad = [...new Set(result.balance.filter((b) => b.pHolm < 0.05).map((b) => b.col))];
  return { bad: bad.length > 0, text: bad.length ? i18n.t("balBad", { cols: bad.join(", ") }) : i18n.t("balOk", { n: new Set(result.balance.map((b) => b.col)).size }) };
}

// Characteristics of the people the method in use would choose: the protected ones first, then the largest gaps.
function chosenProfile() {
  const list = profile(result.traits, treatTop(result.scores[method], share)).map((r) => ({ ...r, first: PROTECTED.test(normalise(r.col)),
    used: result.features.includes(r.col) || (["segments", "rule"].includes(method) && result.segmentColumns.includes(r.col)) }));
  return list.sort((a, b) => b.first - a.first || (a.first ? 0 : Math.abs(b.gap) - Math.abs(a.gap)));
}

const traitValue = (r, x) => (r.level === null ? i18n.number(x, Math.abs(x) >= 100 ? 0 : Math.abs(x) >= 10 ? 1 : 2) : pct(x, 0));
const gapText = (g) => `${g > 0.005 ? "+" : g < -0.005 ? "−" : ""}${i18n.number(Math.abs(g), 2)}`;

function controls() {
  document.querySelectorAll("[data-pick=method]").forEach((el) => { el.innerHTML = METHODS.map((m) => `<option value="${m}"${m === method ? " selected" : ""}>${esc(methodName(m))}</option>`).join(""); });
  document.querySelectorAll("[data-pick=share]").forEach((el) => { el.innerHTML = SHARES.map((s) => `<option value="${s}"${s === share ? " selected" : ""}>${esc(pct(s, 0))}</option>`).join(""); });
}

function draw() {
  if (!result || result.error || $("risultati").style.display === "none") return;
  const o = result.overall;
  $("kpis").innerHTML = [
    [i18n.t("kN"), i18n.number(result.n, 0), ""], [i18n.t("kWith"), pct(o.rateTreated), ""],
    [i18n.t("kWithout"), pct(o.rateControl), ""],
    [i18n.t("kEffect"), points(o.effect), i18n.t("kEffectSub", { lo: points(o.lo), hi: points(o.hi) })],
  ].map(([k, v, s]) => `<div class="s-kpi"><div class="k">${esc(k)}</div><div class="v">${esc(v)}</div>${s ? `<div class="k">${esc(s)}</div>` : ""}</div>`).join("");
  const bal = balanceNote();
  $("equilibrio").textContent = bal.text;
  $("equilibrio").className = `s-msg is-shown ${bal.bad ? "is-error" : "is-info"}`;

  $("seg-sub").textContent = i18n.t("segSub2");
  $("tab-seg").innerHTML = head([[i18n.t("sSeg"), 1], [i18n.t("sN")], [i18n.t("sWithout")], [i18n.t("sEffect")], [i18n.t("sCi")], [i18n.t("sP")]]) + "<tbody>" +
    result.segments.map((s) => s.small
      ? `<tr><td>${esc(segName(s))}</td><td class="num">${i18n.number(s.n, 0)}</td><td class="num" colspan="4">${esc(i18n.t("small"))}</td></tr>`
      : `<tr><td>${esc(segName(s))}</td><td class="num">${i18n.number(s.n, 0)}</td><td class="num">${pct(s.rateControl)}</td><td class="num">${points(s.effect)}</td><td class="num">${points(s.lo)} … ${points(s.hi)}</td><td class="num">${i18n.number(s.pHolm, 3)}</td></tr>`).join("") + "</tbody>";

  drawChoice();
}

// Everything that follows the method, the share and the costs.
function drawChoice() {
  if (!result || result.error || $("risultati").style.display === "none") return;
  const mine = treatTop(result.scores[method], share), size = mine.reduce((a, b) => a + b, 0);
  const same = (m) => treatTop(result.scores[m], share).reduce((a, c, i) => a + (c && mine[i]), 0) / size;
  const near = evidence && closest(evidence.reached, result.n);
  const range = (r) => `${per(r.prevented - 1.96 * r.se)} … ${per(r.prevented + 1.96 * r.se)}`;

  $("verdetto").innerHTML = verdict().map((v) => `<p>${esc(v)}</p>`).join("");
  $("graf-metodi").innerHTML = intervals({
    W: Math.max(300, $("graf-metodi").clientWidth), title: esc(i18n.t("cmpTitle")), axis: esc(i18n.t("cmpAxis")), fmt: (v) => esc(i18n.number(v)),
    rows: METHODS.map((m) => { const r = at(m); return { name: esc(methodName(m)), value: r.prevented * 1000, lo: (r.prevented - 1.96 * r.se) * 1000, hi: (r.prevented + 1.96 * r.se) * 1000, main: m === method,
      tip: esc(`${methodName(m)}\n${i18n.t("cPrevented")}: ${per(r.prevented)} (${range(r)})\n${i18n.t("cNet")}: ${money(net(r).v)}`) }; }),
  });
  $("tab-metodi").innerHTML = head([[i18n.t("cMethod"), 1], [i18n.t("cPrevented")], [i18n.t("cGain")], [i18n.t("cP")], [i18n.t("cNet")], [i18n.t("cSame")], ...(near ? [[i18n.t("cReached")]] : [])]) + "<tbody>" +
    METHODS.map((m) => { const r = at(m); return `<tr${m === method ? ' class="row-best"' : ""}><td>${esc(methodName(m))}</td><td class="num">${per(r.prevented)} ± ${per(1.96 * r.se)}</td><td class="num">${m === "risk" ? "–" : `${signed(r.gain)} ± ${per(1.96 * r.gainSe)}`}</td><td class="num">${m === "risk" ? "–" : i18n.number(r.pHolm, 3)}</td><td class="num">${money(net(r).v)}</td><td class="num">${m === method ? "–" : pct(same(m), 0)}</td>${near ? `<td class="num">${pct(evidence.reached[near][m], 0)}</td>` : ""}</tr>`; }).join("") + "</tbody>";
  $("nota-metodi").textContent = near ? i18n.t("cmpNote", { pilots: evidence.reached[near].pilots, n: i18n.number(near) }) : "";
  $("cosa-fanno").innerHTML = METHODS.map((m) => `<dt>${esc(methodName(m))}</dt><dd>${esc(i18n.t(`d_${m}`))}</dd>`).join("");

  const random = (s) => -s * result.overall.effect, values = (m) => [0, ...result.methods[m].shares.map((r) => r.prevented * 1000)];
  const others = METHODS.filter((m) => m !== method && m !== "risk");
  const legend = [["main", methodName(method)], ...(method === "risk" ? [] : [["risk", methodName("risk")]]), ["random", i18n.t("random")], ["rest", i18n.t("others")]];
  $("leg-curva").innerHTML = legend.map(([c, t]) => `<span><svg width="26" height="10" aria-hidden="true"><path d="M1 5H25" class="curve ${c}"/></svg>${esc(t)}</span>`).join("");
  $("graf-curva").innerHTML = curves({
    W: Math.max(300, $("graf-curva").clientWidth), title: esc(i18n.t("curveTitle")), xName: esc(i18n.t("curveX")), yName: esc(i18n.t("curveY")), fmt: (v) => esc(i18n.number(v)), pct: (v) => esc(pct(v, 0)), share,
    series: [...others.map((m) => ({ cls: "rest", values: values(m) })), { cls: "random", values: [0, ...SHARES.map((s) => random(s) * 1000)] },
      ...(method === "risk" ? [] : [{ cls: "risk", values: values("risk") }]),
      { cls: "main", values: values(method), band: [[0, 0], ...result.methods[method].shares.map((r) => [(r.prevented - 1.96 * r.se) * 1000, (r.prevented + 1.96 * r.se) * 1000])] }],
    tips: ["", ...SHARES.map((s) => esc([`${i18n.t("share")} ${pct(s, 0)}`, ...METHODS.map((m) => `${methodName(m)}: ${per(at(m, s).prevented)}`), `${i18n.t("random")}: ${per(random(s))}`].join("\n")))],
  });
  const rows = result.methods[method].shares, best = rows.reduce((a, r) => (net(r).v > net(a).v ? r : a));
  $("tab-curva").innerHTML = head([[i18n.t("share"), 1], [i18n.t("cOffers")], [i18n.t("random")], [methodName("risk")], ...(method === "risk" ? [] : [[methodName(method)]]), [i18n.t("cNet")], [i18n.t("sCi")]]) + "<tbody>" +
    rows.map((r, i) => { const v = net(r), k = result.methods.risk.shares[i]; return `<tr${r.share === share ? ' class="row-best"' : ""}><td>${pct(r.share, 0)}</td><td class="num">${i18n.number(r.offers)}</td><td class="num">${per(random(r.share))}</td><td class="num">${per(k.prevented)} ± ${per(1.96 * k.se)}</td>${method === "risk" ? "" : `<td class="num">${per(r.prevented)} ± ${per(1.96 * r.se)}</td>`}<td class="num">${money(v.v)}</td><td class="num">${money(v.lo)} … ${money(v.hi)}</td></tr>`; }).join("") + "</tbody>";
  $("best-note").innerHTML = moneyNotes(best).map((x) => `<p>${esc(x)}</p>`).join("");

  const who = chosenProfile(), shown = [...who.filter((r) => r.first), ...who.filter((r) => !r.first).slice(0, 8)];
  $("chi").style.display = who.length ? "" : "none";
  $("chi-sub").textContent = i18n.t("whoSub", { m: methodName(method), share: pct(share, 0) });
  $("tab-chi").innerHTML = head([[i18n.t("wWhat"), 1], [i18n.t("wChosen")], [i18n.t("wAll")], [i18n.t("wGap")], [i18n.t("wUsed")]]) + "<tbody>" +
    shown.map((r) => `<tr><td>${esc(r.col)}${r.level === null ? "" : `: ${esc(r.level)}`}</td><td class="num">${traitValue(r, r.chosen)}</td><td class="num">${traitValue(r, r.everyone)}</td><td class="num${Math.abs(r.gap) > 0.2 ? " far" : ""}">${gapText(r.gap)}</td><td class="num">${esc(i18n.t(r.used ? "yes" : "no"))}</td></tr>`).join("") + "</tbody>";
}

function moneyNotes(best) {
  const euro = (v) => ({ lo: money(v.lo), hi: money(v.hi) }), here = net(at(method)), all = net(at(method, 1));
  return [i18n.t("here", { m: methodName(method), share: pct(share, 0), offers: i18n.number(at(method).offers), prevented: per(at(method).prevented), net: money(here.v), ...euro(here) }),
    net(best).v > 0 ? i18n.t("best", { share: pct(best.share, 0), value: money(net(best).v), ...euro(net(best)) }) : i18n.t("bestNone"),
    i18n.t("all", { all: money(all.v), ...euro(all) })];
}

function download() {
  const bytes = workbook({ result, method, share, costs: costs(), t: i18n.t, methodName, segName, file: fileName,
    interval: i18n.t("kEffectSub", { lo: points(result.overall.lo), hi: points(result.overall.hi) }), words: verdict(), balance: balanceNote().text, who: chosenProfile(),
    reached: evidence && evidence.reached[closest(evidence.reached, result.n)] });
  const url = URL.createObjectURL(new Blob([bytes], { type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" }));
  const a = Object.assign(document.createElement("a"), { href: url, download: `${i18n.t("x_fileName")}.xlsx` });
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}

// One tooltip for both charts.
const tip = $("tip");
const showTip = (e) => {
  const el = e.target.closest?.("[data-tip]");
  if (!el || !el.dataset.tip) { tip.hidden = true; return; }
  tip.textContent = el.dataset.tip; tip.hidden = false;
  tip.style.left = `${Math.max(8, Math.min(innerWidth - tip.offsetWidth - 8, e.clientX + 14))}px`;
  tip.style.top = `${Math.max(8, e.clientY + 18 + tip.offsetHeight > innerHeight ? e.clientY - tip.offsetHeight - 12 : e.clientY + 18)}px`;
};
document.addEventListener("pointermove", showTip);
document.addEventListener("pointerdown", showTip);
document.addEventListener("scroll", () => { tip.hidden = true; }, { passive: true });

document.querySelectorAll("[data-pick]").forEach((el) => el.addEventListener("change", () => {
  if (el.dataset.pick === "method") method = el.value; else share = Number(el.value);
  controls(); drawChoice();
}));
for (const id of ["costo", "sostituzione"]) $(id).addEventListener("input", drawChoice);
let width = innerWidth;
addEventListener("resize", () => { if (innerWidth !== width) { width = innerWidth; drawChoice(); } });
$("file").addEventListener("change", (e) => e.target.files[0] && load(e.target.files[0]));
const drop = $("drop");
drop.addEventListener("dragover", (e) => { e.preventDefault(); drop.classList.add("is-over"); });
drop.addEventListener("dragleave", () => drop.classList.remove("is-over"));
drop.addEventListener("drop", (e) => { e.preventDefault(); drop.classList.remove("is-over"); if (e.dataTransfer.files[0]) load(e.dataTransfer.files[0]); });
$("esempio").addEventListener("click", async () => load(await (await fetch("sample_pilot.csv")).text(), "sample_pilot.csv"));
$("calcola").addEventListener("click", run);
$("stampa").addEventListener("click", () => window.print());
$("excel").addEventListener("click", download);
i18n.onChange(() => { if (table) drawMapping(); controls(); draw(); });
i18n.apply();
controls();
// What the simulations say, read with the page; without it the page leaves those columns out.
fetch("evidence.json").then((r) => (r.ok ? r.json() : null)).then((e) => { evidence = e; drawChoice(); }).catch(() => {});
