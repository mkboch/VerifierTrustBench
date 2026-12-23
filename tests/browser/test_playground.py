#!/usr/bin/env python3
"""End-to-end browser tests for the VerifierTrustBench playground.

Serves docs/ over HTTP (file:// would not allow fetch) and drives headless
Chromium through every section and every interactive control, on desktop and
mobile viewports. Fails on any console error, any failed network request, any
unrendered section and any accessibility violation it checks for.

    python3 tests/browser/test_playground.py [--screenshots DIR]
"""
from __future__ import annotations
import argparse, http.server, json, pathlib, re, socket, sys, threading, functools

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
DOCS = ROOT / "docs"
SECTIONS = ["overview", "benchmark", "methods", "verifiers", "interface",
            "reasoning", "judges", "independence", "robustness", "verify",
            "repro", "claims"]


def serve(directory):
    handler = functools.partial(http.server.SimpleHTTPRequestHandler,
                                directory=str(directory))
    class Quiet(handler.func):  # type: ignore[attr-defined]
        def log_message(self, *a): pass
    h = functools.partial(Quiet, directory=str(directory))
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{port}/"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--screenshots")
    a = ap.parse_args()
    shots = pathlib.Path(a.screenshots) if a.screenshots else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)

    from playwright.sync_api import sync_playwright
    srv, base = serve(DOCS)
    fails, checks = [], 0

    def ck(name, cond, detail=""):
        nonlocal checks
        checks += 1
        if not cond:
            fails.append(f"{name}: {detail}")

    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            for vp_name, vp in (("desktop", {"width": 1440, "height": 950}),
                                ("mobile", {"width": 390, "height": 844})):
                ctx = browser.new_context(viewport=vp,
                                          device_scale_factor=2 if shots else 1)
                page = ctx.new_page()
                errors, failed_req = [], []
                page.on("console", lambda m: errors.append(m.text)
                        if m.type == "error" else None)
                page.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
                page.on("requestfailed", lambda r: failed_req.append(
                    f"{r.url} {r.failure}"))
                # A 404 is NOT a "requestfailed": the request succeeded and the
                # server said no. Without this, a missing file only shows up as
                # a console error, which is easy to read past.
                http_errors = []
                page.on("response", lambda r: http_errors.append(
                    f"HTTP {r.status} {r.url}") if r.status >= 400 else None)

                page.goto(base, wait_until="networkidle")
                ck(f"[{vp_name}] data loaded",
                   page.locator("#status").count() == 0,
                   page.locator("#status").inner_text() if page.locator("#status").count() else "")
                ck(f"[{vp_name}] nav built",
                   page.locator("#nav button").count() == len(SECTIONS),
                   f"{page.locator('#nav button').count()} buttons")

                for sid in SECTIONS:
                    page.click(f"#nav-{sid}")
                    page.wait_for_timeout(260)
                    sec = page.locator(f"#sec-{sid}")
                    ck(f"[{vp_name}] {sid} visible", sec.is_visible())
                    ck(f"[{vp_name}] {sid} has an h1",
                       sec.locator("h1").count() >= 1)
                    ck(f"[{vp_name}] {sid} rendered content",
                       len(sec.inner_text().strip()) > 200,
                       f"{len(sec.inner_text().strip())} chars")
                    ck(f"[{vp_name}] {sid} no render error",
                       sec.locator(".err").count() == 0,
                       sec.locator(".err").inner_text() if sec.locator(".err").count() else "")
                    # Rendering defects that no count-based assertion catches:
                    # a nested object stringified into a cell, a raw float with
                    # 17 digits, or an undefined leaking into the page.
                    txt = sec.inner_text()
                    ck(f"[{vp_name}] {sid} renders no stringified object",
                       "[object Object]" not in txt)
                    cells = page.eval_on_selector_all(
                        f"#sec-{sid} td, #sec-{sid} dd, #sec-{sid} .tile .v, "
                        f"#sec-{sid} .tile .n",
                        "els => els.map(e => e.textContent.trim())")
                    junk = [c for c in cells
                            if c in ("undefined", "NaN", "[object Object]",
                                     "null", "Infinity")]
                    ck(f"[{vp_name}] {sid} renders no placeholder value",
                       not junk, str(junk[:3]))
                    # A CI printed as "-11.93--0.75" is unparseable; bounds
                    # must be bracketed and comma separated.
                    ambiguous = re.findall(r"-\d+(?:\.\d+)?[–-]-\d", txt)
                    ck(f"[{vp_name}] {sid} prints no ambiguous interval",
                       not ambiguous, str(ambiguous[:3]))
                    # A table row whose cells are mostly empty is a rendering
                    # failure, not a design choice: the published checksum
                    # column once rendered blank and every count-based
                    # assertion still passed.
                    empties = page.evaluate(
                        """(sid) => {
                          const out = [];
                          document.querySelectorAll('#sec-'+sid+' table tbody tr')
                            .forEach(tr => {
                              const cells = Array.from(tr.children)
                                .map(td => td.textContent.trim());
                              if (cells.length > 1 &&
                                  cells.slice(1).every(c => c === ''))
                                out.push(cells[0]);
                            });
                          return out;
                        }""", sid)
                    ck(f"[{vp_name}] {sid} has no all-empty table row",
                       not empties, str(empties[:3]))
                    long_floats = re.findall(r"\d\.\d{8,}", txt)
                    ck(f"[{vp_name}] {sid} shows no unformatted float",
                       not long_floats, str(long_floats[:3]))

                    # no horizontal overflow of the document
                    ow = page.evaluate(
                        "() => document.documentElement.scrollWidth - "
                        "document.documentElement.clientWidth")
                    ck(f"[{vp_name}] {sid} no horizontal overflow", ow <= 1, f"{ow}px")
                    if shots:
                        page.screenshot(path=str(shots / f"{vp_name}-{sid}.png"),
                                        full_page=True)

                # ---- interactive controls ----
                page.click("#nav-verifiers"); page.wait_for_timeout(200)
                for metric in ("false_alarm_E1", "youden_j", "balanced_accuracy",
                               "detection_E0"):
                    page.select_option("#vmetric", metric)
                    page.wait_for_timeout(180)
                    ck(f"[{vp_name}] verifiers metric {metric} redraws",
                       page.locator("#sec-verifiers svg.chart").count() >= 1)
                for s in ("name", "metric"):
                    page.select_option("#vsort", s); page.wait_for_timeout(150)
                ck(f"[{vp_name}] verifier CI whiskers drawn",
                   page.locator("#sec-verifiers svg.chart .ci").count() > 0)

                page.click("#nav-judges"); page.wait_for_timeout(250)
                boxes = page.locator("#sec-judges input[type=checkbox]")
                ck(f"[{vp_name}] judge filters present", boxes.count() == 5,
                   f"{boxes.count()}")
                boxes.nth(0).uncheck(); page.wait_for_timeout(200)
                ck(f"[{vp_name}] judge filter redraws",
                   page.locator("#sec-judges svg.chart").count() >= 1)
                for i in range(boxes.count()):
                    boxes.nth(i).uncheck()
                page.wait_for_timeout(200)
                ck(f"[{vp_name}] zero judges selected handled",
                   "Select at least one judge" in page.locator("#sec-judges").inner_text())
                for i in range(boxes.count()):
                    boxes.nth(i).check()
                page.wait_for_timeout(200)

                page.click("#nav-claims"); page.wait_for_timeout(200)
                for st in ("withdrawn", "established", "limitation", ""):
                    page.select_option("#cstat", st); page.wait_for_timeout(150)
                ck(f"[{vp_name}] claim filter works",
                   page.locator("#sec-claims .card").count() > 0)


                # ---- methodology: the formula registry ----
                page.click("#nav-methods"); page.wait_for_timeout(250)
                mt = page.locator("#sec-methods")
                ck(f"[{vp_name}] formula entries rendered",
                   mt.locator(".formula").count() >= 10,
                   f"{mt.locator('.formula').count()}")
                ck(f"[{vp_name}] every formula carries a provenance level",
                   mt.locator(".formula .prov").count()
                   == mt.locator(".formula").count())
                f0 = mt.locator(".formula").first
                f0.locator("summary").click(); page.wait_for_timeout(150)
                ck(f"[{vp_name}] formula shows numerator and denominator",
                   "Numerator" in f0.inner_text() and "Denominator" in f0.inner_text())
                ck(f"[{vp_name}] model registry table present",
                   "checkpoint" in mt.inner_text().lower()
                   or "Checkpoint" in mt.inner_text())

                # ---- reasoning experiment ----
                page.click("#nav-reasoning"); page.wait_for_timeout(250)
                rs = page.locator("#sec-reasoning")
                ck(f"[{vp_name}] reasoning reports the null",
                   "INCONCLUSIVE" in rs.inner_text().upper())
                ck(f"[{vp_name}] reasoning draws the DiD contrasts",
                   rs.locator("svg.chart").count() >= 1)

                # ---- robustness: the sensitivity grid ----
                page.click("#nav-robustness"); page.wait_for_timeout(250)
                rb = page.locator("#sec-robustness")
                ck(f"[{vp_name}] ranking grid rendered",
                   rb.locator("table").count() >= 2,
                   f"{rb.locator('table').count()}")
                for us in ("rankings_common_valid_only", "rankings_all_valid"):
                    page.select_option("#rset", us); page.wait_for_timeout(200)
                    ck(f"[{vp_name}] unit set {us} redraws",
                       rb.locator("table").count() >= 1)
                ck(f"[{vp_name}] D4 is flagged exploratory",
                   "exploratory" in rb.inner_text().lower())

                # ---- verify: real recomputation in the browser ----
                page.click("#nav-verify"); page.wait_for_timeout(250)
                vf = page.locator("#sec-verify")
                ck(f"[{vp_name}] abstention policy explorer rendered",
                   vf.locator("svg.chart").count() >= 1)
                for pol in ("count_as_false", "count_as_true", "exclude"):
                    page.select_option("#apol", pol)
                    page.wait_for_timeout(900)
                    ck(f"[{vp_name}] policy {pol} recomputes",
                       vf.locator("svg.chart").count() >= 1)
                ck(f"[{vp_name}] exclude policy matches the published layer",
                   "Matches the published layer exactly" in vf.inner_text(),
                   vf.inner_text()[:200])
                # The headline check. EVERY model must recompute to an exact
                # match: checking only the default would leave four of the five
                # published figures unverified in the live page, and a tampered
                # value in one of them would sail through.
                model_keys = page.eval_on_selector_all(
                    "#vmodel option", "els => els.map(e => e.value)")
                ck(f"[{vp_name}] every verifier is offered for recomputation",
                   len(model_keys) == 5, str(model_keys))
                for mk in model_keys:
                    page.select_option("#vmodel", mk)
                    page.click("#sec-verify button:has-text('Recompute in my browser')")
                    page.wait_for_function(
                        "() => { const t = document.getElementById('verify-out')"
                        ".innerText; return t.includes('match') "
                        "|| t.includes('DIFFER'); }", timeout=30000)
                    out = page.locator("#verify-out").inner_text()
                    ck(f"[{vp_name}] {mk} recomputes exactly",
                       "Every value matches exactly" in out, out[:300])
                    ck(f"[{vp_name}] {mk} shows no DIFFERS row",
                       "DIFFERS" not in out)
                    ck(f"[{vp_name}] {mk} reports its denominators",
                       "Counts used" in out, out[-200:])
                ck(f"[{vp_name}] calibration comparator is 0.444 not 0.25",
                   "0.444" in vf.inner_text())
                # The preserved earlier tool must be reachable and must load.
                ck(f"[{vp_name}] the earlier tool is linked, not orphaned",
                   vf.locator("a[href='recompute.html']").count() == 1)
                r = page.request.get(base + "recompute.html")
                ck(f"[{vp_name}] recompute.html is served", r.status == 200,
                   str(r.status))

                # ---- no API call may ever leave this page ----
                urls = page.evaluate(
                    "() => performance.getEntriesByType('resource').map(r => r.name)")
                bad = [u for u in urls if "api.anthropic.com" in u
                       or "api.openai.com" in u
                       or (u.startswith("http") and "127.0.0.1" not in u
                           and "localhost" not in u)]
                ck(f"[{vp_name}] no third-party or API request", not bad, str(bad[:3]))
                ck(f"[{vp_name}] no key input field on the page",
                   page.locator("input[type=password]").count() == 0
                   and page.locator("input[name*='key' i]").count() == 0)

                # ---- three reproduction levels ----
                page.click("#nav-repro"); page.wait_for_timeout(250)
                rp = page.locator("#sec-repro")
                ck(f"[{vp_name}] three levels rendered",
                   rp.locator(".level").count() == 3,
                   f"{rp.locator('.level').count()}")
                ck(f"[{vp_name}] level 3 says the keys are the reader's",
                   "your own API" in rp.inner_text()
                   or "your account" in rp.inner_text())

                # table views
                page.click("#nav-verifiers"); page.wait_for_timeout(200)
                det = page.locator("#sec-verifiers details").first
                if det.count():
                    det.locator("summary").click(); page.wait_for_timeout(120)
                    ck(f"[{vp_name}] table view opens",
                       det.locator("table").is_visible())

                # downloads
                page.click("#nav-benchmark"); page.wait_for_timeout(200)
                with page.expect_download(timeout=6000) as dl:
                    page.locator("#sec-benchmark button:has-text('Download CSV')").first.click()
                d = dl.value
                ck(f"[{vp_name}] CSV download fires", d.suggested_filename.endswith(".csv"),
                   d.suggested_filename)

                ck(f"[{vp_name}] no 4xx or 5xx response", not http_errors,
                   "; ".join(http_errors[:3]))

                # theme toggle
                page.click("#theme"); page.wait_for_timeout(120)
                t1 = page.evaluate("() => document.documentElement.dataset.theme || ''")
                page.click("#theme"); page.wait_for_timeout(120)
                t2 = page.evaluate("() => document.documentElement.dataset.theme || ''")
                ck(f"[{vp_name}] theme toggle changes state", t1 != t2, f"{t1!r} vs {t2!r}")

                # deep link + back/forward
                page.goto(base + "#judges", wait_until="networkidle")
                page.wait_for_timeout(250)
                ck(f"[{vp_name}] deep link opens section",
                   page.locator("#sec-judges").is_visible())

                # ---- accessibility ----
                page.goto(base, wait_until="networkidle"); page.wait_for_timeout(200)
                ck(f"[{vp_name}] html lang set",
                   page.evaluate("() => document.documentElement.lang") == "en")
                ck(f"[{vp_name}] skip link present",
                   page.locator("a.skip").count() == 1)
                ck(f"[{vp_name}] single h1 per visible section",
                   page.locator("section:not([hidden]) h1").count() == 1)
                imgless = page.evaluate(
                    "() => [...document.querySelectorAll('svg.chart')]"
                    ".filter(s => !s.getAttribute('aria-label')).length")
                ck(f"[{vp_name}] every chart has an aria-label", imgless == 0, str(imgless))
                noname = page.evaluate(
                    "() => [...document.querySelectorAll('select')]"
                    ".filter(s => !s.getAttribute('aria-label') && "
                    "!document.querySelector(`label[for='${s.id}']`)).length")
                ck(f"[{vp_name}] every select is labelled", noname == 0, str(noname))

                # ---- links ----
                hrefs = page.evaluate(
                    "() => [...document.querySelectorAll('a[href]')]"
                    ".map(a => a.getAttribute('href'))")
                for href in hrefs:
                    if href.startswith("#") or href.startswith("http") or href == "data:,":
                        continue
                    ck(f"[{vp_name}] local link exists: {href}",
                       (DOCS / href).exists(), "missing")

                ck(f"[{vp_name}] no console errors", not errors, "; ".join(errors[:4]))
                ck(f"[{vp_name}] no failed requests", not failed_req,
                   "; ".join(failed_req[:3]))
                ctx.close()

            # ---- malformed / missing data handling ----
            ctx = browser.new_context(viewport={"width": 1200, "height": 800})
            page = ctx.new_page()
            page.route("**/data/v2/judges.json",
                       lambda r: r.fulfill(status=404, body="nope"))
            page.goto(base, wait_until="networkidle"); page.wait_for_timeout(400)
            txt = page.locator("#status").inner_text() if page.locator("#status").count() else ""
            ck("missing data shows an explicit error",
               "Could not load" in txt, txt[:120])
            ctx.close()

            ctx = browser.new_context(viewport={"width": 1200, "height": 800})
            page = ctx.new_page()
            page.route("**/data/v2/verifiers.json",
                       lambda r: r.fulfill(status=200, body='{"per_model":{}}',
                                           content_type="application/json"))
            errs2 = []
            page.on("pageerror", lambda e: errs2.append(str(e)))
            page.goto(base + "#verifiers", wait_until="networkidle")
            page.wait_for_timeout(500)
            body = page.locator("#sec-verifiers").inner_text()
            ck("malformed data degrades to a visible message, not a blank page",
               len(body.strip()) > 20 or page.locator(".err").count() > 0,
               body[:80])
            ctx.close()
            browser.close()
    finally:
        srv.shutdown()

    for f in fails:
        print("FAIL", f)
    print(f"browser tests: {checks} checks, {len(fails)} failures")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
