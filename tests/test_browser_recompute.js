/* The browser's recomputation must land on the published numbers EXACTLY.
   This runs the real docs/assets/vtbverify.js + mt19937.js against the real
   released data, with no Python in the loop. If it fails, the page would show
   a reader a number the pipeline did not produce.
   Run: node tests/test_browser_recompute.js */
"use strict";
const fs = require("fs"), path = require("path");
const ROOT = path.join(__dirname, "..");
global.window = global;
require(path.join(ROOT, "docs", "assets", "mt19937.js"));
require(path.join(ROOT, "docs", "assets", "vtbverify.js"));
const V = global.VTBVerify;
const D = path.join(ROOT, "docs", "data", "v2");
const L = n => JSON.parse(fs.readFileSync(path.join(D, n), "utf8"));
const S = L("sufficient.json"), VER = L("verifiers.json"),
      J = L("judges.json"), C = L("calibration.json");
const OPT = { resamples: S.recompute.resamples, seed: S.recompute.seed };

let fails = [], checks = 0;
const ck = (n, c, d) => { checks++; if (!c) fails.push(n + ": " + (d || "")); };
const near = (a, b, t) => V.agrees(a, b, t === undefined ? 1e-12 : t);

/* 1. verifier endpoint: point estimates AND interval endpoints */
for (const m of Object.keys(S.verifier_deterministic.per_model)) {
  const got = V.verifier(S.verifier_deterministic.per_model[m].clusters, OPT);
  const want = VER.per_model[m];
  for (const k of ["detection_E0", "false_alarm_E1", "youden_j", "balanced_accuracy"]) {
    ck(`${m} ${k} value`, near(got[k].value, want[k].value),
       `${got[k].value} vs ${want[k].value}`);
    ck(`${m} ${k} CI lo`, near(got[k].ci95[0], want[k].ci95[0]),
       `${got[k].ci95[0]} vs ${want[k].ci95[0]}`);
    ck(`${m} ${k} CI hi`, near(got[k].ci95[1], want[k].ci95[1]),
       `${got[k].ci95[1]} vs ${want[k].ci95[1]}`);
  }
  ck(`${m} E0 denominator`, got.detection_E0.denominator === want.n_E0,
     `${got.detection_E0.denominator} vs ${want.n_E0}`);
  ck(`${m} E1 denominator`, got.false_alarm_E1.denominator === want.n_E1);
}

/* 2. judge identification, exclude-abstentions policy, against judges.json */
for (const j of Object.keys(S.judge_identification_E0.per_judge)) {
  const blk = S.judge_identification_E0.per_judge[j].clusters_by_model;
  for (const m of Object.keys(blk)) {
    const got = V.judge(blk[m], "exclude", OPT);
    const want = J.per_judge[j].per_verifier_identification_E0[m];
    ck(`${j}/${m} rate`, near(got.value, want.value), `${got.value} vs ${want.value}`);
    ck(`${j}/${m} n`, got.denominator === want.n, `${got.denominator} vs ${want.n}`);
    ck(`${j}/${m} CI lo`, near(got.ci95[0], want.ci95[0]));
    ck(`${j}/${m} CI hi`, near(got.ci95[1], want.ci95[1]));
  }
}

/* 3. the other two abstention policies must stay inside [exclude-consistent] bounds */
for (const j of Object.keys(S.judge_identification_E0.per_judge)) {
  const blk = S.judge_identification_E0.per_judge[j].clusters_by_model;
  for (const m of Object.keys(blk)) {
    const f = V.judge(blk[m], "count_as_false", OPT);
    const t = V.judge(blk[m], "count_as_true", OPT);
    ck(`${j}/${m} count_as_false <= count_as_true`, f.value <= t.value + 1e-12,
       `${f.value} > ${t.value}`);
    ck(`${j}/${m} same denominator under both common policies`,
       f.denominator === t.denominator);
  }
}

/* 4. paired contrasts on the deterministic endpoint */
const per = S.verifier_deterministic.per_model;
const detStat = cs => { let a = 0, b = 0; for (const c of cs) { a += c.E0_detected; b += c.E0_n; } return b ? a / b : null; };
for (const adj of VER.adjacent_contrasts) {
  const got = V.pairedContrast(per[adj.higher].clusters, per[adj.lower].clusters, detStat, OPT);
  ck(`contrast ${adj.higher}>${adj.lower} diff`, near(got.diff, adj.diff),
     `${got.diff} vs ${adj.diff}`);
  ck(`contrast ${adj.higher}>${adj.lower} CI lo`, near(got.ci95[0], adj.ci95[0]),
     `${got.ci95[0]} vs ${adj.ci95[0]}`);
  ck(`contrast ${adj.higher}>${adj.lower} CI hi`, near(got.ci95[1], adj.ci95[1]));
  ck(`contrast ${adj.higher}>${adj.lower} separation verdict`,
     got.separated === adj.separated);
}

/* 5. calibration accuracy, keyed classes only */
for (const j of Object.keys(S.control_calibration.per_judge)) {
  const got = V.calibration(S.control_calibration.per_judge[j].by_class,
                            S.control_calibration.keyed_classes);
  const want = C.per_judge[j];
  ck(`${j} calibration decided`, got.n_decided === want.n_decided,
     `${got.n_decided} vs ${want.n_decided}`);
  ck(`${j} calibration correct`, got.n_correct === want.n_correct);
  ck(`${j} calibration accuracy`, near(got.accuracy, want.accuracy_on_decided));
  for (const k of S.control_calibration.unscorable_classes)
    if (got.per_class[k])
      ck(`${j} ${k} unscored`, got.per_class[k].accuracy === null);
}

/* 6. the engine must be deterministic across repeated calls */
const a = V.verifier(per.qwen38_27.clusters, OPT);
const b = V.verifier(per.qwen38_27.clusters, OPT);
ck("engine is deterministic", JSON.stringify(a) === JSON.stringify(b));

console.log(`${checks} checks, ${fails.length} failures`);
fails.slice(0, 25).forEach(f => console.log("  FAIL " + f));
process.exit(fails.length ? 1 : 0);
