// The "who to keep" page: read the pilot, match its columns, run web/engine.js, show the results.
import { createI18n } from "./design/i18n.js";
import { readTable, matchColumns, savedMapping, rememberMapping, normalise } from "./design/table.js";
import { analyse, segmentName } from "./engine.js";

const FIELDS = [
  { key: "treated", required: true, aliases: ["treatment", "offered", "trattato", "offerto", "programme", "program", "arm"] },
  { key: "left", required: true, aliases: ["left_12m", "resigned", "quit", "exit", "dimesso", "uscito", "dimissioni"] },
  { key: "salary", required: false, aliases: ["base_salary_eur", "salary_eur", "base_salary", "pay", "retribuzione", "ral", "stipendio"] },
];
const PROTECTED = /^(gender|sex|sesso|genere|age|eta|nationality|nazionalita|citizenship|ethnicity|disability|employee_id|id|matricola|name|nome)$/;
const DEFAULT_SEGMENTS = ["months_since_promotion", "compa_ratio"];

const T = {
  en: {
    brand: "Retention uplift", eyebrow: "Who to keep · from your own retention pilot",
    title: "Who should the retention programme go to?",
    lead: "Load a pilot in which a programme was offered at random to some employees and not others, with who resigned afterwards. You get the average effect, where it works and where it does not, and how many resignations each share of offers would prevent, in people and in euros.",
    privacy: "Your file stays on this computer: it is read by this page and sent nowhere. Go offline after the page has loaded and it still works.",
    step1: "Your pilot",
    step1sub: "One row per employee in the pilot: whether they were offered the programme (1 or 0), whether they resigned in the period you follow (1 or 0), and any columns you know from before the pilot: pay against band, engagement, tenure, department.",
    drop: "Choose the file, or drop it here", dropHint: ".xlsx or .csv", sample: "Try it on the example: a simulated pilot of 3,443 people",
    step2: "Check the columns and the costs", none: "— not in the file —",
    f_treated: "Offered the programme", f_left: "Resigned", f_salary: "Annual pay",
    h_treated: "1 or 0, assigned at random", h_left: "1 or 0, over the period followed", h_salary: "optional: values each resignation at its own pay",
    segTitle: "Segments to test (up to three, named before the pilot)",
    segSub: "Numbers are cut into thirds. Choose what your exit interviews already point to; testing every column finds effects that are not there.",
    featTitle: "Columns the risk model may use",
    featSub: "Only what was known before the pilot. Sex, age and nationality are left out by default: use them to check who is chosen, not to choose.",
    cost: "Cost of one offer (€)", costHint: "Manager and HR time plus any budget",
    repl: "Cost of one resignation (% of annual pay)", replHint: "21% is the typical figure in Boushey and Glynn (2012)",
    avgPay: "Average annual pay (€)", avgPayHint: "Used when the file has no pay column",
    run: "Show the results",
    errMissing: "These columns are needed: {cols}.", errRead: "The file could not be read: {msg}", errEmpty: "The file has no rows.",
    errArms: "Each arm needs at least 20 people: the file has {nt} offered and {nc} not offered.",
    errEvents: "There are fewer than 10 resignations: too few to say anything.",
    errSkip: "{n} rows were left out because the offered or resigned column was not 1 or 0, for example row {row}: “{value}”.",
    errBlank: "{n} rows have an empty offered or resigned cell, read as “no”.",
    missing: "missing", other: "other", everyone: "everyone",
    errTooMany: "Choose at most three segment columns.",
    kN: "People in the pilot", kWith: "Resigned, offered", kWithout: "Resigned, not offered", kEffect: "Effect",
    kEffectSub: "95% interval {lo} to {hi}",
    segResTitle: "Where it works and where it does not",
    segSub2: "The programme's effect in each segment: resignation rate with it minus without it.",
    sSeg: "Segment", sN: "People", sWithout: "Resigned without", sEffect: "Effect", sCi: "95% interval", sP: "Adjusted p",
    small: "fewer than 10 per arm: not tested",
    segNote: "A negative effect means fewer resignations with the programme. The adjusted p-value corrects for testing several segments at once (Holm): below 0.05 is a finding, above it a hypothesis for the next wave.",
    curveTitle: "How many to offer it to",
    curveSub: "Resignations prevented per 1,000 employees, against offering it to nobody, if the programme went to the given share of people, chosen two ways. Every person is scored by models that never saw them (five-fold cross-fitting).",
    cShare: "Offered to", cRandom: "At random", cRisk: "Highest risk first", cRule: "Risk × segment response", cNet: "Net value, risk × segment",
    bestNote: "On this pilot the best net value comes from offering it to {share} of people chosen by risk × segment response: {value}. Offering it to everyone: {all}.",
    bestNone: "On this pilot no share of offers pays for itself at these costs. Offering it to everyone: {all}.",
    rulesTitle: "Before acting on it",
    rule1: "One pilot overstates what any rule will deliver: the rule is chosen and judged on the same people. Confirm it on a second wave before rolling it out.",
    rule2: "Use it to decide the order and size of a supportive offer, never to withhold pay, promotion or development from anyone.",
    rule3: "A rule that allocates something at work is high-risk under the AI Act if a model decides it: see the <a href=\"https://github.com/D0M3N1C0X/ai-act-hr-readiness-kit\">AI Act HR readiness kit</a>.",
    print: "Print",
    foot: "The calculations are the same as the <a href=\"https://github.com/D0M3N1C0X/retention-uplift\">repository's</a>, checked against its Python on every change. Built by Domenico Perroni.",
  },
  it: {
    brand: "Retention uplift", eyebrow: "Chi trattenere · dal tuo pilota di retention",
    title: "A chi dare il programma di retention?",
    lead: "Carica un pilota in cui un programma è stato offerto a caso ad alcuni dipendenti e non ad altri, con chi si è dimesso dopo. Ottieni l'effetto medio, dove funziona e dove no, e quante dimissioni eviterebbe ogni quota di offerte, in persone e in euro.",
    privacy: "Il file resta su questo computer: lo legge questa pagina e non viene inviato da nessuna parte. Dopo il caricamento della pagina funziona anche offline.",
    step1: "Il tuo pilota",
    step1sub: "Una riga per dipendente del pilota: se gli è stato offerto il programma (1 o 0), se si è dimesso nel periodo osservato (1 o 0) e le colonne note prima del pilota: retribuzione rispetto alla fascia, engagement, anzianità, reparto.",
    drop: "Scegli il file, o trascinalo qui", dropHint: ".xlsx o .csv", sample: "Prova con l'esempio: un pilota simulato di 3.443 persone",
    step2: "Controlla le colonne e i costi", none: "— non nel file —",
    f_treated: "Programma offerto", f_left: "Dimesso", f_salary: "Retribuzione annua",
    h_treated: "1 o 0, assegnato a caso", h_left: "1 o 0, nel periodo osservato", h_salary: "facoltativa: valuta ogni dimissione sulla retribuzione della persona",
    segTitle: "Segmenti da verificare (al massimo tre, scelti prima del pilota)",
    segSub: "I numeri sono divisi in terzi. Scegli ciò che le interviste di uscita già indicano: provare tutte le colonne trova effetti che non ci sono.",
    featTitle: "Colonne che il modello di rischio può usare",
    featSub: "Solo ciò che era noto prima del pilota. Sesso, età e nazionalità sono escluse in partenza: servono a controllare chi viene scelto, non a scegliere.",
    cost: "Costo di un'offerta (€)", costHint: "Tempo di responsabile e HR più l'eventuale budget",
    repl: "Costo di una dimissione (% della retribuzione annua)", replHint: "21% è il valore tipico in Boushey e Glynn (2012)",
    avgPay: "Retribuzione annua media (€)", avgPayHint: "Usata se il file non ha la colonna della retribuzione",
    run: "Mostra i risultati",
    errMissing: "Servono queste colonne: {cols}.", errRead: "Il file non si legge: {msg}", errEmpty: "Il file non ha righe.",
    errArms: "Ogni gruppo ha bisogno di almeno 20 persone: il file ne ha {nt} con l'offerta e {nc} senza.",
    errEvents: "Ci sono meno di 10 dimissioni: troppo poche per dire qualcosa.",
    errSkip: "{n} righe sono state escluse perché la colonna dell'offerta o delle dimissioni non era 1 o 0, per esempio la riga {row}: “{value}”.",
    errBlank: "{n} righe hanno vuota la cella dell'offerta o delle dimissioni: vale come “no”.",
    missing: "mancante", other: "altro", everyone: "tutti",
    errTooMany: "Scegli al massimo tre colonne per i segmenti.",
    kN: "Persone nel pilota", kWith: "Dimessi, con offerta", kWithout: "Dimessi, senza offerta", kEffect: "Effetto",
    kEffectSub: "intervallo al 95% da {lo} a {hi}",
    segResTitle: "Dove funziona e dove no",
    segSub2: "L'effetto del programma in ogni segmento: tasso di dimissioni con il programma meno quello senza.",
    sSeg: "Segmento", sN: "Persone", sWithout: "Dimessi senza", sEffect: "Effetto", sCi: "Intervallo al 95%", sP: "p corretto",
    small: "meno di 10 per gruppo: non verificato",
    segNote: "Un effetto negativo vuol dire meno dimissioni con il programma. Il p corretto tiene conto dei molti segmenti verificati insieme (Holm): sotto 0,05 è un risultato, sopra un'ipotesi per la prossima ondata.",
    curveTitle: "A quanti offrirlo",
    curveSub: "Dimissioni evitate ogni 1.000 dipendenti, rispetto a non offrirlo a nessuno, se il programma andasse alla quota indicata di persone, scelte in due modi. Ogni persona riceve un punteggio da modelli che non l'hanno vista (cross-fitting in cinque parti).",
    cShare: "Offerto a", cRandom: "A caso", cRisk: "Prima il rischio più alto", cRule: "Rischio × risposta del segmento", cNet: "Valore netto, rischio × segmento",
    bestNote: "Su questo pilota il valore netto migliore viene dall'offrirlo al {share} delle persone scelte con rischio × risposta del segmento: {value}. Offrirlo a tutti: {all}.",
    bestNone: "Su questo pilota nessuna quota di offerte si ripaga con questi costi. Offrirlo a tutti: {all}.",
    rulesTitle: "Prima di agire",
    rule1: "Un solo pilota sopravvaluta ciò che ogni regola renderà: la regola è scelta e giudicata sulle stesse persone. Confermala su una seconda ondata prima di estenderla.",
    rule2: "Usalo per decidere l'ordine e la dimensione di un'offerta di sostegno, mai per negare a qualcuno retribuzione, promozioni o sviluppo.",
    rule3: "Una regola che assegna qualcosa sul lavoro è ad alto rischio per l'AI Act se la decide un modello: vedi il <a href=\"https://github.com/D0M3N1C0X/ai-act-hr-readiness-kit\">kit di preparazione all'AI Act per HR</a>.",
    print: "Stampa",
    foot: "I calcoli sono gli stessi del <a href=\"https://github.com/D0M3N1C0X/retention-uplift\">repository</a>, verificati contro il suo Python a ogni modifica. Realizzato da Domenico Perroni.",
  },
};

