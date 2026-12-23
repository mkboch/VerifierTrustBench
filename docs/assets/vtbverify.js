/* In-browser recomputation of the published statistics.
 *
 * WHY THIS EXISTS
 *
 * A results page can either assert numbers or let the reader check them. This
 * module does the second: it reads only the released cluster-level counts
 * (docs/data/v2/sufficient.json) and recomputes the point estimates AND the
 * bootstrap interval endpoints from scratch, in the reader's own browser, then
 * compares them to the published values.
 *
 * The intervals are reproduced EXACTLY, not approximated. The build drew its
 * replicates with CPython's random.Random; mt19937.js reproduces that generator
 * and its rejection sampling bit for bit, and the published cluster labels sort
 * in the same order the build resampled them in. So a disagreement here is a
 * real disagreement, not a difference of generators.
 *
 * What this CANNOT do: reproduce a model generation. No model runs in this
 * page, no request leaves it, and aggregate counts do not contain the
 * underlying responses. Reproducing those needs the restricted records and
 * either local GPUs (level 2) or the reader's own API account (level 3).
 */
(function (global) {
  "use strict";

  function sortedKeys(clusters) { return Object.keys(clusters).sort(); }

  /* One bootstrap pass. `stat` receives the array of drawn cluster objects. */
  function bootstrap(clusters, stat, opts) {
    opts = opts || {};
    const boot = opts.resamples || 4000, seed = opts.seed || 20261222;
    const keys = sortedKeys(clusters);
    const rng = new global.MT19937(seed);
    const n = keys.length, vals = [];
    for (let b = 0; b < boot; b++) {
      const pick = new Array(n);
      for (let i = 0; i < n; i++) pick[i] = clusters[keys[rng.randrange(n)]];
      const v = stat(pick);
      if (v !== null && v !== undefined && v === v) vals.push(v);
    }
    vals.sort((a, b) => a - b);
    if (!vals.length) return { ci95: [null, null], replicates: 0 };
    return {
      ci95: [vals[Math.floor(0.025 * vals.length)],
             vals[Math.floor(0.975 * vals.length)]],
      replicates: vals.length
    };
  }

  function ratio(num, den) {
    return function (cs) {
      let a = 0, b = 0;
      for (const c of cs) { a += c[num]; b += c[den]; }
      return b ? a / b : null;
    };
  }

  function pooled(clusters, num, den) {
    let a = 0, b = 0;
    for (const k in clusters) { a += clusters[k][num]; b += clusters[k][den]; }
    return { numerator: a, denominator: b, value: b ? a / b : null };
  }

  /* --- verifier endpoint: detection, false alarm, J, balanced accuracy --- */
  function verifier(clusters, opts) {
    const det = pooled(clusters, "E0_detected", "E0_n");
    const fa = pooled(clusters, "E1_false_alarm", "E1_n");
    const dCI = bootstrap(clusters, ratio("E0_detected", "E0_n"), opts);
    const fCI = bootstrap(clusters, ratio("E1_false_alarm", "E1_n"), opts);
    // J and BA are recomputed INSIDE each replicate: differencing two
    // separately drawn intervals would give the wrong interval.
    const keys = sortedKeys(clusters);
    const boot = (opts && opts.resamples) || 4000;
    const rng = new global.MT19937((opts && opts.seed) || 20261222);
    const n = keys.length, js = [], bas = [];
    for (let b = 0; b < boot; b++) {
      let d0 = 0, dn = 0, f0 = 0, fn = 0;
      for (let i = 0; i < n; i++) {
        const c = clusters[keys[rng.randrange(n)]];
        d0 += c.E0_detected; dn += c.E0_n; f0 += c.E1_false_alarm; fn += c.E1_n;
      }
      const d = dn ? d0 / dn : null, f = fn ? f0 / fn : null;
      if (d !== null && f !== null) { js.push(d - f); bas.push((d + (1 - f)) / 2); }
    }
    js.sort((a, b) => a - b); bas.sort((a, b) => a - b);
    const q = arr => arr.length
      ? [arr[Math.floor(0.025 * arr.length)], arr[Math.floor(0.975 * arr.length)]]
      : [null, null];
    return {
      detection_E0: { value: det.value, ci95: dCI.ci95,
                      numerator: det.numerator, denominator: det.denominator },
      false_alarm_E1: { value: fa.value, ci95: fCI.ci95,
                        numerator: fa.numerator, denominator: fa.denominator },
      youden_j: { value: det.value - fa.value, ci95: q(js) },
      balanced_accuracy: { value: (det.value + (1 - fa.value)) / 2, ci95: q(bas) },
      n_clusters: keys.length
    };
  }

  /* --- judge identification rate under a chosen abstention policy --- */
  const POLICIES = {
    exclude: { num: c => c.n_identified, den: c => c.n_decided,
               label: "Exclude abstentions",
               note: "Denominator is decided units only. Judges with different "
                   + "abstention rates are then compared on different denominators." },
    count_as_false: { num: c => c.n_identified, den: c => c.n_rows,
                      label: "Count abstentions as misses",
                      note: "Common denominator. An abstention is scored as a failure "
                          + "to identify." },
    count_as_true: { num: c => c.n_identified + c.n_abstained, den: c => c.n_rows,
                     label: "Count abstentions as hits",
                     note: "Common denominator, maximally generous to abstainers. "
                         + "Reported to bound the sensitivity, not as a preferred rule." }
  };

  function judge(clusters, policy, opts) {
    const P = POLICIES[policy] || POLICIES.exclude;
    let a = 0, b = 0;
    for (const k in clusters) { a += P.num(clusters[k]); b += P.den(clusters[k]); }
    const stat = cs => {
      let x = 0, y = 0;
      for (const c of cs) { x += P.num(c); y += P.den(c); }
      return y ? x / y : null;
    };
    const ci = bootstrap(clusters, stat, opts);
    return { value: b ? a / b : null, ci95: ci.ci95, numerator: a, denominator: b,
             policy: policy, policy_label: P.label, policy_note: P.note,
             n_clusters: Object.keys(clusters).length };
  }

  /* --- paired contrast between two models, ONE draw of clusters per replicate */
  function pairedContrast(clA, clB, statFn, opts) {
    opts = opts || {};
    const boot = opts.resamples || 4000, seed = opts.seed || 20261222;
    const keys = Array.from(new Set(Object.keys(clA).concat(Object.keys(clB)))).sort();
    const pointA = statFn(keys.map(k => clA[k]).filter(Boolean));
    const pointB = statFn(keys.map(k => clB[k]).filter(Boolean));
    const rng = new global.MT19937(seed), n = keys.length, diffs = [];
    for (let b = 0; b < boot; b++) {
      const pick = new Array(n);
      for (let i = 0; i < n; i++) pick[i] = keys[rng.randrange(n)];
      const va = statFn(pick.map(k => clA[k]).filter(Boolean));
      const vb = statFn(pick.map(k => clB[k]).filter(Boolean));
      if (va !== null && vb !== null) diffs.push(va - vb);
    }
    diffs.sort((a, b) => a - b);
    const lo = diffs.length ? diffs[Math.floor(0.025 * diffs.length)] : null;
    const hi = diffs.length ? diffs[Math.floor(0.975 * diffs.length)] : null;
    return { diff: pointA - pointB, ci95: [lo, hi], n_clusters: n,
             separated: lo !== null && hi !== null && (lo > 0 || hi < 0) };
  }

  /* --- calibration accuracy over the KEYED classes only --- */
  function calibration(byClass, keyedClasses) {
    let dec = 0, cor = 0;
    const per = {};
    for (const k in byClass) {
      const v = byClass[k];
      const keyed = keyedClasses.indexOf(k) >= 0;
      per[k] = { keyed: keyed, n_requested: v.n_requested, n_valid: v.n_valid,
                 n_abstained: v.n_abstained, n_decided: v.n_decided,
                 n_keyed_decided: v.n_keyed_decided, n_correct: v.n_correct,
                 accuracy: keyed && v.n_keyed_decided ? v.n_correct / v.n_keyed_decided : null };
      if (keyed) { dec += v.n_keyed_decided; cor += v.n_correct; }
    }
    return { per_class: per, n_decided: dec, n_correct: cor,
             accuracy: dec ? cor / dec : null };
  }

  /* Agreement check: |recomputed - published| against a tolerance. */
  function agrees(got, want, tol) {
    if (got === null || want === null || got === undefined || want === undefined)
      return got === want;
    return Math.abs(got - want) <= (tol === undefined ? 1e-12 : tol);
  }

  global.VTBVerify = { bootstrap, verifier, judge, pairedContrast, calibration,
                       pooled, ratio, agrees, POLICIES };
})(typeof window !== "undefined" ? window : globalThis);
