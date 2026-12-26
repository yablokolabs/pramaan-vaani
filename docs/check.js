// Live check: read the visitor's own Form 16 (Part A and Part B) and AIS with Sarvam Document AI,
// then run the same Python checks as the pipeline in the browser (Pyodide). The Sarvam key stays on
// our server; the page only ever talks to it.
(() => {
  const RAW = "https://raw.githubusercontent.com/yablokolabs/pramaan-vaani/main/";
  const PY = ["pramaan_core/__init__.py", "pramaan_core/schema.py", "pramaan_core/mdparse.py", "pramaan_core/rules.py",
    "pramaan_core/tax.py", "pramaan_core/reconcile.py", "vaani/__init__.py", "vaani/sarvam.py", "vaani/decide.py",
    "vaani/doc_reader.py", "vaani/pipeline.py", "vaani/web.py"];
  const PAGES = [["form16_part_a", "Form 16, Part A"], ["form16_part_b", "Form 16, Part B"], ["ais", "AIS (Annual Information Statement)"]];
  const DONE = ["completed", "partially_completed", "failed", "rejected", "error", "cancelled"];
  const $ = (id) => document.getElementById(id);
  const rs = (n) => "Rs " + Number(n).toLocaleString("en-IN");
  let api = null, py = null;

  function say(t) { $("lc-status").textContent = t; }

  async function server() {
    if (api) return api;
    const r = await fetch("demo/api.json", { cache: "no-store" });
    if (!r.ok) throw new Error("The live check is not online yet.");
    api = (await r.json()).url.replace(/\/$/, "");
    return api;
  }

  async function python() {
    if (py) return py;
    say("Loading the checker (first time only, about 10 seconds)…");
    if (!window.loadPyodide) {
      await new Promise((ok, bad) => {
        const s = document.createElement("script");
        s.src = "https://cdn.jsdelivr.net/pyodide/v0.27.2/full/pyodide.js";
        s.onload = ok; s.onerror = () => bad(new Error("Could not load Pyodide."));
        document.head.appendChild(s);
      });
    }
    const p = await window.loadPyodide();
    for (const d of ["pramaan_core", "vaani"]) p.FS.mkdirTree("/app/" + d);
    p.FS.writeFile("/app/sarvamai.py", "class SarvamAI:\n    pass\n");
    await Promise.all(PY.map(async (f) => {
      const r = await fetch(RAW + f);
      if (!r.ok) throw new Error("Could not load " + f);
      p.FS.writeFile("/app/" + f, await r.text());
    }));
    p.runPython("import sys; sys.path.insert(0, '/app'); from vaani import web");
    py = p;
    return p;
  }

  const call = (fn, ...args) => py.globals.get("web")[fn](...args);

  async function start(kind, page, file) {
    const fd = new FormData();
    fd.append("file", file, file.name || page + ".png");
    if (kind === "extract") fd.append("schema", call("schema_json", page));
    const r = await fetch(`${api}/job/${kind}`, { method: "POST", body: fd });
    const b = await r.json().catch(() => ({}));
    if (!r.ok || !b.job_id) throw new Error(b.message || `Could not start reading ${page} (${r.status}).`);
    return b.job_id;
  }

  async function wait(job) {
    for (let i = 0; i < 200; i++) {
      const st = await (await fetch(`${api}/job/${job}/status`)).json().catch(() => ({}));
      const s = String(st.status || "").toLowerCase();
      if (DONE.includes(s)) {
        const res = s.startsWith("completed") || s.startsWith("partially") ? await (await fetch(`${api}/job/${job}/results`)).text() : "{}";
        return [s, res];
      }
      await new Promise((ok) => setTimeout(ok, 3000));
    }
    return ["timeout", "{}"];
  }

  function line(cls, tag, text, more) {
    return `<div class="item ${cls}"><div class="tag">${tag}</div>${text}${more ? `<div class="small">${more}</div>` : ""}</div>`;
  }

  function show(out) {
    const items = [];
    for (const [page, label] of PAGES) {
      for (const g of out.decided[page].guard) items.push(line("warn", "Look at this page", `${label}: ${g}.`));
    }
    for (const i of out.issues) {
      const tag = i.status === "finding" ? "Fix before filing" : "Check by eye";
      const cls = i.status === "finding" ? "fix" : "check";
      if (i.type === "tds_mismatch") items.push(line(cls, tag, `${i.quarter}: Form 16 shows ${rs(i.form16_tds)} of tax deducted, AIS shows ${rs(i.ais_tds)}.`, i.advice));
      else if (i.type === "tds_unreadable") items.push(line("check", "Check by eye", `${i.quarter}: the tax deducted could not be read on one of the documents.`));
      else if (i.type === "pan_mismatch") items.push(line(cls, tag, "The PAN on Form 16 and the PAN on AIS are different."));
      else if (i.type === "undeclared_income") items.push(line(cls, tag, `AIS shows ${rs(i.ais_amount)} of savings interest (SFT-016) that Form 16 does not include.`, i.advice));
    }
    for (const n of out.form16_issues || []) items.push(line("fix", "Form 16 does not add up", n.replace(/_/g, " ")));
    for (const [page, label] of PAGES) for (const n of out.decided[page].doc_issues || []) items.push(line("fix", "Document error", `${label}: ${n.replace(/_/g, " ")}`));
    if (!items.length) items.push(line("ok", "All clear", "Form 16 and AIS agree on every figure that could be read with confidence."));
    const counts = PAGES.map(([page, label]) => {
      const st = Object.values(out.decided[page].decisions).map((d) => d.status);
      const c = (s) => st.filter((x) => x === s).length;
      return `${label}: ${c("accept")} used, ${c("review")} need a person, ${c("abstain")} not read`;
    });
    $("lc-result").innerHTML = items.join("") + `<div class="stats">${counts.map((c) => `<span>${c}</span>`).join("")}</div>`;
  }

  async function run() {
    const files = PAGES.map(([p]) => $("lc-" + p).files[0]);
    if (files.some((f) => !f)) { say("Choose all three pages first, or press Use a sample pack."); return; }
    $("lc-go").disabled = true; $("lc-result").innerHTML = "";
    try {
      await server(); await python();
      say("Sending the pages to Sarvam Document AI (two reads per page)…");
      const jobs = await Promise.all(PAGES.map(async ([p], i) => [p, await start("extract", p, files[i]), await start("parse", p, files[i])]));
      say("Document AI is reading the pages. This usually takes under a minute…");
      const readings = {};
      await Promise.all(jobs.map(async ([p, ej, pj]) => {
        const [[es, eres], [ps, pres]] = await Promise.all([wait(ej), wait(pj)]);
        readings[p] = JSON.parse(call("reading_json", p, es, eres, ps, pres));
      }));
      say("Checking the figures, and asking Sarvam Prism about anything unclear…");
      const rj = JSON.stringify(readings);
      const asked = JSON.parse(call("prism_questions", rj));
      const answers = {};
      await Promise.all(Object.entries(asked).map(async ([page, q]) => {
        const r = await fetch(`${api}/decide`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ state: q.state, questions: q.questions }) });
        if (r.ok) answers[page] = await r.json();
      }));
      show(JSON.parse(call("finish", rj, JSON.stringify(answers))));
      say("Done. Nothing you uploaded is stored by us.");
    } catch (e) {
      say(e.message || String(e));
    } finally {
      $("lc-go").disabled = false;
    }
  }

  async function sample() {
    say("Loading sample pack 000 (synthetic documents)…");
    for (const [p] of PAGES) {
      const blob = await (await fetch(`${RAW}data/samples/pack_000/${p}.png`)).blob();
      const dt = new DataTransfer();
      dt.items.add(new File([blob], `${p}.png`, { type: "image/png" }));
      $("lc-" + p).files = dt.files;
    }
    say("Sample pack loaded. Press Check my documents.");
  }

  window.addEventListener("DOMContentLoaded", () => {
    $("lc-go").addEventListener("click", run);
    $("lc-sample").addEventListener("click", sample);
    fetch("demo/api.json", { cache: "no-store" }).then((r) => r.ok ? r.json() : null).then(async (j) => {
      if (!j) { say("The live check is being set up."); return; }
      const h = await fetch(j.url.replace(/\/$/, "") + "/health").then((r) => r.json()).catch(() => null);
      if (h && h.ok) say(`Ready. ${h.checks_left_today} free checks left today.`);
    });
  });
})();