const i18n = createI18n(T, "en");
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
let table = null, mapping = {}, result = null, segChoice = [], featChoice = [];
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
    read = typeof fileOrText === "string" ? await readTable(new File([fileOrText], name, { type: "text/csv" }), { fields: FIELDS }) : await readTable(fileOrText, { fields: FIELDS });
  } catch (err) { message("errore", i18n.t("errRead", { msg: err.message })); return; }
  if (!read.rows.length) { message("errore", i18n.t("errEmpty")); return; }
  table = read;
  $("file-name").textContent = name || fileOrText.name;
  $("drop").classList.add("is-done");
  mapping = matchColumns(table.headers, FIELDS, savedMapping("uplift", table.headers)).mapping;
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

function run() {
  message("avviso", "");
  const missing = FIELDS.filter((f) => f.required && !mapping[f.key]).map((f) => i18n.t(`f_${f.key}`));
  if (missing.length) { message("avviso", i18n.t("errMissing", { cols: missing.join(", ") })); return; }
  segChoice = [...$("seg-cols").querySelectorAll("input:checked")].map((c) => c.dataset.col);
  featChoice = [...$("feat-cols").querySelectorAll("input:checked")].map((c) => c.dataset.col);
  if (segChoice.length > 3) { message("avviso", i18n.t("errTooMany")); return; }
  rememberMapping("uplift", table.headers, mapping);
  result = analyse(table.rows, {
    treated: mapping.treated, left: mapping.left, salary: mapping.salary, features: featChoice, segments: segChoice,
    decimalComma: table.decimalComma, avgSalary: Number($("stipendio").value) || 0,
    replacementShare: (Number($("sostituzione").value) || 0) / 100, planCost: Number($("costo").value) || 0,
  });
  const notes = [];
  if (result.error === "arms") notes.push(i18n.t("errArms", { nt: result.nt, nc: result.nc }));
  if (result.error === "events") notes.push(i18n.t("errEvents"));
  if (result.skipped) notes.push(i18n.t("errSkip", { n: i18n.number(result.skipped), row: result.errors[0]?.row, value: result.errors[0]?.value }));
  if (result.blanks) notes.push(i18n.t("errBlank", { n: i18n.number(result.blanks) }));
  message("avviso", notes.join(" "));
  if (result.error) { $("risultati").style.display = "none"; return; }
  draw();
  $("risultati").style.display = "block";
  reveal("risultati");
}

