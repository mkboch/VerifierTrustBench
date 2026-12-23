/* Minimal SVG chart toolkit for VerifierTrustBench. No dependencies.
   Every chart ships: value labels (the palette's light-mode contrast is below
   3:1, so labels are obligatory relief, not decoration), a hover layer, and a
   paired table view for assistive technology. */
(function (global) {
  "use strict";
  const NS = "http://www.w3.org/2000/svg";
  const SERIES = ["--s1", "--s2", "--s3", "--s4", "--s5"];

  function el(name, attrs, parent) {
    const n = document.createElementNS(NS, name);
    for (const k in attrs) if (attrs[k] !== null && attrs[k] !== undefined)
      n.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(n);
    return n;
  }
  function seriesColor(i) { return "var(" + SERIES[i % SERIES.length] + ")"; }
  function fmt(v, d) {
    if (v === null || v === undefined || Number.isNaN(v)) return "n/a";
    return Number(v).toFixed(d === undefined ? 3 : d);
  }
  function pct(v, d) {
    if (v === null || v === undefined) return "n/a";
    return (v * 100).toFixed(d === undefined ? 1 : d) + "%";
  }

  /* Horizontal bars with optional 95% CI whiskers.
     rows: [{label, value, ci:[lo,hi], n, color?}] */
  function barsCI(opts) {
    const rows = opts.rows || [];
    // A real coordinate space (not 0-100): with width:100% the viewBox aspect
    // ratio IS the rendered aspect ratio, so a 100-wide box made every row
    // absurdly tall. Width 800 with pixel-scale rows renders at sane size.
    const W = 800;
    const padL = opts.padL !== undefined ? opts.padL
      : Math.min(300, 18 + 7.6 * Math.max(...rows.map(r => (r.label || "").length), 8));
    const padR = 74;
    const rowH = 34, topPad = 16, botPad = 30;
    const H = topPad + rows.length * rowH + botPad;
    const max = opts.max !== undefined ? opts.max : 1;
    const svg = el("svg", {
      class: "chart", viewBox: `0 0 ${W} ${H}`,
      preserveAspectRatio: "xMinYMin meet",
      role: "img", "aria-label": opts.ariaLabel || opts.title || "chart"
    });
    const plotW = W - padL - padR;
    const x = v => padL + (v / max) * plotW;

    // recessive gridlines + axis ticks
    const ticks = opts.ticks || [0, 0.25, 0.5, 0.75, 1].map(t => t * max);
    ticks.forEach(t => {
      el("line", { class: "grid-line", x1: x(t), x2: x(t), y1: topPad - 4,
        y2: topPad + rows.length * rowH, "vector-effect": "non-scaling-stroke" }, svg);
      const tx = el("text", { x: x(t), y: topPad + rows.length * rowH + 18,
        "text-anchor": "middle", style: "font-size:12px" }, svg);
      tx.textContent = opts.tickFmt ? opts.tickFmt(t) : fmt(t, 2);
    });

    rows.forEach((r, i) => {
      const y = topPad + i * rowH + rowH / 2;
      const bh = 17;
      const lab = el("text", { class: "lbl", x: padL - 8, y: y + 4.5,
        "text-anchor": "end", style: "font-size:13px" }, svg);
      lab.textContent = r.label;
      const v = r.value;
      if (v !== null && v !== undefined) {
        el("rect", {
          class: "bar", x: padL, y: y - bh / 2, width: Math.max(0.4, x(v) - padL),
          height: bh, rx: 4, fill: r.color || seriesColor(opts.colorIndex || 0),
          stroke: "var(--surface-1)", "stroke-width": 2
        }, svg);
        if (r.ci && r.ci[0] !== null && r.ci[1] !== null) {
          const g = el("g", { class: "ci" }, svg);
          el("line", { x1: x(r.ci[0]), x2: x(r.ci[1]), y1: y, y2: y,
            "vector-effect": "non-scaling-stroke" }, g);
          [r.ci[0], r.ci[1]].forEach(c =>
            el("line", { x1: x(c), x2: x(c), y1: y - 5, y2: y + 5,
              "vector-effect": "non-scaling-stroke" }, g));
        }
        const vt = el("text", { class: "val",
          x: Math.min(W - 4, Math.max(x(v), x(r.ci ? r.ci[1] : v)) + 8),
          y: y + 4.5, style: "font-size:13px" }, svg);
        vt.textContent = opts.valueFmt ? opts.valueFmt(r) : fmt(v, 3);
      } else {
        const vt = el("text", { class: "val", x: padL + 6, y: y + 4.5,
          style: "font-size:13px;fill:var(--text-3)" }, svg);
        vt.textContent = "no data";
      }
      // hover target spans the whole row
      const hit = el("rect", { x: 0, y: y - rowH / 2, width: W, height: rowH,
        fill: "transparent", tabindex: 0, role: "button",
        "aria-label": `${r.label}: ${opts.hover ? opts.hover(r) : fmt(v, 3)}` }, svg);
      const tip = () => opts.hover ? opts.hover(r) :
        `${r.label}: ${fmt(v, 3)}${r.ci ? ` (95% CI ${fmt(r.ci[0], 3)}–${fmt(r.ci[1], 3)})` : ""}`;
      hit.addEventListener("mouseenter", e => global.VTB.tip.show(e, tip()));
      hit.addEventListener("mousemove", e => global.VTB.tip.move(e));
      hit.addEventListener("mouseleave", () => global.VTB.tip.hide());
      hit.addEventListener("focus", e => global.VTB.tip.show(e, tip()));
      hit.addEventListener("blur", () => global.VTB.tip.hide());
    });
    return svg;
  }

  /* Grouped bars: series x categories, one row block per category. */
  function groupedCI(opts) {
    const cats = opts.categories, series = opts.series;
    const W = 800;
    const padL = opts.padL !== undefined ? opts.padL
      : Math.min(300, 18 + 7.6 * Math.max(...cats.map(c => (c.label || "").length), 8));
    const padR = 70;
    const barH = 13, gap = 4, topPad = 14, botPad = 30;
    const blockH = series.length * (barH + gap) + 16;
    const H = topPad + cats.length * blockH + botPad;
    const max = opts.max !== undefined ? opts.max : 1;
    const plotW = W - padL - padR;
    const x = v => padL + (v / max) * plotW;
    const svg = el("svg", { class: "chart", viewBox: `0 0 ${W} ${H}`,
      preserveAspectRatio: "xMinYMin meet", role: "img",
      "aria-label": opts.ariaLabel || opts.title || "grouped chart" });
    (opts.ticks || [0, 0.25, 0.5, 0.75, 1].map(t => t * max)).forEach(t => {
      el("line", { class: "grid-line", x1: x(t), x2: x(t), y1: topPad - 4,
        y2: topPad + cats.length * blockH, "vector-effect": "non-scaling-stroke" }, svg);
      const tx = el("text", { x: x(t), y: topPad + cats.length * blockH + 18,
        "text-anchor": "middle", style: "font-size:12px" }, svg);
      tx.textContent = opts.tickFmt ? opts.tickFmt(t) : fmt(t, 2);
    });
    cats.forEach((cat, ci) => {
      const y0 = topPad + ci * blockH;
      const ct = el("text", { class: "lbl", x: padL - 8, y: y0 + blockH / 2 + 2,
        "text-anchor": "end", style: "font-size:13px" }, svg);
      ct.textContent = cat.label;
      series.forEach((s, si) => {
        const y = y0 + si * (barH + gap) + barH / 2 + 6;
        const d = s.values[ci];
        if (d && d.value !== null && d.value !== undefined) {
          el("rect", { class: "bar", x: padL, y: y - barH / 2,
            width: Math.max(0.5, x(d.value) - padL), height: barH, rx: 3.5,
            fill: seriesColor(si), stroke: "var(--surface-1)", "stroke-width": 2 }, svg);
          if (d.ci && d.ci[0] !== null) {
            const g = el("g", { class: "ci" }, svg);
            el("line", { x1: x(d.ci[0]), x2: x(d.ci[1]), y1: y, y2: y,
              "vector-effect": "non-scaling-stroke" }, g);
          }
          // Place the value past the CI whisker, not on top of it.
          const endX = (d.ci && d.ci[0] !== null) ? Math.max(x(d.value), x(d.ci[1]))
                                                  : x(d.value);
          const vt = el("text", { class: "val", x: Math.min(W - 4, endX + 7),
            y: y + 4, style: "font-size:11.5px" }, svg);
          vt.textContent = opts.valueFmt ? opts.valueFmt(d) : fmt(d.value, 3);
        }
        const hit = el("rect", { x: 0, y: y - barH / 2 - 2, width: W, height: barH + 4,
          fill: "transparent", tabindex: 0, role: "button",
          "aria-label": `${cat.label}, ${s.label}: ${d ? fmt(d.value, 3) : "no data"}` }, svg);
        const txt = `${cat.label} — ${s.label}: ${d ? fmt(d.value, 3) : "no data"}` +
          (d && d.ci && d.ci[0] !== null ? ` (95% CI ${fmt(d.ci[0], 3)}–${fmt(d.ci[1], 3)})` : "");
        hit.addEventListener("mouseenter", e => global.VTB.tip.show(e, txt));
        hit.addEventListener("mousemove", e => global.VTB.tip.move(e));
        hit.addEventListener("mouseleave", () => global.VTB.tip.hide());
        hit.addEventListener("focus", e => global.VTB.tip.show(e, txt));
        hit.addEventListener("blur", () => global.VTB.tip.hide());
      });
    });
    return svg;
  }

  /* Contrast plot: point estimate + CI, with a zero reference line. */
  function contrasts(opts) {
    const rows = opts.rows;
    const W = 800;
    const padL = opts.padL !== undefined ? opts.padL
      : Math.min(340, 18 + 7.4 * Math.max(...rows.map(r => (r.label || "").length), 10));
    const padR = 96;
    const rowH = 32, topPad = 14, botPad = 30;
    const H = topPad + rows.length * rowH + botPad;
    let lo = 0, hi = 0;
    rows.forEach(r => {
      [r.diff, r.ci && r.ci[0], r.ci && r.ci[1]].forEach(v => {
        if (typeof v === "number") { lo = Math.min(lo, v); hi = Math.max(hi, v); }
      });
    });
    const span = (hi - lo) || 1, m = span * 0.12;
    lo -= m; hi += m;
    const plotW = W - padL - padR;
    const x = v => padL + ((v - lo) / (hi - lo)) * plotW;
    const svg = el("svg", { class: "chart", viewBox: `0 0 ${W} ${H}`,
      preserveAspectRatio: "xMinYMin meet", role: "img",
      "aria-label": opts.ariaLabel || "contrast plot" });
    el("line", { class: "axis", x1: x(0), x2: x(0), y1: topPad - 4,
      y2: topPad + rows.length * rowH + 2, "stroke-dasharray": "5 4",
      "vector-effect": "non-scaling-stroke" }, svg);
    const zt = el("text", { x: x(0), y: topPad + rows.length * rowH + 18,
      "text-anchor": "middle", style: "font-size:12px" }, svg);
    zt.textContent = "0";
    rows.forEach((r, i) => {
      const y = topPad + i * rowH + rowH / 2;
      const lab = el("text", { class: "lbl", x: padL - 8, y: y + 4.2,
        "text-anchor": "end", style: "font-size:12.5px" }, svg);
      lab.textContent = r.label;
      const col = r.separated ? "var(--s1)" : "var(--text-3)";
      if (r.ci && r.ci[0] !== null) {
        el("line", { x1: x(r.ci[0]), x2: x(r.ci[1]), y1: y, y2: y, stroke: col,
          "stroke-width": 2.5, "stroke-linecap": "round",
          "vector-effect": "non-scaling-stroke" }, svg);
        [r.ci[0], r.ci[1]].forEach(c =>
          el("line", { x1: x(c), x2: x(c), y1: y - 6, y2: y + 6, stroke: col,
            "stroke-width": 2, "vector-effect": "non-scaling-stroke" }, svg));
      }
      el("circle", { cx: x(r.diff), cy: y, r: 5, fill: col,
        stroke: "var(--surface-1)", "stroke-width": 2 }, svg);
      const vt = el("text", { class: "val", x: W - 4, y: y + 4.2,
        "text-anchor": "end", style: "font-size:12.5px" }, svg);
      vt.textContent = (r.separated ? "" : "n.s. ") + fmt(r.diff, 3);
      const hit = el("rect", { x: 0, y: y - rowH / 2, width: W, height: rowH,
        fill: "transparent", tabindex: 0, role: "button",
        "aria-label": `${r.label}: difference ${fmt(r.diff, 3)}, ` +
          `95% CI ${fmt(r.ci && r.ci[0], 3)} to ${fmt(r.ci && r.ci[1], 3)}, ` +
          (r.separated ? "excludes zero" : "includes zero") }, svg);
      const txt = `${r.label}\ndifference ${fmt(r.diff, 3)}` +
        (r.ci ? `\n95% CI ${fmt(r.ci[0], 3)} to ${fmt(r.ci[1], 3)}` : "") +
        `\n${r.separated ? "excludes zero" : "includes zero — not separated"}`;
      hit.addEventListener("mouseenter", e => global.VTB.tip.show(e, txt));
      hit.addEventListener("mousemove", e => global.VTB.tip.move(e));
      hit.addEventListener("mouseleave", () => global.VTB.tip.hide());
      hit.addEventListener("focus", e => global.VTB.tip.show(e, txt));
      hit.addEventListener("blur", () => global.VTB.tip.hide());
    });
    return svg;
  }

  global.VTBChart = { barsCI, groupedCI, contrasts, seriesColor, fmt, pct, el };
})(window);
