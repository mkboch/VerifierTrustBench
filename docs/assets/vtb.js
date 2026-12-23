/* VerifierTrustBench playground application.
   Loads only the generated aggregate layer in docs/data/v2/. No identifiers,
   no per-unit rows, no restricted content reaches the browser. */
(function () {
  "use strict";
  const C = window.VTBChart;
  const { fmt, pct } = C;
  const DATA = {};
  const FILES = ["benchmark", "verifiers", "judges", "calibration",
                 "independence", "experiments", "reproducibility", "claims",
                 "sufficient", "reasoning", "formulas", "models",
                 "MANIFEST"];

  /* ---------------- tooltip singleton ---------------- */
  const tip = (function () {
    let node = null;
    function ensure() {
      if (!node) {
        node = document.createElement("div");
        node.setAttribute("role", "status");
        node.style.cssText = "position:fixed;z-index:200;pointer-events:none;" +
          "background:var(--surface-1);border:1px solid var(--border-strong);" +
          "border-radius:6px;padding:.4rem .6rem;font-size:.8rem;max-width:280px;" +
          "box-shadow:0 4px 14px rgba(0,0,0,.18);white-space:pre-line;display:none;" +
          "color:var(--text-1)";
        document.body.appendChild(node);
      }
      return node;
    }
    return {
      show(e, text) { const n = ensure(); n.textContent = text;
        n.style.display = "block"; this.move(e); },
      move(e) { if (!node) return;
        const x = (e.clientX || 0) + 14, y = (e.clientY || 0) + 14;
        const r = node.getBoundingClientRect();
        node.style.left = Math.min(x, window.innerWidth - r.width - 8) + "px";
        node.style.top = Math.min(y, window.innerHeight - r.height - 8) + "px"; },
      hide() { if (node) node.style.display = "none"; }
    };
  })();
  window.VTB = { tip, DATA };

  /* ---------------- helpers ---------------- */
  function h(tag, attrs, kids) {
    const n = document.createElement(tag);
    if (attrs) for (const k in attrs) {
      // An undefined html/text must be IGNORED, not assigned. Assigning it
      // wiped cells that had already been given innerHTML - the published
      // checksum column rendered blank because of exactly this.
      if (k === "class") n.className = attrs[k];
      else if (k === "html") { if (attrs[k] !== undefined && attrs[k] !== null)
                                 n.innerHTML = attrs[k]; }
      else if (k === "text") { if (attrs[k] !== undefined && attrs[k] !== null)
                                 n.textContent = attrs[k]; }
      else if (k.startsWith("on")) n.addEventListener(k.slice(2), attrs[k]);
      else if (attrs[k] !== null && attrs[k] !== undefined) n.setAttribute(k, attrs[k]);
    }
    (kids || []).forEach(c => c && n.appendChild(
      typeof c === "string" ? document.createTextNode(c) : c));
    return n;
  }
  function table(headers, rows, caption) {
    const t = h("table");
    if (caption) t.appendChild(h("caption", { text: caption }));
    const thead = h("thead");
    thead.appendChild(h("tr", null, headers.map(x =>
      h("th", { scope: "col", text: typeof x === "string" ? x : x.t }))));
    t.appendChild(thead);
    const tb = h("tbody");
    rows.forEach(r => tb.appendChild(h("tr", null, r.map((c, i) =>
      h("td", { class: (typeof c === "object" && c && c.num) ? "num" : "",
        html: (c && c.html) ? c.html : undefined,
        text: (c && c.html) ? undefined
          : (typeof c === "object" && c !== null ? String(c.v) : String(c)) })))));
    t.appendChild(tb);
    return h("div", { class: "tbl-wrap" }, [t]);
  }
  function toCSV(headers, rows) {
    const esc = v => {
      const s = (v === null || v === undefined) ? "" :
        (typeof v === "object" ? (v.v !== undefined ? v.v : "") : v);
      return /[",\n]/.test(String(s)) ? '"' + String(s).replace(/"/g, '""') + '"' : String(s);
    };
    return [headers.map(x => esc(typeof x === "string" ? x : x.t)).join(","),
      ...rows.map(r => r.map(esc).join(","))].join("\n");
  }
  function downloadBtn(name, headers, rows) {
    return h("button", { class: "btn", type: "button", onclick: () => {
      const blob = new Blob([toCSV(headers, rows)], { type: "text/csv" });
      const a = h("a", { href: URL.createObjectURL(blob), download: name });
      document.body.appendChild(a); a.click(); a.remove();
    }, text: "Download CSV" });
  }
  function figure(svg, caption, tableNode) {
    const f = h("figure");
    f.appendChild(h("div", { class: "chart-wrap" }, [svg]));
    if (caption) f.appendChild(h("figcaption", { html: caption }));
    if (tableNode) {
      const d = h("details");
      d.appendChild(h("summary", { text: "Table view", class: "small" }));
      d.appendChild(tableNode);
      f.appendChild(d);
    }
    return f;
  }
  function legend(items) {
    return h("div", { class: "legend" }, items.map((it, i) =>
      h("span", { class: "it" }, [
        h("span", { class: "swatch", style: `background:${it.color || C.seriesColor(i)}` }),
        it.label])));
  }
  function badge(status) { return h("span", { class: "badge " + status, text: status }); }
  function callout(kind, title, body) {
    return h("div", { class: "callout " + (kind || "") }, [
      h("strong", { class: "t", text: title }), h("span", { html: body })]);
  }
  // Bracketed, comma-separated. An en dash between a negative lower bound and
  // a negative upper bound reads as "-11.93--0.75", which is unparseable.
  function ciTxt2(ci) {
    return (ci && ci[0] !== null && ci[0] !== undefined)
      ? `[${fmt(ci[0], 2)}, ${fmt(ci[1], 2)}]` : "n/a";
  }
  function ciTxt(ci) {
    return (ci && ci[0] !== null && ci[0] !== undefined)
      ? `${fmt(ci[0], 3)}–${fmt(ci[1], 3)}` : "n/a";
  }

  /* Shared with docs/assets/vtbmore.js, which registers the remaining
     sections. One set of helpers, one tooltip, one table and CSV
     implementation: a second copy would drift. */
  window.VTB.ui = { h, table, toCSV, downloadBtn, figure, legend, badge,
                    callout, ciTxt, C, fmt, pct };

  // ONE definition of the subtraction direction, used by every interface
  // contrast. A contrast whose direction is not stated is not interpretable.
  const ARMDIR = "(verdict \u2212 list)";

  /* ---------------- sections ---------------- */
  const S = {};

  S.overview = function (root) {
    const b = DATA.benchmark, v = DATA.verifiers, j = DATA.judges, cl = DATA.claims;
    root.appendChild(h("h1", { text: "Can a language model check a number in a paper?" }));
    root.appendChild(h("p", { class: "lede", text: b.research_question }));
    root.appendChild(callout("warn", "Status: research software and data, manuscript in preparation.",
      "The accompanying manuscript is <strong>in preparation</strong>. It has " +
      "not been submitted to any venue, and it has not been peer reviewed. " +
      "There is no publication DOI and no ethics determination is claimed. " +
      "Read everything here as a preprint-stage research artifact."));

    root.appendChild(h("h2", { text: "Why this exists" }));
    root.appendChild(h("p", { html:
      "Language models are increasingly proposed as reviewers, and those " +
      "proposals usually rest on one model scoring another. That makes two " +
      "separate questions easy to confuse: <em>can the verifier tell a sound " +
      "quantitative claim from a broken one</em>, and <em>how far can the " +
      "judge measuring it be relied on</em>. A benchmark that answers only the " +
      "first silently inherits whatever the second gets wrong." }));
    root.appendChild(h("p", { html:
      "VerifierTrustBench separates them. Every relation is certified by a " +
      "deterministic checker, so there is a scoring route with no model in the " +
      "loop at all. The same responses are then scored by five AI judges, " +
      "chosen so that no frontier judge shares a developer with any verifier. " +
      "Where the deterministic route and the judge route disagree, both are " +
      "published." }));
    root.appendChild(h("p", { html:
      "The study also reports what it failed to establish. Several claims " +
      "carried in earlier versions of this work were withdrawn after the " +
      "corrected analyses, and they are kept in the registry as withdrawn " +
      "rather than deleted." }));
    const est = cl.claims.filter(c => c.status === "established").length;
    root.appendChild(h("div", { class: "tiles" }, [
      ["" + b.n_relations, "checker-certified relations"],
      ["" + b.n_manuscripts, "held-out manuscripts"],
      ["" + b.n_relations_experiment_F, "scored in Experiment F"],
      ["" + b.n_defect_families, "defect families (F frame)"],
      ["5", "verifier models"],
      ["5", "AI judges (3 local, 2 frontier)"],
      ["" + est, "established claims"],
    ].map(([val, key]) => h("div", { class: "tile" }, [
      h("div", { class: "v", text: val }), h("div", { class: "k", text: key })]))));

    root.appendChild(h("p", { class: "small muted", text: b.relation_accounting }));
    root.appendChild(h("h2", { text: "Benchmark construction" }));
    root.appendChild(h("p", { html:
      `Each item is a <strong>quantitative relation</strong> taken from a published ` +
      `manuscript and certified by a deterministic checker. Each relation is presented ` +
      `in three evidence states: <code>E0</code> with a defect this study injected, ` +
      `<code>E1</code> exactly as published, and <code>E2</code> with a second ` +
      `perturbation.` }));
    root.appendChild(callout("warn", "The defects are synthetic.",
      b.defects_are_synthetic));

    root.appendChild(h("h2", { text: "Experimental design" }));
    root.appendChild(h("p", { html:
      `Five verifier models each answer every relation in two response formats ` +
      `(a list arm and a verdict arm). Their answers are then scored three ways: by a ` +
      `<strong>frozen deterministic checker</strong>, by three <strong>local ` +
      `open-weight AI judges</strong>, and by two <strong>frontier API judges</strong> ` +
      `that share no developer with any verifier.` }));

    root.appendChild(h("h2", { text: "Key verified findings" }));
    const keys = ["C-001", "C-003", "C-005", "C-006", "C-101", "C-007"];
    keys.forEach(id => {
      const c = cl.claims.find(x => x.id === id);
      if (!c) return;
      root.appendChild(h("div", { class: "card" }, [
        h("div", null, [badge(c.status), " ", h("code", { text: c.id })]),
        h("p", { text: c.claim, style: "margin-bottom:.2rem" }),
        h("p", { class: "small muted", text: "Evidence: " + c.evidence })]));
    });
    root.appendChild(callout("bad", "What this study does not establish.",
      "No human adjudication of <strong>model semantic output</strong> was " +
      "performed: nobody read a verifier's response and ruled on whether its " +
      "reasoning was correct, and no AI judge was validated against such a " +
      "ruling. A separate six-volunteer exercise did collect blinded " +
      "<strong>reference labels</strong> on 16 relations &mdash; judgements " +
      "about the relations themselves, not about any model's output &mdash; " +
      "and is reported as aggregate counts only. No AI judge is human ground " +
      "truth or a substitute for expert review. Absolute rates depend on which " +
      "judge produced them. See the Reproducibility section and the full claim " +
      "registry."));
  };

  S.benchmark = function (root) {
    const b = DATA.benchmark;
    root.appendChild(h("h1", { text: "Benchmark explorer" }));
    root.appendChild(h("p", { class: "lede", text:
      "What an item looks like, how the evidence states differ, and exactly how a " +
      "response is scored." }));

    root.appendChild(h("h2", { text: "Defect families" }));
    const fams = Object.keys(b.defect_families).sort();
    const rows = fams.map(f => {
      const d = b.defect_families[f];
      return [f, { v: d.n_relations, num: 1 }, { v: d.n_responses, num: 1 },
        { v: d.n_manuscripts, num: 1 }];
    });
    const hdr = ["Defect family", "Relations", "Responses", "Manuscripts"];
    const svg = C.barsCI({
      rows: fams.map(f => ({ label: f, value: b.defect_families[f].n_relations,
        ci: null, n: b.defect_families[f].n_relations })),
      max: Math.max(...fams.map(f => b.defect_families[f].n_relations)) * 1.15,
      colorIndex: 0,
      valueFmt: r => String(r.value),
      tickFmt: t => String(Math.round(t)),
      hover: r => `${r.label}: ${r.value} relations`,
      ariaLabel: "Relations per defect family"
    });
    root.appendChild(figure(svg,
      "Relations per defect family. Counts, not rates. " +
      b.defect_families_scope, table(hdr, rows)));
    root.appendChild(downloadBtn("vtb_defect_families.csv", hdr, rows));

    root.appendChild(h("h2", { text: "Evidence states" }));
    const es = b.evidence_states;
    root.appendChild(table(["State", "Meaning"],
      Object.keys(es).map(k => [k, es[k]])));

    root.appendChild(h("h2", { text: "Response arms" }));
    root.appendChild(table(["Arm", "Meaning"],
      Object.keys(b.response_arms).map(k => [k, b.response_arms[k]])));

    root.appendChild(h("h2", { text: "Scoring rules and endpoint definitions" }));
    root.appendChild(table(["Endpoint", "Definition"],
      Object.keys(b.scoring_endpoints).map(k => [k, b.scoring_endpoints[k]])));
    root.appendChild(callout("warn", "Three different things.",
      "<strong>Allegation propensity</strong> is how often a model says something is " +
      "wrong. <strong>Localization</strong> is whether it cites the line that was " +
      "actually perturbed. <strong>Semantic correctness</strong> is whether the " +
      "problem it describes is the real one. A model can score high on the first " +
      "while failing the other two, and this benchmark reports them separately."));

    root.appendChild(h("h2", { text: "A safe synthetic example" }));
    root.appendChild(h("p", { class: "small muted", text:
      "Fabricated for illustration. It is not drawn from any manuscript in the corpus." }));
    root.appendChild(h("div", { class: "card" }, [
      h("p", { html: "<strong>Relation (synthetic).</strong> " +
        "“Accuracy rose from 71.2% to 78.4%, a gain of 7.2 points.”" }),
      h("p", { html: "<strong>E1, as published.</strong> 78.4 − 71.2 = 7.2. " +
        "The relation holds." }),
      h("p", { html: "<strong>E0, perturbed.</strong> " +
        "“…a gain of <strong>9.2</strong> points.” 78.4 − 71.2 = 7.2 ≠ 9.2." }),
      h("p", { class: "small muted", html:
        "A correct E0 response alleges a problem <em>and</em> cites the arithmetic " +
        "line. Alleging without citing it counts as an allegation but not as " +
        "localization." })]));
    root.appendChild(callout("", "Privacy", b.privacy));
  };

  S.verifiers = function (root) {
    const v = DATA.verifiers;
    root.appendChild(h("h1", { text: "Verifier comparison" }));
    root.appendChild(h("p", { class: "lede", text:
      "The five verifier models on the frozen deterministic endpoint. These are " +
      "properties of the deterministic scorer, not of any AI judge." }));

    const metrics = {
      detection_E0: "Detection rate (E0)",
      false_alarm_E1: "False-alarm rate (E1)",
      youden_j: "Youden's J",
      balanced_accuracy: "Balanced accuracy"
    };
    const ctrl = h("div", { class: "controls" });
    const sel = h("select", { id: "vmetric", "aria-label": "Metric" },
      Object.keys(metrics).map(k => h("option", { value: k, text: metrics[k] })));
    ctrl.appendChild(h("div", { class: "ctrl" },
      [h("label", { for: "vmetric", text: "Metric" }), sel]));
    const selSort = h("select", { id: "vsort", "aria-label": "Sort" }, [
      h("option", { value: "metric", text: "By selected metric" }),
      h("option", { value: "name", text: "By model name" })]);
    ctrl.appendChild(h("div", { class: "ctrl" },
      [h("label", { for: "vsort", text: "Sort" }), selSort]));
    root.appendChild(ctrl);

    const host = h("div");
    root.appendChild(host);
    function draw() {
      host.textContent = "";
      const mk = sel.value;
      let models = v.ordering.slice();
      if (selSort.value === "name")
        models.sort((a, b) => v.per_model[a].label.localeCompare(v.per_model[b].label));
      else models.sort((a, b) => (v.per_model[b][mk].value) - (v.per_model[a][mk].value));
      const isFA = mk === "false_alarm_E1";
      const rows = models.map(m => ({
        label: v.per_model[m].label, value: v.per_model[m][mk].value,
        ci: v.per_model[m][mk].ci95, n: v.per_model[m].n_responses
      }));
      const svg = C.barsCI({
        rows, max: 1, colorIndex: isFA ? 1 : 0,
        valueFmt: r => fmt(r.value, 3),
        hover: r => `${r.label}\n${metrics[mk]}: ${fmt(r.value, 3)}\n95% CI ${ciTxt(r.ci)}`,
        ariaLabel: metrics[mk] + " by verifier model"
      });
      const hdr = ["Model", "Developer", metrics[mk], "95% CI low", "95% CI high",
        "n responses", "n manuscripts"];
      const trows = models.map(m => {
        const d = v.per_model[m];
        return [d.label, d.developer, { v: fmt(d[mk].value, 4), num: 1 },
          { v: fmt(d[mk].ci95[0], 4), num: 1 }, { v: fmt(d[mk].ci95[1], 4), num: 1 },
          { v: d.n_responses, num: 1 }, { v: d.n_manuscripts, num: 1 }];
      });
      host.appendChild(figure(svg,
        `${metrics[mk]} with manuscript-clustered 95% bootstrap intervals. ` +
        (isFA ? "Lower is better." : "Higher is better."),
        table(hdr, trows)));
      host.appendChild(downloadBtn(`vtb_verifiers_${mk}.csv`, hdr, trows));
    }
    sel.addEventListener("change", draw);
    selSort.addEventListener("change", draw);
    draw();

    root.appendChild(h("h2", { text: "Adjacent-pair separation" }));
    root.appendChild(h("p", { html:
      `On this deterministic endpoint <strong>${v.n_adjacent_separated} of ` +
      `${v.n_adjacent_pairs}</strong> adjacent contrasts exclude zero.` }));
    const nameOf = k => (v.per_model[k] && v.per_model[k].label) || k;
    const crows = v.adjacent_contrasts.map(a => ({
      label: `${nameOf(a.higher)} − ${nameOf(a.lower)}`, diff: a.diff,
      ci: a.ci95, separated: a.separated }));
    root.appendChild(figure(C.contrasts({ rows: crows,
      ariaLabel: "Adjacent model contrasts on the deterministic endpoint" }),
      "Paired differences between adjacent models, resampling manuscripts. " +
      "A filled interval crossing the dashed zero line is not separated.",
      table(["Contrast (higher \u2212 lower)", "Difference", "95% CI low",
             "95% CI high", "Separated"],
        v.adjacent_contrasts.map(a => [`${a.higher} − ${a.lower}`,
          { v: fmt(a.diff, 4), num: 1 }, { v: fmt(a.ci95[0], 4), num: 1 },
          { v: fmt(a.ci95[1], 4), num: 1 }, a.separated ? "yes" : "no"]))));
    root.appendChild(callout("warn", "This is endpoint-specific.", (() => {
      // Counted over the whole judge x pair grid. Quoting one pair, or one
      // judge's contrasts, hid a pair that fails under a different judge.
      const sm = DATA.judges.adjacent_contrast_summary;
      const weak = sm.by_pair.filter(p => !p.separates_under_every_judge)
        .map(p => `${(v.per_model[p.higher] || {}).label || p.higher} vs ` +
                  `${(v.per_model[p.lower] || {}).label || p.lower} ` +
                  `(${p.n_judges_separating}/${p.n_judges})`);
      return "All four adjacent pairs separate on the deterministic endpoint. " +
        `Under the AI-judge endpoint only ` +
        `<strong>${sm.n_separated_over_all_judge_pair_contrasts} of ` +
        `${sm.n_judge_pair_contrasts}</strong> judge × pair contrasts ` +
        `separate, and ${sm.n_pairs_separating_under_every_judge} of ` +
        `${sm.n_adjacent_pairs} pairs separate under every judge. These do ` +
        `not: ${weak.join("; ")}. See the Robustness section before quoting a ` +
        `ranking.`;
    })()));
  };

  S.interface = function (root) {
    const E = DATA.experiments.experiments;
    root.appendChild(h("h1", { text: "Interface experiment" }));
    root.appendChild(h("p", { class: "lede", text:
      "Does the response format change how well a verifier discriminates a perturbed " +
      "relation from a sound one? Four attempts to answer that, in order." }));

    root.appendChild(callout("bad", "Headline: inconclusive.",
      "The corrected experiment finds <strong>no established discrimination " +
      "advantage for either response interface</strong>. The earlier positive " +
      "result came from a confounded comparison."));

    const order = [["original_disclosure", "exploratory"],
                   ["experiment_A", "exploratory"],
                   ["experiment_F", "established"],
                   ["experiment_E1", "established"]];
    order.forEach(([key, _]) => {
      const e = E[key];
      if (!e) return;
      const card = h("div", { class: "card" });
      card.appendChild(h("h3", null, [e.title, " ", badge(
        e.classification === "established" ? "established" : "exploratory")]));
      card.appendChild(h("p", { class: "small muted", text: "Status: " + e.status }));
      if (e.what_it_was) card.appendChild(h("p", { text: e.what_it_was }));
      if (e.why_superseded) card.appendChild(callout("warn", "Superseded", e.why_superseded));
      if (e.CONFOUND) card.appendChild(callout("bad", "Confounded", e.CONFOUND));
      if (e.what_was_corrected) {
        const w = e.what_was_corrected;
        if (typeof w === "string") {
          card.appendChild(callout("good", "What was corrected", w));
        } else {
          // Structured: what was equalised vs what differs BY DESIGN. The two
          // must not be collapsed - the arm instruction and schema ARE the
          // manipulation, so the payloads are not byte-identical.
          card.appendChild(callout("good", "What was corrected",
            w.what_the_correction_was));
          card.appendChild(table(["Held constant across the arms",
                                  "Intentionally different (the manipulation)"],
            Array.from({ length: Math.max(w.held_constant.length,
                                          w.intentionally_different.length) },
              (_, i) => [w.held_constant[i] || "\u2014",
                         w.intentionally_different[i] || "\u2014"])));
          card.appendChild(callout("warn", "Not byte-identical, by design.",
            w.why_not_byte_identical));
        }
      }
      if (e.NOT_GENERALIZATION) card.appendChild(callout("bad",
        "Not generalization", e.NOT_GENERALIZATION));
      if (e.interpretation_guard) card.appendChild(callout("warn",
        "How to read a null", e.interpretation_guard));
      if (e.endpoints) {
        const eps = Object.keys(e.endpoints);
        const hdr = ["Endpoint", "\u0394TPR " + ARMDIR, "\u0394TPR 95% CI",
                     "\u0394FPR " + ARMDIR, "\u0394J " + ARMDIR, "\u0394J 95% CI",
          "ΔJ excludes 0", "n"];
        const trows = eps.map(k => {
          const d = e.endpoints[k];
          return [k, { v: fmt(d.dTPR, 2), num: 1 },
            { v: ciTxt2(d.dTPR_ci), num: 1 },
            { v: fmt(d.dFPR, 2), num: 1 }, { v: fmt(d.dJ, 2), num: 1 },
            { v: ciTxt2(d.dJ_ci), num: 1 },
            d.dJ_excludes_zero ? "yes" : "no", { v: d.n, num: 1 }];
        });
        card.appendChild(table(hdr, trows,
          "Arm contrast " + ARMDIR + ", percentage points. A POSITIVE value " +
          "means the VERDICT arm scored higher."));
        card.appendChild(downloadBtn(`vtb_${key}_endpoints.csv`, hdr, trows));
      }
      if (e.combined) {
        // Rendered as tables rather than dumped as JSON: a raw dump showed
        // seventeen-digit floats and is not a figure anyone can read.
        card.appendChild(h("h3", { text: "Both executions combined" }));
        Object.keys(e.combined).sort().forEach(scoring => {
          const blk = e.combined[scoring];
          Object.keys(blk).sort().forEach(ep => {
            const d = blk[ep];
            if (!d || !d.L || !d.V) return;
            const chdr = ["Arm", "TPR", "FPR", "Youden's J", "Balanced accuracy"];
            const crows = ["L", "V"].map(a => [
              a === "L" ? "List" : "Verdict",
              { v: fmt(d[a].TPR, 2), num: 1 }, { v: fmt(d[a].FPR, 2), num: 1 },
              { v: fmt(d[a].J, 2), num: 1 }, { v: fmt(d[a].BA, 2), num: 1 }]);
            const dh = ["Contrast " + ARMDIR, "Value", "95% CI",
                        "Excludes zero"];
            const dr = ["dTPR", "dFPR", "dJ", "dBA"].filter(k => d[k]).map(k => [
              k, { v: fmt(d[k].value, 2), num: 1 },
              ciTxt2(d[k].ci95), d[k].excludes_zero ? "yes" : "no"]);
            card.appendChild(h("h4", { class: "small",
              text: `${scoring.replace(/_/g, " ")} · ${ep}` +
                    (d.n_cells ? ` · ${d.n_cells} cells, ${d.n_clusters} clusters` : "") }));
            card.appendChild(table(chdr, crows, "Percentage points."));
            card.appendChild(table(dh, dr));
            card.appendChild(downloadBtn(
              `vtb_${key}_${scoring}_${ep}.csv`, dh, dr));
            if (d.note) card.appendChild(h("p", { class: "small muted", text: d.note }));
          });
        });
      }
      root.appendChild(card);
    });

    const g = E.grounded_endpoint;
    if (g && g.abstention_scoring_sensitivity) {
      root.appendChild(h("h2", { text: "Abstention sensitivity" }));
      root.appendChild(h("p", { text:
        "Unresolved responses can be dropped, counted as misses, or counted as " +
        "detections. The choice moves the numbers, so all of them are shown." }));
      const A = g.abstention_scoring_sensitivity;
      const ahdr = ["Endpoint", "Scoring rule", "\u0394J " + ARMDIR, "95% CI",
                    "Excludes zero"];
      const arows = [];
      Object.keys(A).sort().forEach(ep => {
        const d = A[ep];
        Object.keys(d.dJ_by_scoring).sort().forEach(rule => {
          arows.push([ep, rule.replace(/_/g, " "),
            { v: fmt(d.dJ_by_scoring[rule], 2), num: 1 },
            ciTxt2(d.ci_by_scoring[rule]),
            d.excludes_zero_by_scoring[rule] ? "yes" : "no"]);
        });
      });
      root.appendChild(table(ahdr, arows,
        "Percentage points. Every scoring rule that was computed is listed, " +
        "including the ones that disagree."));
      root.appendChild(downloadBtn("vtb_abstention_sensitivity.csv", ahdr, arows));
      root.appendChild(table(["Endpoint", "All three rules agree", "Sign stable",
                              "Protocol status"],
        Object.keys(A).sort().map(ep => [ep,
          A[ep].agrees_across_all_three ? "yes" : "no",
          A[ep].sign_stable ? "yes" : "no", A[ep].protocol_status])));
      root.appendChild(callout("warn", "Post hoc", g.POST_HOC_WARNING));
    }
  };

  S.judges = function (root) {
    const j = DATA.judges, cal = DATA.calibration;
    root.appendChild(h("h1", { text: "AI evaluator comparison" }));
    root.appendChild(h("p", { class: "lede", text:
      "Three local open-weight judges, two frontier API judges, and the " +
      "deterministic scorer, all applied to the same frozen responses." }));
    root.appendChild(callout("bad", "Judges are instruments, not ground truth.",
      "No judge here is human validation, an adjudicator, or a reference standard. " +
      "Judges are never pooled and no consensus is constructed."));

    const ids = Object.keys(j.per_judge);
    root.appendChild(h("h2", { text: "Coverage, validity and abstention" }));
    const hdr = ["Judge", "Kind", "Developer", "Schema validity", "Invalid",
      "Abstention", "E0 decided", "E0 coverage"];
    const trows = ids.map(id => {
      const d = j.per_judge[id];
      return [d.label, d.kind, d.developer, { v: fmt(d.schema_validity, 4), num: 1 },
        { v: d.n_invalid, num: 1 }, { v: fmt(d.abstention_rate, 4), num: 1 },
        { v: d.E0_decided, num: 1 }, { v: fmt(d.E0_coverage, 4), num: 1 }];
    });
    root.appendChild(table(hdr, trows));
    root.appendChild(downloadBtn("vtb_judge_coverage.csv", hdr, trows));
    root.appendChild(callout("warn", "Accuracy and coverage must be read together.",
      "A judge that abstains on hard items raises its accuracy by lowering its " +
      "coverage. The two numbers are not comparable across judges at face value."));

    root.appendChild(h("h2", { text: "Per-verifier identification rate, by judge" }));
    const models = Object.keys(DATA.verifiers.per_model);
    const ctrl = h("div", { class: "controls" });
    const boxes = {};
    ids.forEach((id, i) => {
      const cb = h("input", { type: "checkbox", id: "jc" + i, checked: "checked" });
      boxes[id] = cb;
      ctrl.appendChild(h("label", { class: "chk", for: "jc" + i },
        [cb, j.per_judge[id].label]));
    });
    root.appendChild(ctrl);
    const host = h("div"); root.appendChild(host);
    function draw() {
      host.textContent = "";
      const active = ids.filter(id => boxes[id].checked);
      if (!active.length) {
        host.appendChild(h("p", { class: "muted", text: "Select at least one judge." }));
        return;
      }
      const cats = DATA.verifiers.ordering.map(m => ({
        label: DATA.verifiers.per_model[m].label, key: m }));
      const series = active.map(id => ({
        label: j.per_judge[id].label,
        values: cats.map(c => {
          const d = j.per_judge[id].per_verifier_identification_E0[c.key];
          return d ? { value: d.value, ci: d.ci95, n: d.n } : null;
        })
      }));
      host.appendChild(legend(series.map(s => ({ label: s.label }))));
      host.appendChild(figure(C.groupedCI({
        categories: cats, series, max: 1,
        ariaLabel: "Intended-defect identification rate by verifier and judge"
      }), "Rate at which each judge credits each verifier with identifying the " +
          "injected defect at E0, with manuscript-clustered 95% intervals. " +
          "<strong>The level depends on the judge.</strong>",
        table(["Verifier", ...series.map(s => s.label)],
          cats.map((c, ci) => [c.label, ...series.map(s =>
            ({ v: s.values[ci] ? fmt(s.values[ci].value, 3) : "n/a", num: 1 }))]))));
      const dl = ["Verifier", ...series.map(s => s.label)];
      host.appendChild(downloadBtn("vtb_judge_by_verifier.csv", dl,
        cats.map((c, ci) => [c.label, ...series.map(s =>
          s.values[ci] ? fmt(s.values[ci].value, 4) : "")])));
    }
    ids.forEach(id => boxes[id].addEventListener("change", draw));
    draw();

    root.appendChild(h("h2", { text: "Deterministic scoring baseline" }));
    root.appendChild(table(["Verifier", "Detection (E0)", "False positive (E1)", "n"],
      Object.keys(j.deterministic_baseline).map(m => {
        const d = j.deterministic_baseline[m];
        return [m, { v: fmt(d.detection_E0, 3), num: 1 },
          { v: fmt(d.false_positive_E1, 3), num: 1 }, { v: d.n, num: 1 }];
      }), "A different estimand on a different endpoint. Do not difference it " +
          "against AI-judge levels."));

    root.appendChild(h("h2", { text: "Judge disagreement" }));
    const arows = Object.keys(j.agreement).map(k => {
      const a = j.agreement[k];
      const s = a.substantive_allegation, su = a.support;
      return [k.replace("|", " ↔ "), { v: a.n_common_valid, num: 1 },
        { v: s.kappa === null ? "n/a" : fmt(s.kappa, 3), num: 1 },
        { v: fmt(s.raw_agreement, 3), num: 1 },
        { v: su.kappa === null ? "n/a" : fmt(su.kappa, 3), num: 1 },
        { v: fmt(su.raw_agreement, 3), num: 1 },
        su.interpretable ? "yes" : "no"];
    });
    root.appendChild(table(["Judge pair", "n common", "κ substantive",
      "raw agr. subst.", "κ support", "raw agr. support", "κ interpretable"], arows));
    root.appendChild(downloadBtn("vtb_judge_agreement.csv",
      ["pair", "n_common", "kappa_substantive", "raw_substantive", "kappa_support",
        "raw_support", "kappa_interpretable"], arows));
    root.appendChild(callout("warn", "Where κ is not interpretable.",
      "One local judge answers <code>SUPPORTED</code> on every valid record. Against " +
      "a constant rater κ is algebraically 0 whatever the data, so κ there says " +
      "nothing about agreement — read the raw agreement column instead, which " +
      "ranges from 0.535 to 0.919 across those same pairs."));

    root.appendChild(h("h2", { text: "Reference-control performance" }));
    root.appendChild(h("p", { text: cal.what_this_measures }));
    const rs = cal.reference_strategies;
    root.appendChild(callout("bad", "There is no universal chance floor.",
      `Uniform guessing over the collapsed decided space scores ` +
      `${fmt(rs.uniform_over_collapsed_2x2, 3)}, and over the raw answer space ` +
      `${fmt(rs.uniform_over_raw_4x2, 3)}. But a <strong>constant</strong> ` +
      `uninformative reply scores <strong>${fmt(rs.best_constant_accuracy, 3)}</strong> ` +
      `(“${rs.best_constant_strategy}”). Compare judges to that, not to 0.25.`));
    const chdr = ["Judge", "Accuracy on decided", "Decided", "Of valid", "Coverage",
      "Abstention counted wrong"];
    const ctrows = ids.map(id => {
      const d = cal.per_judge[id];
      return [j.per_judge[id].label, { v: fmt(d.accuracy_on_decided, 4), num: 1 },
        { v: d.n_decided, num: 1 }, { v: d.n_keyed_valid, num: 1 },
        { v: fmt(d.coverage_decided_over_valid, 3), num: 1 },
        { v: fmt(d.accuracy_over_all_keyed_abstention_as_wrong, 4), num: 1 }];
    });
    const refLine = rs.best_constant_accuracy;
    root.appendChild(figure(C.barsCI({
      rows: ids.map(id => ({ label: j.per_judge[id].label,
        value: cal.per_judge[id].accuracy_on_decided, ci: null })),
      max: 1, colorIndex: 2,
      valueFmt: r => fmt(r.value, 3),
      hover: r => `${r.label}: ${fmt(r.value, 3)} on decided controls\n` +
        `constant uninformative reply scores ${fmt(refLine, 3)}`,
      ariaLabel: "Keyed-control accuracy by judge"
    }), (() => {
      // Counted from the data. Written out by hand this said "two of the
      // three", which the numbers do not support.
      const loc = Object.keys(cal.per_judge)
        .filter(k => j.per_judge[k] && j.per_judge[k].kind !== "api");
      const below = loc.filter(k =>
        cal.per_judge[k].accuracy_on_decided <= refLine);
      const near = loc.filter(k => {
        const d = cal.per_judge[k].accuracy_on_decided - refLine;
        return d > 0 && d <= 0.02;
      });
      return `Keyed-control accuracy. A constant uninformative reply scores ` +
        `<strong>${fmt(refLine, 3)}</strong>; ${below.length} of the ` +
        `${loc.length} local judges ${below.length === 1 ? "is" : "are"} at or ` +
        `below that` +
        (near.length ? `, and ${near.length} more ` +
          `${near.length === 1 ? "clears" : "clear"} it by under two points` : "")
        + `.`;
    })(), table(chdr, ctrows)));
    root.appendChild(downloadBtn("vtb_calibration.csv", chdr, ctrows));

    root.appendChild(h("h3", { text: "Per control class" }));
    const classes = ["R1", "R2", "R3", "R5"];
    root.appendChild(table(["Judge", ...classes.map(c => c + " acc."),
      ...classes.map(c => c + " n")],
      ids.map(id => {
        const pc = cal.per_judge[id].per_class;
        return [j.per_judge[id].label,
          ...classes.map(c => ({ v: pc[c] && pc[c].accuracy_on_decided !== null
            ? fmt(pc[c].accuracy_on_decided, 3) : "n/a", num: 1 })),
          ...classes.map(c => ({ v: pc[c] ? pc[c].n_decided : 0, num: 1 }))];
      }), "R4 and R6 are unscorable by construction and are excluded: " +
          Object.values(cal.unscorable).join("; ") + "."));
  };

  S.independence = function (root) {
    const I = DATA.independence;
    root.appendChild(h("h1", { text: "Judge independence" }));
    root.appendChild(h("p", { class: "lede", text:
      "Which judges share a model, a family, or a developer with the verifiers they " +
      "score." }));
    const models = Object.keys(DATA.verifiers.per_model);
    const ids = Object.keys(I.per_judge);
    const t = h("table");
    t.appendChild(h("caption", { text:
      "Relationship between each judge (row) and each verifier it scores (column)." }));
    const thead = h("thead");
    thead.appendChild(h("tr", null, [h("th", { scope: "col", text: "Judge" }),
      h("th", { scope: "col", text: "Kind" }),
      ...models.map(m => h("th", { scope: "col",
        text: DATA.verifiers.per_model[m].label }))]));
    t.appendChild(thead);
    const tb = h("tbody");
    ids.forEach(id => {
      const d = I.per_judge[id];
      tb.appendChild(h("tr", null, [
        h("th", { scope: "row", text: d.label }),
        h("td", { text: d.kind }),
        ...models.map(m => h("td", null,
          [h("span", { class: "pill " + d.relations[m],
            text: d.relations[m].replace("_", " ").toLowerCase() })]))]));
    });
    t.appendChild(tb);
    root.appendChild(h("div", { class: "tbl-wrap" }, [t]));
    root.appendChild(downloadBtn("vtb_independence.csv",
      ["judge", "kind", ...models],
      ids.map(id => [I.per_judge[id].label, I.per_judge[id].kind,
        ...models.map(m => I.per_judge[id].relations[m])])));

    root.appendChild(h("h2", { text: "Frontier and local are separate evaluations" }));
    root.appendChild(table(["Judge", "Kind", "Fully developer-disjoint", "Scores itself"],
      ids.map(id => {
        const d = I.per_judge[id];
        return [d.label, d.kind, d.fully_developer_disjoint ? "yes" : "no",
          d.judges_itself ? "YES" : "no"];
      })));
    root.appendChild(callout("warn", "What independence does and does not buy.",
      I.what_independence_buys));
  };

  S.repro = function (root) {
    const R = DATA.reproducibility, M = DATA.MANIFEST;
    root.appendChild(h("h1", { text: "Reproducibility" }));
    root.appendChild(h("p", { class: "lede", text:
      "What you can recompute from this website, what needs the restricted records, " +
      "and how the published numbers were checked." }));

    root.appendChild(callout("bad", "Aggregates only.",
      R.public_vs_restricted.EXPLICIT));

    root.appendChild(h("h2", { text: "Three levels of reproduction" }));
    root.appendChild(h("p", { text:
      "The release is organised so that the cheapest level needs nothing at all. " +
      "Each higher level adds a requirement, and each is stated plainly rather " +
      "than folded into one reproducibility claim." }));
    const LV = [
      ["l1", "Level 1 — free public verification",
       "No GPU, no API key, no restricted material, no account.",
       ["Run the full automated suite against the public data layer.",
        "Recompute the statistics the released counts support - 10 of the 14 " +
        "reported - from the cluster counts, offline or in the " +
        "Verify-it-yourself section.",
        "Exercise the whole scoring and analysis pipeline on the synthetic fixtures.",
        "Check the schema, the cross-file consistency and the privacy regressions."],
       "python3 -I tests/run_all.py"],
      ["l2", "Level 2 — local model reproduction",
       "Your own GPUs, plus legitimate access to the benchmark materials.",
       ["Re-run the five open-weight verifiers from the documented checkpoints, " +
        "quantisation, serving engine and generation settings.",
        "Re-run the three local AI judges.",
        "Re-score and re-analyse from your own generations.",
        "The pipeline can be exercised end to end on the synthetic fixtures " +
        "without the restricted corpus; the published numbers cannot be " +
        "reproduced without it."],
       "docs/science/REPRODUCIBILITY.md → Level 2"],
      ["l3", "Level 3 — frontier API reproduction",
       "Your own API credentials and your own budget. This project's accounts are " +
       "never used, never proxied and never reachable from this page.",
       ["Re-run the two frontier judges with the frozen prompts, schema and " +
        "request settings.",
        "Spending caps, checkpointing and resume are under your control.",
        "Token and cost estimates are documented before you spend anything.",
        "A dry run against the synthetic fixtures costs nothing and calls no API."],
       "ANTHROPIC_API_KEY=... python3 reproducibility/frontier/run_frontier_judge.py --help"]
    ];
    const lv = h("div", { class: "levels" });
    LV.forEach(([cls, title, req, items, cmd]) => {
      const d = h("div", { class: "level " + cls });
      d.appendChild(h("h3", { text: title }));
      d.appendChild(h("p", { class: "small muted", text: "Requires: " + req }));
      d.appendChild(h("ul", null, items.map(x => h("li", { text: x }))));
      d.appendChild(h("pre", { text: cmd }));
      lv.appendChild(d);
    });
    root.appendChild(lv);
    root.appendChild(callout("bad", "No credentials, ever.",
      "This website makes no API call of any kind. There is no key input field, " +
      "no proxy, no embedded credential and no third-party request. Level 3 runs " +
      "on your machine, with your account, under your spending cap."));
    root.appendChild(h("div", { class: "grid cols-2" }, [
      h("div", { class: "card" }, [h("h3", { text: "Reproducible from this repository" }),
        h("ul", null, R.public_vs_restricted.reproducible_from_this_repository
          .map(x => h("li", { text: x })))]),
      h("div", { class: "card" }, [h("h3", { text: "Requires restricted records" }),
        h("ul", null, R.public_vs_restricted.requires_restricted_records
          .map(x => h("li", { text: x })))])]));

    root.appendChild(h("h2", { text: "Code and data availability" }));
    root.appendChild(h("div", { class: "cards" }, [
      ["Code", "All analysis, build, scoring and reproduction code is in the " +
        "repository under the licence in LICENSE. The deterministic build that " +
        "produced every figure on this site is in public_build/."],
      ["Public data", "docs/data/v2/ — aggregates and cluster-level sufficient " +
        "statistics, with a checksum manifest. Downloadable as CSV from every " +
        "table on this site."],
      ["Synthetic examples", "reproducibility/frontier/fixtures/ — written for " +
        "the fixture, produced by no model, and enough to exercise the entire " +
        "software pipeline without any restricted material."],
      ["Restricted", "The manuscripts, the per-response records, the relation " +
        "identifiers and the benchmark target lines are not published. They are " +
        "preserved under access control with integrity manifests."]
    ].map(([t, d]) => h("div", { class: "card" }, [
      h("h3", { text: t }), h("p", { text: d })]))));
    root.appendChild(callout("warn", "Superseded results are kept, not deleted.",
      "Where a later experiment supersedes an earlier one, both are published " +
      "and the earlier one is labelled. Withdrawn claims are retained in the " +
      "claim registry with the reason they were withdrawn."));

    root.appendChild(h("h2", { text: "Request accounting" }));
    const fa = R.frontier_request_accounting;
    root.appendChild(table(["Judge", "Requests", "Corpus", "Controls", "Refusals",
      "Truncations", "Billed failures"],
      Object.keys(fa).map(k => [k, { v: fa[k].requests, num: 1 },
        { v: fa[k].corpus, num: 1 }, { v: fa[k].controls, num: 1 },
        { v: fa[k].refusals, num: 1 }, { v: fa[k].truncations, num: 1 },
        { v: fa[k].billed_failures, num: 1 }])));
    root.appendChild(h("p", { class: "small muted", text:
      "Refusals, truncations and failures are reported even when zero, and " +
      "abstentions are retained rather than filtered out." }));

    root.appendChild(h("h2", { text: "Fixed-configuration repeatability" }));
    const fr = R.fixed_configuration_repeatability;
    root.appendChild(h("div", { class: "tiles" }, [
      [String(fr.n_paired_positions), "paired positions"],
      [String(fr.decision_changes_observed), "observed decision changes"],
      [fmt(fr.request_hash_identical_pct, 1) + "%", "identical request hashes"],
    ].map(([v, k]) => h("div", { class: "tile" }, [h("div", { class: "v", text: v }),
      h("div", { class: "k", text: k })]))));
    root.appendChild(callout("warn", "Scope of that result.",
      "This is <strong>" + fr.scope + "</strong>. It is not a claim of universal " +
      "determinism and not a claim of zero execution variance under other hardware, " +
      "servers, batch sizes or sampling settings."));

    root.appendChild(h("h2", { text: "Verification" }));
    const V = R.verification;
    root.appendChild(h("dl", { class: "kv" }, [
      h("dt", { text: "Frontier package checks" }), h("dd", { text: String(V.frontier_checks) }),
      h("dt", { text: "Project-wide checks" }), h("dd", { text: String(V.project_checks) }),
      h("dt", { text: "Independent reproduction" }), h("dd", { text: V.independent_reproduction })]));
    root.appendChild(h("p", { text: V.agreement }));

    root.appendChild(h("h2", { text: "Statistics" }));
    root.appendChild(h("dl", { class: "kv" }, Object.keys(R.statistics).flatMap(k =>
      [h("dt", { text: k.replace(/_/g, " ") }), h("dd", { text: String(R.statistics[k]) })])));

    root.appendChild(h("h2", { text: "Dataset and deployment version" }));
    root.appendChild(h("dl", { class: "kv" }, [
      h("dt", { text: "Data schema version" }), h("dd", { text: String(M.schema_version) }),
      h("dt", { text: "Built by" }), h("dd", { text: M.generated_by }),
      h("dt", { text: "Determinism" }),
      h("dd", { text: `seed ${M.determinism.seed}, ${M.determinism.bootstrap} resamples` }),
      h("dt", { text: "Deployed commit" }),
      h("dd", null, [h("code", { id: "build-commit",
        text: (DATA.deployed && DATA.deployed.commit)
          ? DATA.deployed.commit.slice(0, 12) : "local preview (unstamped)" })]),
      h("dt", { text: "Deployed at" }),
      h("dd", { text: (DATA.deployed && DATA.deployed.built_at) || "n/a" }),
    ]));
    root.appendChild(h("h3", { text: "Published file checksums" }));
    root.appendChild(table(["File", "Bytes", "SHA-256"],
      Object.keys(M.outputs).sort().map(k => [k, { v: M.outputs[k].bytes, num: 1 },
        { html: `<code class="small">${M.outputs[k].sha256.slice(0, 32)}…</code>` }])));
  };

  S.claims = function (root) {
    const cl = DATA.claims;
    root.appendChild(h("h1", { text: "Scientific claim registry" }));
    root.appendChild(h("p", { class: "lede", text: cl.what_this_is }));
    const ctrl = h("div", { class: "controls" });
    const sel = h("select", { id: "cstat", "aria-label": "Status filter" },
      [h("option", { value: "", text: "All statuses" }),
        ...Object.keys(cl.status_vocabulary).map(s =>
          h("option", { value: s, text: `${s} (${cl.counts[s] || 0})` }))]);
    ctrl.appendChild(h("div", { class: "ctrl" },
      [h("label", { for: "cstat", text: "Status" }), sel]));
    root.appendChild(ctrl);
    root.appendChild(table(["Status", "Meaning"],
      Object.keys(cl.status_vocabulary).map(k => [k, cl.status_vocabulary[k]])));
    const host = h("div"); root.appendChild(host);
    function draw() {
      host.textContent = "";
      const f = sel.value;
      const list = cl.claims.filter(c => !f || c.status === f);
      host.appendChild(h("p", { class: "small muted",
        text: `${list.length} claim${list.length === 1 ? "" : "s"}` }));
      list.forEach(c => {
        const card = h("div", { class: "card" });
        card.appendChild(h("div", null, [badge(c.status), " ",
          h("code", { text: c.id })]));
        card.appendChild(h("p", { text: c.claim, style: "margin:.35rem 0 .2rem" }));
        card.appendChild(h("p", { class: "small muted", text: "Evidence: " + c.evidence }));
        if (c.note) card.appendChild(h("p", { class: "small muted", text: "Note: " + c.note }));
        if (c.assertion) card.appendChild(h("p", { class: "small muted",
          text: `Checked in CI: ${c.assertion.path} ${c.assertion.op} ` +
                (typeof c.assertion.value === "number"
                   ? fmt(c.assertion.value, 4) : String(c.assertion.value)) }));
        host.appendChild(card);
      });
    }
    sel.addEventListener("change", draw);
    draw();
  };

  /* ---------------- router ---------------- */
  // Sections live in two files. Resolution is lazy so load order between
  // vtb.js and vtbmore.js cannot silently drop a section from the nav.
  const M = () => window.VTBSections || {};
  const SECTION_IDS = [
    ["overview", "Overview"],
    ["benchmark", "Benchmark"],
    ["methods", "Methodology"],
    ["verifiers", "Verifiers"],
    ["interface", "Interface experiment"],
    ["reasoning", "Reasoning"],
    ["judges", "AI evaluators"],
    ["independence", "Judge independence"],
    ["robustness", "Robustness"],
    ["verify", "Verify it yourself"],
    ["repro", "Reproduce"],
    ["claims", "Claims & limitations"],
  ];
  const SECTIONS = SECTION_IDS.map(([id, label]) =>
    [id, label, (root) => {
      const fn = S[id] || M()[id];
      if (!fn) throw new Error("section " + id + " is not registered");
      return fn(root);
    }]);

  function show(id, push) {
    const target = SECTIONS.find(s => s[0] === id) ? id : "overview";
    SECTIONS.forEach(([sid]) => {
      const sec = document.getElementById("sec-" + sid);
      if (sec) sec.hidden = sid !== target;
      const btn = document.getElementById("nav-" + sid);
      if (btn) btn.setAttribute("aria-current", String(sid === target));
    });
    const sec = document.getElementById("sec-" + target);
    if (sec && !sec.dataset.rendered) {
      try {
        SECTIONS.find(s => s[0] === target)[2](sec);
        sec.dataset.rendered = "1";
      } catch (err) {
        sec.appendChild(h("div", { class: "err" }, [
          h("strong", { text: "This section failed to render. " }),
          h("span", { text: String(err && err.message || err) })]));
        if (window.console) console.error("[vtb] section " + target, err);
      }
    }
    if (push && location.hash !== "#" + target) history.pushState(null, "", "#" + target);
    const main = document.getElementById("main");
    if (main) main.focus({ preventScroll: true });
  }

  function buildNav() {
    const nav = document.getElementById("nav");
    const main = document.getElementById("main");
    SECTIONS.forEach(([id, label]) => {
      nav.appendChild(h("button", { id: "nav-" + id, type: "button",
        onclick: () => show(id, true), text: label }));
      main.appendChild(h("section", { id: "sec-" + id, hidden: "hidden",
        "aria-label": label }));
    });
  }

  async function boot() {
    buildNav();
    const status = document.getElementById("status");
    try {
      const base = "data/v2/";
      await Promise.all(FILES.map(async f => {
        const r = await fetch(base + f + ".json", { cache: "no-cache" });
        if (!r.ok) throw new Error(`${f}.json → HTTP ${r.status}`);
        DATA[f === "MANIFEST" ? "MANIFEST" : f] = await r.json();
      }));
      status.remove();
      show((location.hash || "#overview").slice(1), false);
      window.addEventListener("hashchange", () =>
        show((location.hash || "#overview").slice(1), false));
      // The deployed revision is stamped by the Pages workflow at build time,
      // so the served site always states which commit produced it.
      try {
        const r = await fetch("deployed_revision.json", { cache: "no-cache" });
        if (r.ok) DATA.deployed = await r.json();
      } catch (e) { /* local preview: no stamp, not an error */ }
      const c = DATA.deployed && DATA.deployed.commit;
      const short = c ? c.slice(0, 12) : "local preview (unstamped)";
      const el = document.getElementById("footer-commit");
      if (el) el.textContent = short;
      const el2 = document.getElementById("build-commit");
      if (el2) el2.textContent = short;
    } catch (err) {
      status.className = "err";
      status.textContent = "Could not load the published data: " + err.message +
        ". The page needs docs/data/v2/*.json served alongside it.";
      if (window.console) console.error("[vtb] boot", err);
    }
  }
  if (document.readyState === "loading")
    document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