const segName = (s) => segmentName(s.parts, { missing: i18n.t("missing"), other: i18n.t("other"), number: (x) => i18n.number(x, Math.abs(x) >= 100 || Number.isInteger(x) ? 0 : 2) }) || i18n.t("everyone");

function draw() {
  if (!result || result.error) return;
  const o = result.overall;
  $("kpis").innerHTML = [
    [i18n.t("kN"), i18n.number(result.n, 0), ""], [i18n.t("kWith"), pct(o.rateTreated), ""],
    [i18n.t("kWithout"), pct(o.rateControl), ""],
    [i18n.t("kEffect"), points(o.effect), i18n.t("kEffectSub", { lo: points(o.lo), hi: points(o.hi) })],
  ].map(([k, v, s]) => `<div class="s-kpi"><div class="k">${esc(k)}</div><div class="v">${esc(v)}</div>${s ? `<div class="k">${esc(s)}</div>` : ""}</div>`).join("");

  $("seg-sub").textContent = i18n.t("segSub2");
  $("tab-seg").innerHTML = `<thead><tr><th>${esc(i18n.t("sSeg"))}</th><th class="num">${esc(i18n.t("sN"))}</th><th class="num">${esc(i18n.t("sWithout"))}</th><th class="num">${esc(i18n.t("sEffect"))}</th><th class="num">${esc(i18n.t("sCi"))}</th><th class="num">${esc(i18n.t("sP"))}</th></tr></thead><tbody>` +
    result.segments.map((s) => s.small
      ? `<tr><td>${esc(segName(s))}</td><td class="num">${i18n.number(s.n, 0)}</td><td class="num" colspan="4">${esc(i18n.t("small"))}</td></tr>`
      : `<tr><td>${esc(segName(s))}</td><td class="num">${i18n.number(s.n, 0)}</td><td class="num">${pct(s.rateControl)}</td><td class="num">${points(s.effect)}</td><td class="num">${points(s.lo)} … ${points(s.hi)}</td><td class="num">${i18n.number(s.pHolm, 3)}</td></tr>`).join("") + "</tbody>";

  const per = (x) => i18n.number(x * 1000, 0);
  $("tab-curve").innerHTML = `<thead><tr><th>${esc(i18n.t("cShare"))}</th><th class="num">${esc(i18n.t("cRandom"))}</th><th class="num">${esc(i18n.t("cRisk"))}</th><th class="num">${esc(i18n.t("cRule"))}</th><th class="num">${esc(i18n.t("cNet"))}</th></tr></thead><tbody>` +
    result.curve.map((c) => `<tr${c === result.best && c.netRule > 0 ? ' class="row-best"' : ""}><td>${pct(c.share, 0)}</td><td class="num">${per(c.random)}</td><td class="num">${per(c.risk.mean)} ± ${per(1.96 * c.risk.se)}</td><td class="num">${per(c.rule.mean)} ± ${per(1.96 * c.rule.se)}</td><td class="num">${money(c.netRule)}</td></tr>`).join("") + "</tbody>";
  const all = result.curve[result.curve.length - 1].netRule;
  $("best-note").textContent = result.best.netRule > 0
    ? i18n.t("bestNote", { share: pct(result.best.share, 0), value: money(result.best.netRule), all: money(all) })
    : i18n.t("bestNone", { all: money(all) });
}

$("file").addEventListener("change", (e) => e.target.files[0] && load(e.target.files[0]));
const drop = $("drop");
drop.addEventListener("dragover", (e) => { e.preventDefault(); drop.classList.add("is-over"); });
drop.addEventListener("dragleave", () => drop.classList.remove("is-over"));
drop.addEventListener("drop", (e) => { e.preventDefault(); drop.classList.remove("is-over"); if (e.dataTransfer.files[0]) load(e.dataTransfer.files[0]); });
$("esempio").addEventListener("click", async () => load(await (await fetch("sample_pilot.csv")).text(), "sample_pilot.csv"));
$("calcola").addEventListener("click", run);
$("stampa").addEventListener("click", () => window.print());
i18n.onChange(() => { if (table) drawMapping(); draw(); });
i18n.apply();
