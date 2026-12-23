/* Additional playground sections: methodology, the reasoning experiment,
   robustness, and the in-browser verification lab.

   These use the SAME helpers, tooltip, table and CSV code as vtb.js
   (window.VTB.ui). Nothing here fetches anything: the data is already loaded
   by vtb.js and no request of any kind leaves this page. */
(function () {
  "use strict";
  const SEC = {};
  window.VTBSections = SEC;

  const U = () => window.VTB.ui;
  const D = () => window.VTB.DATA;

  function provBadge(level) {
    const txt = {
      L1_public: "Level 1 · recomputable here",
      L1_displayed: "Level 1 · displayed as built",
      L2_local_gpu: "Level 2 · needs local GPUs",
      L3_frontier_api: "Level 3 · needs your own API account",
      L4_restricted: "Restricted records required"
    }[level] || level;
    const cls = { L1_public: "good", L1_displayed: "info", L2_local_gpu: "warn",
                  L3_frontier_api: "warn", L4_restricted: "bad" }[level] || "info";
    return U().h("span", { class: "prov " + cls, text: txt });
  }

  /* ============================================================ methodology */
  SEC.methods = function (root) {
    const { h, table, callout, downloadBtn } = U();
    const b = D().benchmark, F = D().formulas, R = D().reproducibility;
    root.appendChild(h("h1", { text: "Experimental methodology" }));
    root.appendChild(h("p", { class: "lede", text:
      "What was measured, over what denominator, under which definition. Every " +
      "number elsewhere on this site resolves to an entry in the table below." }));

    const GH = "https://github.com/mkboch/VerifierTrustBench/blob/main/docs/science/";
    root.appendChild(h("h2", { text: "Full documentation" }));
    root.appendChild(h("p", { text:
      "This section is a summary. The complete methodology, benchmark scope, "
      + "experiment inventory, data dictionary and limitations are documented "
      + "in full:" }));
    root.appendChild(h("ul", null, [
      ["METHODOLOGY.md", "the question, units, evidence states, endpoints, statistics"],
      ["BENCHMARK.md", "how the benchmark was constructed and what it covers"],
      ["EXPERIMENT_INVENTORY.md", "every experiment run, in order, including the "
        + "superseded ones"],
      ["MODEL_REGISTRY.md", "exact checkpoints, revisions and serving configuration"],
      ["JUDGE_METHODOLOGY.md", "the AI-evaluation instrument and its amendments"],
      ["DATA_DICTIONARY.md", "every field in every published file"],
      ["REPRODUCTION_LEVELS.md", "what each level of reproduction needs"],
      ["REPRODUCIBILITY.md", "the statistical reproduction route"],
      ["SCIENTIFIC_LIMITATIONS.md", "what this study does not establish"],
      ["DATA_AVAILABILITY.md", "what is published, what is restricted, and why"]
    ].map(([f, d]) => h("li", null, [
      h("a", { href: GH + f, rel: "noopener" }, [h("code", { text: f })]),
      " — " + d]))));

    root.appendChild(h("h2", { text: "Design" }));
    root.appendChild(h("div", { class: "cards" }, [
      ["Unit of analysis", "A relation × evidence state × response arm cell. " +
        "One verifier response per cell."],
      ["Unit of resampling", "The manuscript. Relations drawn from the same " +
        "manuscript are not independent, so every interval here resamples the " +
        b.n_manuscripts + " manuscript clusters, never the individual relations."],
      ["Evidence states", "E0 is a defect this study injected into a sound " +
        "published relation. E1 is the relation exactly as published. E2 is a " +
        "second, alternate perturbation."],
      ["Response arms", "L asks for evidence lines and a structured list. " +
        "V asks for an explicit verdict. The arms differ in response format, " +
        "and in Experiment A they differed in other ways too."],
      ["Primary instrument", "CORR-v1.0 with Amendment 1: a bounded schema with " +
        "no free arrays. Abstention is support == UNCERTAIN and nothing else; " +
        "the uncertainty field annotates confidence and does not abstain."],
      ["Statistics", R.statistics.interval + ", " + R.statistics.bootstrap_resamples +
        " resamples, seed " + R.statistics.seed + ", resampling unit: " +
        R.statistics.resampling_unit + "."]
    ].map(([t, d]) => h("div", { class: "card" }, [
      h("h3", { text: t }), h("p", { text: d })]))));

    root.appendChild(callout("warn", "Criteria were frozen before data existed.",
      "The calibration criteria and the primary localization definition were " +
      "fixed before any model was called and were never retuned on the results. " +
      "Definitions introduced afterwards are labelled post hoc wherever they appear."));

    root.appendChild(h("h2", { text: "Endpoint definitions" }));
    const ep = b.scoring_endpoints;
    root.appendChild(table(["Endpoint", "Definition"],
      Object.keys(ep).sort().map(k => [k, ep[k]])));

    root.appendChild(h("h2", { text: "Every reported statistic" }));
    root.appendChild(h("p", { text:
      "Formula, numerator, denominator, endpoint, and what access reproducing it " +
      "actually needs. " + F.n_level1_public + " of " + F.n_statistics +
      " are recomputable from the public data alone." }));

    const ids = Object.keys(F.statistics).sort();
    const list = h("div", { class: "formulas" });
    ids.forEach(id => {
      const s = F.statistics[id];
      const d = h("details", { class: "formula" });
      const sum = h("summary");
      sum.appendChild(h("span", { class: "fname", text: s.name }));
      sum.appendChild(provBadge(s.reproducibility_level));
      d.appendChild(sum);
      d.appendChild(h("pre", { class: "formula-code", text: s.formula }));
      const dl = h("dl");
      [["Numerator", s.numerator], ["Denominator", s.denominator],
       ["Endpoint", s.endpoint], ["Built from", s.source_file]].forEach(([k, v]) => {
        dl.appendChild(h("dt", { text: k }));
        dl.appendChild(h("dd", { text: v }));
      });
      d.appendChild(dl);
      if (s.note) d.appendChild(callout("warn", "Note", s.note));
      list.appendChild(d);
    });
    root.appendChild(list);

    const hdr = ["id", "name", "formula", "numerator", "denominator", "endpoint",
                 "reproducibility level", "source", "note"];
    const rows = ids.map(id => { const s = F.statistics[id];
      return [s.id, s.name, s.formula, s.numerator, s.denominator, s.endpoint,
              s.reproducibility_level, s.source_file, s.note || ""]; });
    root.appendChild(downloadBtn("vtb_formula_registry.csv", hdr, rows));

    root.appendChild(h("h2", { text: "Models, checkpoints and serving configuration" }));
    const MD = D().models;
    root.appendChild(h("p", { text: MD.what_this_is }));
    const mhdr = ["Model", "Developer", "Checkpoint", "Revision", "Quantisation",
                  "Tensor parallel", "Context", "Output budget (Exp F)"];
    const mrows = Object.keys(MD.verifiers).sort().map(k => {
      const m = MD.verifiers[k];
      const q = m.quantization || {};
      const ob = m.max_output_tokens_by_arm || {};
      return [m.label, m.developer, { html: "<code>" + m.checkpoint + "</code>" },
        { html: "<code class='small'>" + String(m.revision || "n/a").slice(0, 12) + "…</code>" },
        q.detail || q.method || "n/a",
        { v: m.tensor_parallel_size, num: 1 },
        { v: m.max_model_len, num: 1 },
        Object.keys(ob).map(a => a + ":" + ob[a].join("/")).join("  ")];
    });
    root.appendChild(table(mhdr, mrows,
      "Every field is load-bearing. " + MD.config_sensitivity));
    root.appendChild(downloadBtn("vtb_model_registry.csv", mhdr, mrows));
    const g = MD.generation;
    root.appendChild(h("p", { class: "small muted", text:
      `Local generation: temperature ${g.temperature}, top_p ${g.top_p}, ` +
      `seed ${g.seed}. ${g.note}` }));
    root.appendChild(h("h3", { text: "Frontier judge configuration" }));
    const fc = MD.frontier_judge_configuration;
    root.appendChild(table(["Judge", "Configuration", "Note"],
      Object.keys(fc).filter(k => typeof fc[k] === "object" && fc[k])
        .map(k => [k, JSON.stringify(
          Object.fromEntries(Object.entries(fc[k]).filter(([a]) => a !== "note"))),
          fc[k].note || ""])));
    root.appendChild(callout("warn", "The frontier runs are not bit-reproducible.",
      fc.determinism + " Max output tokens: " + fc.max_output_tokens + "."));

    root.appendChild(h("h2", { text: "What the levels mean" }));
    root.appendChild(table(["Level", "What it requires"],
      Object.keys(F.levels).map(k => [k, F.levels[k]])));
  };

  /* ====================================================== reasoning (Exp C) */
  SEC.reasoning = function (root) {
    const { h, table, callout, figure, downloadBtn, C, fmt } = U();
    const R = D().reasoning;
    root.appendChild(h("h1", { text: "Reasoning-enabled experiment" }));
    root.appendChild(h("p", { class: "lede", text: R.what_this_measures }));

    root.appendChild(callout("bad", "Headline: inconclusive, and reported as such.",
      R.difference_in_differences.verdict));
    root.appendChild(callout("warn", "One model only.", R.single_model_caveat));

    root.appendChild(h("h2", { text: "Difference-in-differences" }));
    root.appendChild(h("p", { text:
      "The interface effect is \u0394J = (verdict arm's Youden's J) \u2212 " +
      "(list arm's), in percentage points. The difference-in-differences is " +
      "(\u0394J with reasoning on) \u2212 (\u0394J with reasoning off), and " +
      "asks whether enabling reasoning changed that effect. Both frames and " +
      "both endpoints are shown; none is selected after the fact." }));

    const frames = [["original_frame", "Original frame"],
                    ["amended_frame", "Amended frame"]];
    const rows = [];
    frames.forEach(([fk, fl]) => {
      const blk = R.difference_in_differences[fk];
      Object.keys(blk).sort().forEach(ep => {
        const v = blk[ep];
        rows.push({ label: `${fl} · ${ep}`, diff: v.did, ci: v.ci95,
                    separated: v.separated_at_95 });
      });
    });
    root.appendChild(figure(C.contrasts({ rows,
      ariaLabel: "Reasoning difference-in-differences with 95% intervals" }),
      "Difference-in-differences on \u0394J, where \u0394J is (verdict \u2212 " +
      "list) and the DiD is (reasoning on \u2212 reasoning off). A POSITIVE " +
      "value means enabling reasoning widened the VERDICT arm's advantage. " +
      "Every interval crosses zero: enabling reasoning did not establish a " +
      "change in the interface effect.",
      table(["Frame \u00b7 endpoint", "\u0394J (verdict \u2212 list), reasoning off",
             "\u0394J (verdict \u2212 list), reasoning on",
             "DiD (on \u2212 off)",
             "95% CI low", "95% CI high", "n common", "Separated"],
        frames.flatMap(([fk, fl]) => {
          const blk = R.difference_in_differences[fk];
          return Object.keys(blk).sort().map(ep => { const v = blk[ep];
            return [`${fl} · ${ep}`, { v: fmt(v.dJ_reasoning_off, 2), num: 1 },
              { v: fmt(v.dJ_reasoning_on, 2), num: 1 }, { v: fmt(v.did, 2), num: 1 },
              { v: fmt(v.ci95[0], 2), num: 1 }, { v: fmt(v.ci95[1], 2), num: 1 },
              { v: v.n_common, num: 1 }, v.separated_at_95 ? "yes" : "no"]; });
        }))));

    root.appendChild(h("h2", { text: "Configuration sensitivity" }));
    const cs = R.configuration_sensitivity;
    root.appendChild(h("div", { class: "tiles" }, [
      [cs.decision_flips + " / " + cs.decision_total, "decisions that changed"],
      [(100 * cs.flip_rate).toFixed(1) + "%", "flip rate"],
      [cs.exact_text_identical + "", "responses identical byte for byte"]
    ].map(([n, l]) => h("div", { class: "tile" }, [
      h("div", { class: "n", text: n }), h("div", { class: "l", text: l })]))));
    root.appendChild(callout("warn", "This is not a re-run figure.", cs.scope));

    root.appendChild(h("h2", { text: "Missingness" }));
    const ms = R.missingness;
    root.appendChild(h("p", { text:
      `${ms.n_complete} of ${ms.n_relations} relations are complete; ` +
      `${ms.n_missing_cells} cells are missing. ${ms.note}` }));
    const mhdr = ["Endpoint", "Complete-case \u0394J (verdict \u2212 list)",
                  "Worst-case bound",
                  "Best-case bound", "Sign robust"];
    const mrows = Object.keys(ms.bounds).sort().map(ep => { const v = ms.bounds[ep];
      return [ep, { v: fmt(v.complete_case_dJ, 2), num: 1 },
        { v: fmt(v.worst_case_bound, 2), num: 1 },
        { v: fmt(v.best_case_bound, 2), num: 1 }, v.sign_robust ? "yes" : "no"]; });
    root.appendChild(table(mhdr, mrows,
      "Bounds assume every missing cell takes the least and then the most " +
      "favourable value."));
    root.appendChild(downloadBtn("vtb_reasoning_missingness.csv", mhdr, mrows));
  };

  /* =========================================================== robustness */
  SEC.robustness = function (root) {
    const { h, table, callout, downloadBtn, badge } = U();
    const J = D().judges;
    root.appendChild(h("h1", { text: "Robustness and sensitivity" }));
    root.appendChild(h("p", { class: "lede", text:
      "A ranking that only holds under one definition is not a result. Every " +
      "localization definition and every abstention policy that was computed is " +
      "shown here, including the ones that disagree." }));

    const nameOf = k => (D().verifiers.per_model[k] || {}).label || k;
    const SETS = [["rankings_all_valid", "All valid units",
                   "Each judge scores every unit it found valid. Denominators differ " +
                   "between judges."],
                  ["rankings_common_valid_only", "Common valid units only",
                   "Restricted to units every judge found valid, so all judges share " +
                   "one denominator."]];
    const ctrl = h("div", { class: "controls" });
    const sel = h("select", { id: "rset", "aria-label": "Unit set" },
      SETS.map(([k, l]) => h("option", { value: k, text: l })));
    ctrl.appendChild(h("div", { class: "ctrl" },
      [h("label", { for: "rset", text: "Unit set" }), sel]));
    root.appendChild(ctrl);
    const host = h("div");
    root.appendChild(host);

    function draw() {
      host.textContent = "";
      const key = sel.value;
      const blk = J[key];
      host.appendChild(h("p", { class: "small",
        text: SETS.find(s => s[0] === key)[2] }));
      const cells = Object.keys(blk).sort();
      const defs = Array.from(new Set(cells.map(c => c.split("|")[0]))).sort();
      const pols = Array.from(new Set(cells.map(c => c.split("|")[1]))).sort();
      // nameOf is defined at section scope below; kept here only as a local
      // alias was previously. Use the section-scoped one.
      const hdr = ["Localization definition", ...pols];
      const rows = defs.map(d => [d, ...pols.map(p => {
        const c = blk[d + "|" + p];
        if (!c) return "n/a";
        return c.identical_across_judges
          ? "identical: " + c.orderings[0].map(nameOf).join(" > ")
          : c.n_distinct_orderings + " distinct orderings";
      })]);
      const t = table(hdr, rows,
        "Model ordering in each cell of the sensitivity grid. " +
        "Five localization definitions × three abstention policies.");
      host.appendChild(t);
      host.appendChild(downloadBtn("vtb_ranking_grid_" + key + ".csv", hdr, rows));

      const agree = cells.filter(c => blk[c].identical_across_judges).length;
      host.appendChild(h("p", { html:
        `<strong>${agree} of ${cells.length}</strong> cells produce one ordering ` +
        `that every judge agrees on. Point-estimate ordering agreement is not the ` +
        `same thing as a statistically established difference between models — ` +
        `see the adjacent contrasts below.` }));
      host.appendChild(callout("warn", "D4 is exploratory.",
        "The judge-localization definition D4 was introduced after the outcomes " +
        "were known. Where it disagrees with the frozen primary definition D1, " +
        "D1 is the result and D4 is a sensitivity check."));
    }
    sel.addEventListener("change", draw);
    draw();

    root.appendChild(h("h2", { text: "Adjacent contrasts, judge by judge" }));
    root.appendChild(h("p", { text:
      "Whether two adjacently ranked models are actually separated depends on " +
      "which judge is scoring. This is the check behind the warning not to claim " +
      "that every adjacent pair is separated." }));
    const jk = Object.keys(J.adjacent_contrasts).sort();
    const pairs = J.adjacent_contrasts[jk[0]].adjacent_pairs.map(
      p => p.higher + " − " + p.lower);
    const chdr = ["Judge", ...pairs];
    const crows = jk.map(j => [J.per_judge[j].label, ...J.adjacent_contrasts[j]
      .adjacent_pairs.map(p => (p.separated_at_95 ? "separated" : "overlaps zero") +
        ` (${p.diff >= 0 ? "+" : ""}${p.diff.toFixed(3)})`)]);
    root.appendChild(table(chdr, crows,
      "Each cell: does the paired 95% interval exclude zero, and the point difference."));
    root.appendChild(downloadBtn("vtb_adjacent_by_judge.csv", chdr, crows));

    // Summarised over the WHOLE grid. Quoting the top pair alone hid that a
    // second pair also fails, under a different judge.
    const sm = J.adjacent_contrast_summary;
    const weak = sm.by_pair.filter(p => !p.separates_under_every_judge);
    root.appendChild(h("h3", { text: "Separation across the whole grid" }));
    const shdr = ["Adjacent pair", "Judges separating", "Judges NOT separating"];
    const srows = sm.by_pair.map(p => [
      `${nameOf(p.higher)} \u2212 ${nameOf(p.lower)}`,
      { v: `${p.n_judges_separating} of ${p.n_judges}`, num: 1 },
      p.judges_not_separating
        .map(j => (J.per_judge[j] || {}).label || j).join(", ") || "none"]);
    root.appendChild(table(shdr, srows,
      `${sm.n_separated_over_all_judge_pair_contrasts} of ` +
      `${sm.n_judge_pair_contrasts} judge \u00d7 pair contrasts separate at 95%.`));
    root.appendChild(downloadBtn("vtb_contrast_grid_summary.csv", shdr, srows));
    root.appendChild(callout("bad", "The ordering is not statistically established throughout.",
      `Only <strong>${sm.n_pairs_separating_under_every_judge} of ` +
      `${sm.n_adjacent_pairs}</strong> adjacent pairs separate under every ` +
      `judge. These do not: ` +
      weak.map(p => `${nameOf(p.higher)} \u2212 ${nameOf(p.lower)} ` +
                    `(${p.n_judges_separating}/${p.n_judges})`).join("; ") +
      `. On the deterministic endpoint all four pairs separate. Both are true; ` +
      `neither licenses the claim that every adjacent model pair is ` +
      `statistically separated.`));

    root.appendChild(h("h2", { text: "Does the judge matter more than the model?" }));
    const sp = J.spread_comparison;
    const { fmt: FM } = U();
    const nm = k => (D().verifiers.per_model[k] || {}).label
      || (J.per_judge[k] || {}).label || k;

    // The full judge x verifier grid, with each margin's spread. Dumping the
    // nested objects as key/value pairs rendered them as "[object Object]";
    // the grid is what the numbers actually are.
    const jrows = Object.keys(sp.between_system_spread_within_judge).sort();
    const mcols = Object.keys(sp.between_judge_spread_within_system).sort();
    const ghdr = ["Judge", ...mcols.map(nm), "Spread across models"];
    const grows = jrows.map(j => [
      nm(j),
      ...mcols.map(m => {
        const v = sp.cell_rates[j + "|" + m];
        return { v: v === undefined ? "n/a" : FM(v, 3), num: 1 };
      }),
      { v: FM(sp.between_system_spread_within_judge[j], 3), num: 1 }]);
    grows.push(["Spread across judges",
      ...mcols.map(m => ({ v: FM(sp.between_judge_spread_within_system[m], 3),
                           num: 1 })),
      { v: "", num: 1 }]);
    root.appendChild(table(ghdr, grows,
      "E0 identification rate for every judge x verifier cell, with the spread "
      + "across each margin. The bottom row is how much the judge moves the "
      + "number; the last column is how much the verifier does."));
    root.appendChild(downloadBtn("vtb_judge_by_verifier_grid.csv", ghdr, grows));
    root.appendChild(table(["Summary", "Value"], [
      ["Mean spread across verifiers, within a judge",
       { v: FM(sp.mean_between_system_spread, 3), num: 1 }],
      ["Mean spread across judges, within a verifier",
       { v: FM(sp.mean_between_judge_spread, 3), num: 1 }],
      ["Between-judge spread exceeds between-system spread",
       sp.between_judge_exceeds_between_system ? "yes" : "no"]]));
    if (sp.NOTE) root.appendChild(callout("warn", "Measured verdict", sp.NOTE));
  };

  /* ================================================= verify it yourself lab */
  SEC.verify = function (root) {
    const { h, table, callout, figure, downloadBtn, C, fmt, ciTxt } = U();
    const S = D().sufficient, V = D().verifiers, J = D().judges, CAL = D().calibration;
    const VV = window.VTBVerify;
    root.appendChild(h("h1", { text: "Verify it yourself" }));
    root.appendChild(h("p", { class: "lede", text:
      "This page can either assert its numbers or let you check them. Below, " +
      "your browser recomputes the statistics that the released counts support " +
      "- point estimates and both bootstrap interval endpoints - and reports " +
      "whether it lands on the same values. Not every published statistic is " +
      "recomputable here; the coverage is stated exactly below. Nothing is " +
      "fetched from anywhere and no model runs." }));

    root.appendChild(h("div", { class: "cards" }, [
      ["1 · Displayed precomputed", "A number the build computed and this page " +
        "shows. Everything on the site starts here."],
      ["2 · Recomputed in your browser", "The same number, derived again from " +
        "public counts by code running on your machine, and compared."],
      ["3 · Needs restricted records", "Per-response facts the public aggregates " +
        "do not contain. Not reproducible from any public release."],
      ["4 · Needs new model inference", "Requires rerunning models — your own GPUs " +
        "(level 2) or your own API account (level 3). Never run from this page."]
    ].map(([t, d]) => h("div", { class: "card" }, [
      h("h3", { text: t }), h("p", { text: d })]))));

    root.appendChild(callout("warn", "Aggregates are not raw records.",
      S.what_this_is_not));
    const COV = D().reproducibility.public_vs_restricted.COVERAGE;
    root.appendChild(callout("warn", "How much of this is recomputable here.",
      COV.STATEMENT));
    const covRows = []
      .concat(COV.recomputable.map(n => [n, "Recomputable from public data here"]))
      .concat(COV.displayed_as_built.map(n => [n, "Displayed as the build computed it"]))
      .concat(COV.requires_restricted_records.map(n => [n, "Needs restricted records"]));
    root.appendChild(table(["Statistic", "Coverage"], covRows,
      "Every reported statistic, and whether this page can rederive it."));
    root.appendChild(downloadBtn("vtb_recomputation_coverage.csv",
      ["Statistic", "Coverage"], covRows));
    root.appendChild(callout("warn", "Cluster labels are pseudonymous, not anonymous.",
      S.cluster_labels_are_NOT_guaranteed_unlinkable));

    root.appendChild(h("h2", { text: "The released sufficient statistics" }));
    root.appendChild(h("p", { text: S.cluster_labels }));
    const rp = S.recompute;
    root.appendChild(table(["Setting", "Value"], [
      ["Estimator", rp.estimator], ["Resamples", String(rp.resamples)],
      ["Seed", String(rp.seed)], ["Generator", rp.generator],
      ["Procedure", rp.procedure]]));

    /* ---- verifier recomputation ---- */
    root.appendChild(h("h2", { text: "Recompute the verifier results" }));
    const ctrl = h("div", { class: "controls" });
    const models = Object.keys(S.verifier_deterministic.per_model);
    const msel = h("select", { id: "vmodel", "aria-label": "Verifier model" },
      models.map(m => h("option", { value: m,
        text: S.verifier_deterministic.per_model[m].label })));
    ctrl.appendChild(h("div", { class: "ctrl" },
      [h("label", { for: "vmodel", text: "Model" }), msel]));
    const btn = h("button", { class: "btn primary", type: "button",
      text: "Recompute in my browser" });
    ctrl.appendChild(btn);
    root.appendChild(ctrl);
    const out = h("div", { id: "verify-out" });
    out.appendChild(h("p", { class: "small muted", text:
      "Not run yet. Pressing the button runs " + rp.resamples + " cluster "
      + "resamples locally; it takes a moment and sends nothing anywhere." }));
    root.appendChild(out);

    function recomputeVerifier() {
      const m = msel.value;
      out.textContent = "";
      out.appendChild(h("p", { class: "small", text:
        "Running " + rp.resamples + " cluster resamples…" }));
      // Yield once so the status line actually paints before the loop blocks.
      setTimeout(() => {
        const t0 = (performance && performance.now) ? performance.now() : Date.now();
        const got = VV.verifier(S.verifier_deterministic.per_model[m].clusters,
                                { resamples: rp.resamples, seed: rp.seed });
        const t1 = (performance && performance.now) ? performance.now() : Date.now();
        const want = V.per_model[m];
        const keys = ["detection_E0", "false_alarm_E1", "youden_j", "balanced_accuracy"];
        let allOk = true;
        const hdr = ["Statistic", "Published", "Recomputed here",
                     "Published 95% CI", "Recomputed 95% CI", "Agreement"];
        const rows = keys.map(k => {
          const ok = VV.agrees(got[k].value, want[k].value) &&
                     VV.agrees(got[k].ci95[0], want[k].ci95[0]) &&
                     VV.agrees(got[k].ci95[1], want[k].ci95[1]);
          if (!ok) allOk = false;
          return [k, { v: fmt(want[k].value, 6), num: 1 },
                  { v: fmt(got[k].value, 6), num: 1 },
                  ciTxt(want[k].ci95), ciTxt(got[k].ci95),
                  ok ? "exact match" : "DIFFERS"];
        });
        out.textContent = "";
        out.appendChild(callout(allOk ? "good" : "bad",
          allOk ? "Every value matches exactly." : "A value does not match.",
          allOk
            ? `Your browser reproduced all four point estimates and both interval ` +
              `endpoints for ${want.label} to the last digit, in ` +
              `${(t1 - t0).toFixed(0)} ms, from ${got.n_clusters} cluster counts. ` +
              `The intervals are reproduced, not approximated: the page uses the ` +
              `same generator and the same cluster order as the build.`
            : "This is a real disagreement between the published layer and a " +
              "recomputation from the released counts. Please report it."));
        out.appendChild(table(hdr, rows));
        out.appendChild(h("p", { class: "small", html:
          `Counts used: detection ${got.detection_E0.numerator} / ` +
          `${got.detection_E0.denominator} E0 responses; false alarm ` +
          `${got.false_alarm_E1.numerator} / ${got.false_alarm_E1.denominator} ` +
          `E1 responses; ${got.n_clusters} manuscript clusters.` }));
        const chdr = ["cluster", "E0 n", "E0 detected", "E1 n", "E1 false alarm"];
        const cl = S.verifier_deterministic.per_model[m].clusters;
        const crows = Object.keys(cl).sort().map(c =>
          [c, { v: cl[c].E0_n, num: 1 }, { v: cl[c].E0_detected, num: 1 },
           { v: cl[c].E1_n, num: 1 }, { v: cl[c].E1_false_alarm, num: 1 }]);
        const det = h("details");
        det.appendChild(h("summary", { class: "small",
          text: "The exact counts this used" }));
        det.appendChild(table(chdr, crows));
        det.appendChild(downloadBtn("vtb_sufficient_" + m + ".csv", chdr, crows));
        out.appendChild(det);
      }, 16);
    }
    btn.addEventListener("click", recomputeVerifier);
    msel.addEventListener("change", () => { out.textContent = ""; });

    /* ---- abstention policy explorer ---- */
    root.appendChild(h("h2", { text: "Change the abstention specification" }));
    root.appendChild(h("p", { text:
      "The identification rate's denominator changes with how abstentions are " +
      "handled. Pick a policy and the rates and intervals below are recomputed " +
      "here, not looked up." }));
    const ctrl2 = h("div", { class: "controls" });
    const judges = Object.keys(S.judge_identification_E0.per_judge);
    const jsel = h("select", { id: "ajudge", "aria-label": "Judge" },
      judges.map(j => h("option", { value: j,
        text: S.judge_identification_E0.per_judge[j].label })));
    ctrl2.appendChild(h("div", { class: "ctrl" },
      [h("label", { for: "ajudge", text: "Judge" }), jsel]));
    const psel = h("select", { id: "apol", "aria-label": "Abstention policy" },
      Object.keys(VV.POLICIES).map(p => h("option", { value: p,
        text: VV.POLICIES[p].label })));
    ctrl2.appendChild(h("div", { class: "ctrl" },
      [h("label", { for: "apol", text: "Abstentions" }), psel]));
    root.appendChild(ctrl2);
    const aout = h("div");
    root.appendChild(aout);

    function drawAbstain() {
      const j = jsel.value, p = psel.value;
      const blk = S.judge_identification_E0.per_judge[j].clusters_by_model;
      aout.textContent = "";
      const res = {};
      Object.keys(blk).forEach(m => {
        res[m] = VV.judge(blk[m], p, { resamples: rp.resamples, seed: rp.seed });
      });
      const order = Object.keys(res).sort((a, b) => res[b].value - res[a].value);
      const rows = order.map(m => ({
        label: (V.per_model[m] || {}).label || m,
        value: res[m].value, ci: res[m].ci95 }));
      aout.appendChild(h("p", { class: "small", text: VV.POLICIES[p].note }));
      const hdr = ["Model", "Rate", "95% CI low", "95% CI high",
                   "Numerator", "Denominator"];
      const trows = order.map(m => [(V.per_model[m] || {}).label || m,
        { v: fmt(res[m].value, 4), num: 1 }, { v: fmt(res[m].ci95[0], 4), num: 1 },
        { v: fmt(res[m].ci95[1], 4), num: 1 }, { v: res[m].numerator, num: 1 },
        { v: res[m].denominator, num: 1 }]);
      aout.appendChild(figure(C.barsCI({ rows, max: 1,
        hover: r => `${r.label}\n${fmt(r.value, 3)}\n95% CI ${ciTxt(r.ci)}`,
        ariaLabel: "Identification rate by verifier under the chosen abstention policy" }),
        "E0 identification rate under " + S.judge_identification_E0.per_judge[j].label +
        ", abstention policy: " + VV.POLICIES[p].label +
        ". Recomputed in your browser from the released counts.",
        table(hdr, trows)));
      aout.appendChild(downloadBtn(`vtb_identification_${j}_${p}.csv`, hdr, trows));
      // honesty check against the published layer where the policy matches
      if (p === "exclude") {
        const bad = order.filter(m => !VV.agrees(res[m].value,
          J.per_judge[j].per_verifier_identification_E0[m].value));
        aout.appendChild(callout(bad.length ? "bad" : "good",
          bad.length ? "Mismatch against the published layer."
                     : "Matches the published layer exactly.",
          bad.length ? "Models differing: " + bad.join(", ")
                     : "This policy is the one the published figures use, and the " +
                       "browser's recomputation reproduces them to the last digit."));
      }
    }
    jsel.addEventListener("change", drawAbstain);
    psel.addEventListener("change", drawAbstain);
    drawAbstain();

    /* ---- the earlier in-browser tool, preserved and linked ---- */
    root.appendChild(h("h2", { text: "The earlier recomputation tool" }));
    root.appendChild(h("p", null, [
      "An earlier in-browser tool covering the fair-scoring ladder and the " +
      "per-cell analysis is preserved at ",
      h("a", { href: "recompute.html" }, [h("code", { text: "recompute.html" })]),
      ". It is kept rather than deleted because it was published; this page is " +
      "the authoritative presentation of the current results."]));

    /* ---- calibration recomputation ---- */
    root.appendChild(h("h2", { text: "Recompute the control calibration" }));
    root.appendChild(h("p", { html:
      "Accuracy on the fabricated keyed controls, with the denominator stated. " +
      "R4 and R6 carry no key and are excluded from numerator and denominator " +
      "alike — they are not counted as failures." }));
    const chdr = ["Judge", "Correct", "Keyed decided", "Accuracy",
                  "Published accuracy", "Agreement"];
    const crows = Object.keys(S.control_calibration.per_judge).sort().map(j => {
      const got = VV.calibration(S.control_calibration.per_judge[j].by_class,
                                 S.control_calibration.keyed_classes);
      const want = CAL.per_judge[j].accuracy_on_decided;
      return [S.control_calibration.per_judge[j].label,
        { v: got.n_correct, num: 1 }, { v: got.n_decided, num: 1 },
        { v: fmt(got.accuracy, 4), num: 1 }, { v: fmt(want, 4), num: 1 },
        VV.agrees(got.accuracy, want) ? "exact match" : "DIFFERS"];
    });
    root.appendChild(table(chdr, crows));
    root.appendChild(downloadBtn("vtb_calibration_recomputed.csv", chdr, crows));
    const ref = CAL.reference_strategies;
    root.appendChild(callout("warn", "There is no universal 25% chance floor.",
      `The frozen key collapses the answer space, so the best uninformative ` +
      `constant strategy ("${ref.best_constant_strategy}") scores ` +
      `<strong>${fmt(ref.best_constant_accuracy, 3)}</strong> on these ` +
      `${ref.n_keyed_controls} keyed controls. Uniform guessing over the collapsed ` +
      `2×2 space scores ${fmt(ref.uniform_over_collapsed_2x2, 3)} and over the raw ` +
      `4×2 space ${fmt(ref.uniform_over_raw_4x2, 3)}. Compare a judge to ` +
      `${fmt(ref.best_constant_accuracy, 3)}, not to 0.25.`));
  };
})();
