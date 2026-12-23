/* JS/Python numerical agreement.
   The playground derives and formats numbers in the browser. This checks that
   the browser's arithmetic and rounding agree with the Python build, so a
   reader never sees a figure the pipeline did not produce.
   Run: node tests/test_js_python_parity.js */
"use strict";
const fs = require("fs"), path = require("path");
const ROOT = path.join(__dirname, "..");
const D = path.join(ROOT, "docs", "data", "v2");
const L = n => JSON.parse(fs.readFileSync(path.join(D, n), "utf8"));

// Load the browser chart module the same way the page does.
global.window = global;
require(path.join(ROOT, "docs", "assets", "vtbchart.js"));
const { fmt, pct } = global.VTBChart;

let fails = [], checks = 0;
function ck(name, cond, detail) { checks++; if (!cond) fails.push(name + ": " + (detail || "")); }

const V = L("verifiers.json"), J = L("judges.json"), C = L("calibration.json");

// 1. derived metrics recomputed in JS must match the Python-built values
for (const m of Object.keys(V.per_model)) {
  const d = V.per_model[m];
  const tpr = d.detection_E0.value, fpr = d.false_alarm_E1.value;
  ck(`JS Youden J matches Python for ${m}`,
     Math.abs((tpr - fpr) - d.youden_j.value) < 1e-12,
     `${tpr - fpr} vs ${d.youden_j.value}`);
  ck(`JS balanced accuracy matches Python for ${m}`,
     Math.abs(((tpr + (1 - fpr)) / 2) - d.balanced_accuracy.value) < 1e-12);
}

// 2. formatting must be stable and lossless to 3 dp
for (const m of Object.keys(V.per_model)) {
  const v = V.per_model[m].detection_E0.value;
  const s = fmt(v, 3);
  ck(`fmt round-trips within 5e-4 for ${m}`, Math.abs(parseFloat(s) - v) < 5e-4,
     `${s} vs ${v}`);
  ck(`fmt gives 3 decimals for ${m}`, /^\d+\.\d{3}$/.test(s), s);
}
ck("fmt handles null", fmt(null) === "n/a");
ck("fmt handles undefined", fmt(undefined) === "n/a");
ck("pct formats a rate", pct(0.8778, 1) === "87.8%", pct(0.8778, 1));

// 3. calibration accuracy recomputed from counts
for (const j of Object.keys(C.per_judge)) {
  const d = C.per_judge[j];
  if (d.n_decided > 0) {
    ck(`JS accuracy from counts matches Python for ${j}`,
       Math.abs(d.n_correct / d.n_decided - d.accuracy_on_decided) < 1e-12);
  }
}

// 4. judge schema validity recomputed from counts
for (const j of Object.keys(J.per_judge)) {
  const d = J.per_judge[j];
  ck(`JS schema validity from counts matches Python for ${j}`,
     Math.abs(d.n_valid / d.n_requested - d.schema_validity) < 1e-12);
}

// 5. every CI must bracket its point estimate (the chart draws them together)
for (const m of Object.keys(V.per_model)) {
  for (const k of ["detection_E0", "false_alarm_E1", "youden_j", "balanced_accuracy"]) {
    const d = V.per_model[m][k];
    if (d.ci95 && d.ci95[0] !== null) {
      ck(`${m} ${k} point within CI as drawn`,
         d.ci95[0] - 1e-9 <= d.value && d.value <= d.ci95[1] + 1e-9,
         `${d.value} not in [${d.ci95}]`);
    }
  }
}

fails.forEach(f => console.log("FAIL " + f));
console.log(`js/python parity: ${checks} checks, ${fails.length} failures`);
process.exit(fails.length ? 1 : 0);
