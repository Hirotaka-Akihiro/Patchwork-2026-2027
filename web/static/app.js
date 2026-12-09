"use strict";

const $ = (id) => document.getElementById(id);
const state = { samples: [], repo: "shop", built: false, files: [], networks: {} };

/* Address parameter ?preset= (kept for old links) -> example kind in step 3. */
const PRESET_KIND = { broken: "broken", selector: "wrong_name", fix: "fix" };
const FIX_TARGET = { repo: "shop", file: "shop/pricing.py", unit: "apply_discount" };

const ERROR_TEXT = {
  invalid_syntax: "The new code does not compile, so the edit was not written.",
  selector_not_found: "The name sent is not the name of a function or class in this file.",
  ambiguous_selector: "The name sent matches more than one function or class.",
  invalid_path: "The path is outside the repository.",
  invalid_args: "The operation or its arguments are not valid.",
  not_found: "The file does not exist.",
  parse_error: "The file could not be parsed as Python.",
  io_error: "The file could not be read or written.",
};

async function api(path, body) {
  const opts = body === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  };
  const res = await fetch(path, opts);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || `Request failed (${res.status})`);
  return data;
}

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") node.className = v;
    else if (k === "text") node.textContent = v;
    else node.setAttribute(k, v);
  }
  for (const c of children) if (c !== null && c !== undefined) node.append(c);
  return node;
}

function seconds(s) {
  return s < 1 ? `${Math.round(s * 1000)} ms` : `${s.toFixed(2)} s`;
}

function ranLine(target, s, what) {
  $(target).textContent = `${what} live on this machine in ${seconds(s)}.`;
}

async function withBusy(button, fn) {
  // Buttons with a title and a description keep their content; plain buttons say "Running".
  const plain = button.children.length === 0;
  const label = button.textContent;
  button.disabled = true;
  button.setAttribute("aria-busy", "true");
  if (plain) button.textContent = "Running";
  try { await fn(); }
  catch (err) { showError(button, err.message); }
  finally {
    button.disabled = false;
    button.removeAttribute("aria-busy");
    if (plain) button.textContent = label;
    if (button.dataset.kind) showUnit(); // step 3: re-check which examples apply
  }
}

function showError(near, message) {
  const section = near.closest("section");
  let box = section.querySelector(".error");
  if (!box) { box = el("p", { class: "error", role: "alert" }); near.closest(".actions, .tool-row, div").after(box); }
  box.textContent = message;
  setTimeout(() => box.remove(), 8000);
}

/* ---------- navigation ---------- */
function show(view) {
  document.querySelectorAll(".view").forEach((v) => { v.hidden = v.id !== `view-${view}`; });
  document.querySelectorAll(".step").forEach((b) => {
    if (b.dataset.view === view) b.setAttribute("aria-current", "page");
    else b.removeAttribute("aria-current");
  });
  if (view === "runs" && !$("examples").childElementCount) loadRunList();
  if (view === "results" && !$("results-table").childElementCount) loadResults();
  // Steps 2-4 need the graph and the file list from step 1; build it if it is missing.
  if (["find", "edit", "test"].includes(view) && !state.built) build().catch(() => {});
  $("main").focus({ preventScroll: true });
}

function markDone(view) {
  document.querySelector(`.step[data-view="${view}"]`)?.classList.add("done");
}

/* ---------- graph drawing ---------- */
function drawGraph(containerId, graph, ranked = []) {
  const box = $(containerId);
  box.textContent = "";
  if (!graph || !graph.nodes.length || typeof vis === "undefined") {
    box.append(el("p", { class: "empty", text: "No graph to draw." }));
    return;
  }
  const rankOf = new Map(ranked.map((r) => [r.id, r.rank]));
  const shapes = { module: "box", class: "box", function: "ellipse", field: "dot" };
  const nodes = graph.nodes.map((n) => {
    const external = n.file.startsWith("<");
    const r = rankOf.get(n.id);
    const short = n.id.includes("#") ? n.id.split("#").pop() : n.id.split("/").pop();
    return {
      id: n.id,
      label: r ? `${r}. ${short}` : short,
      title: `${n.id}\n${n.kind}, ${n.file}:${n.start}-${n.end}`,
      shape: shapes[n.kind] || "ellipse",
      shapeProperties: { borderDashes: external ? [4, 3] : false, borderRadius: n.kind === "class" ? 8 : 2 },
      color: r
        ? { background: "#2c5bd0", border: "#1d3f99", highlight: { background: "#2249ab", border: "#13233b" } }
        : external
          ? { background: "#eef1f4", border: "#9aa7b4" }
          : n.kind === "module"
            ? { background: "#dfe6ee", border: "#4a5a6c" }
            : { background: "#ffffff", border: "#2c5bd0" },
      font: { color: r ? "#ffffff" : external ? "#6b7886" : "#13233b", face: "Segoe UI", size: 15 },
      borderWidth: r ? 2 : 1.5,
    };
  });
  const edges = graph.edges.map((e) => ({
    from: e.from, to: e.to,
    arrows: e.kind === "contains" ? "" : "to",
    dashes: e.kind === "imports" ? [6, 4] : false,
    width: e.kind === "inherits" ? 3 : e.kind === "calls" ? 1.6 : 1,
    color: { color: e.kind === "calls" ? "#13233b" : "#b3bfcc" },
    title: e.resolution ? `${e.kind} (${e.resolution})` : e.kind,
  }));
  const network = new vis.Network(box, { nodes, edges }, {
    physics: {
      solver: "forceAtlas2Based",
      stabilization: { iterations: 300, fit: true },
      forceAtlas2Based: { springLength: 40, gravitationalConstant: -35, centralGravity: 0.03, avoidOverlap: 0.4 },
    },
    nodes: { scaling: { label: { drawThreshold: 0 } } },
    interaction: { hover: true, tooltipDelay: 120, navigationButtons: false },
    layout: { randomSeed: 7 },
  });
  network.once("stabilizationIterationsDone", () => {
    network.setOptions({ physics: false });
    network.fit({ animation: false });
  });
  network.on("click", (params) => {
    if (params.nodes.length) { $("trav-entity").value = params.nodes[0]; }
  });
  state.networks[containerId] = network;
}

/* ---------- 1. build ---------- */
async function build() {
  const data = await api("/api/build", { repository: state.repo });
  state.built = true;
  state.files = data.files;
  $("build-out").hidden = false;
  ranLine("build-ran", data.seconds, "M1 built this graph");
  const figures = $("build-figures");
  figures.textContent = "";
  for (const [value, label] of [
    [data.files_read, "files read"], [data.nodes.toLocaleString(), "nodes"],
    [data.links.toLocaleString(), "links"], [seconds(data.seconds), "build time"],
  ]) figures.append(el("div", {}, el("dt", { text: label }), el("dd", { text: String(value) })));

  const table = $("build-kinds");
  table.textContent = "";
  table.append(el("tr", {}, el("th", { text: "Item" }), el("th", { text: "Count" })));
  const rows = [
    ...Object.entries(data.node_counts).map(([k, v]) => [`${k} nodes`, v]),
    ...Object.entries(data.edge_counts).map(([k, v]) => [`${k} links`, v]),
    ...Object.entries(data.resolution).map(([k, v]) => [`calls ${k}`, v]),
  ];
  for (const [k, v] of rows) table.append(el("tr", {}, el("td", { text: k }), el("td", { text: String(v) })));
  $("build-hash").textContent = `Graph fingerprint (SHA-256): ${data.sha256.slice(0, 16)}. Building the same code again gives the same fingerprint.`;
  $("build-skipped").textContent = data.files_skipped.length
    ? `Skipped ${data.files_skipped.length} file(s): ${data.files_skipped.map((s) => `${s.path} (${s.reason})`).join("; ")}`
    : "No file had to be skipped.";
  if (data.graph) drawGraph("build-graph", data.graph);
  await fillFiles();
  markDone("build");
  refreshStatus();
}

/* ---------- 2. find ---------- */
async function rankCode() {
  const data = await api("/api/rank", { issue: $("issue").value, top_k: Number($("topk").value) });
  $("rank-out").hidden = false;
  ranLine("rank-ran", data.seconds, `M2 ranked ${data.results.length} items`);
  const list = $("ranked");
  list.textContent = "";
  for (const r of data.results) {
    const item = el("li", { tabindex: "0" },
      el("span", { class: "r", text: String(r.rank) }),
      el("span", { class: "name", text: r.id.split("#").pop() },
        el("span", { class: "where", text: `${r.kind} in ${r.file}, lines ${r.start}-${r.end}` })),
      el("span", { class: "score", text: r.score.toFixed(4) }));
    const pick = () => {
      list.querySelectorAll("li").forEach((li) => li.classList.remove("selected"));
      item.classList.add("selected");
      $("trav-entity").value = r.id;
      state.networks["rank-graph"]?.selectNodes([r.id]);
    };
    item.addEventListener("click", pick);
    item.addEventListener("keydown", (e) => { if (e.key === "Enter") pick(); });
    list.append(item);
  }
  const words = data.unmatched_words.length ? `Words with no match in the code: ${data.unmatched_words.join(", ")}.` : "";
  $("rank-words").textContent = `${data.seed_count} starting points found in the code. ${words}`;
  drawGraph("rank-graph", data.graph, data.results);
  if (data.results[0]) $("trav-entity").value = data.results[0].id;
  markDone("find");
}

async function runTool(path, body, label) {
  const data = await api(path, body);
  const out = $("tool-out");
  out.hidden = false;
  out.textContent = data.output;
  ranLine("tool-ran", data.seconds, label);
}

/* ---------- 3. edit ---------- */
function fillFiles() {
  const select = $("file");
  select.textContent = "";
  for (const f of state.files) select.append(el("option", { value: f, text: f }));
  if (state.files.includes(FIX_TARGET.file)) select.value = FIX_TARGET.file;
  return loadUnits();
}

async function loadUnits(keep) {
  const data = await api("/api/units", { path: $("file").value });
  state.units = data.units;
  const select = $("unit");
  select.textContent = "";
  for (const u of data.units) select.append(el("option", { value: u.name, text: `${u.name} (${u.kind}, lines ${u.start}-${u.end})` }));
  const wanted = keep || (data.units.some((u) => u.name === FIX_TARGET.unit) ? FIX_TARGET.unit : "");
  if (wanted && data.units.some((u) => u.name === wanted)) select.value = wanted;
  showUnit();
}

function showUnit() {
  const u = (state.units || []).find((x) => x.name === $("unit").value);
  const view = $("unit-code");
  view.textContent = "";
  if (!u) { view.textContent = "This file has no function or class to edit."; }
  else {
    u.source.split("\n").forEach((line, i) => {
      view.append(el("span", { class: "ln", text: `${String(u.start + i).padStart(4)}  ` }), `${line}\n`);
    });
  }
  const fixable = state.repo === FIX_TARGET.repo && $("file").value === FIX_TARGET.file && u && u.name === FIX_TARGET.unit;
  $("try-fix").disabled = !fixable;
  $("fix-note").textContent = fixable
    ? "Subtract the discount instead of multiplying by it."
    : "Available for apply_discount in the demo shop, where the bug is.";
  document.querySelectorAll("[data-kind]").forEach((b) => { if (b.dataset.kind !== "fix") b.disabled = !u; });
}

function renderDiff(target, text) {
  target.textContent = "";
  for (const line of text.split("\n")) {
    const cls = line.startsWith("@@") ? "hunk" : line.startsWith("+") && !line.startsWith("+++") ? "add"
      : line.startsWith("-") && !line.startsWith("---") ? "del" : "";
    target.append(el("span", { class: cls, text: `${line}\n` }));
  }
}

async function tryEdit(kind) {
  if (!state.units) await fillFiles();
  if (kind === "fix") { $("file").value = FIX_TARGET.file; await loadUnits(FIX_TARGET.unit); }
  const unit = $("unit").value;
  const data = await api("/api/edit-example", { path: $("file").value, unit, kind });
  $("edit-out").hidden = false;
  const box = $("verdict");
  box.textContent = "";
  box.className = `verdict ${data.applied ? "ok" : "bad"}`;
  box.append(el("h3", { text: data.applied ? "Edit applied" : "Edit rejected" }));
  if (!data.applied) box.append(el("p", { text: ERROR_TEXT[data.error_kind] || "The edit did not pass the checks." }));
  box.append(el("p", {}, el("code", { text: data.output.split("\n").slice(0, 6).join("\n") })));
  box.append(el("p", {
    text: data.applied
      ? `The file was rewritten after the compile check passed (${seconds(data.seconds)}). Compiling does not prove the fix is right: step 4 runs the tests.`
      : data.file_unchanged ? `The file on disk is byte-for-byte unchanged (${seconds(data.seconds)}).` : "",
  }));
  if (data.applied && state.repo === "shop") {
    const go = el("button", { class: "primary", text: "Check it with the tests (step 4)" });
    go.addEventListener("click", () => { show("test"); withBusy($("btn-test"), runTests); });
    box.append(el("p", {}, go));
  }
  $("sent").textContent = `Function name: ${data.sent.selector}\n\nNew code:\n${data.sent.code}`;
  $("sent-box").open = !data.applied;
  const diff = $("edit-diff");
  diff.hidden = !data.diff;
  if (data.diff) renderDiff(diff, data.diff);
  if (data.applied) { markDone("edit"); await loadUnits(unit); }
  $("edit-out").scrollIntoView({ behavior: "smooth", block: "start" });
}

async function resetFiles() {
  await api("/api/reset", {});
  $("edit-out").hidden = true;
  document.querySelector('.step[data-view="edit"]').classList.remove("done");
  if (state.units) await loadUnits($("unit").value);
}

/* ---------- 4. test ---------- */
async function runTests() {
  const data = await api("/api/test", {});
  $("test-out").hidden = false;
  ranLine("test-ran", data.seconds, `The sandbox (${data.image}) ran`);
  const box = $("test-verdict");
  box.textContent = "";
  if (data.status === "unavailable") {
    box.className = "verdict warn";
    box.append(el("h3", { text: "Docker is not running" }),
      el("p", { text: "The sandbox refuses to run tests outside Docker. Start Docker Desktop and run the tests again." }),
      el("p", {}, el("code", { text: data.summary })));
  } else {
    const passed = data.status === "passed";
    box.className = `verdict ${passed ? "ok" : "bad"}`;
    box.append(el("h3", { text: `${data.passed} passed, ${data.failed} failed` }),
      el("p", { text: passed ? "All tests pass." : data.summary || `Status: ${data.status}` }));
    if (passed) markDone("test");
  }
  const log = $("test-log");
  log.hidden = !data.output;
  log.textContent = data.output;
}

/* ---------- recorded runs ---------- */
async function loadRunList() {
  const data = await api("/api/runs");
  const ex = $("examples");
  for (const r of data.examples) {
    const b = el("button", {}, el("strong", { text: r.note }), el("span", { text: `${r.task}, ${r.label}, seed ${r.seed}` }));
    b.addEventListener("click", () => {
      $("run-task").value = r.task; $("run-conf").value = r.configuration; $("run-seed").value = r.seed;
      withBusy($("btn-run"), showRun);
    });
    ex.append(b);
  }
  for (const t of data.tasks) $("run-task").append(el("option", { value: t, text: t }));
  for (const c of data.configurations) $("run-conf").append(el("option", { value: c.key, text: c.label }));
  for (const s of data.seeds) $("run-seed").append(el("option", { value: s, text: s }));
}

const PATCHWORK_TOOLS = new Set(["search_entity", "traverse_graph", "readCode", "editCode"]);

function annotationTone(phase, exitStatus) {
  if (phase === "M3 Compile Gate") return "reject";
  if (phase === "M3 Selector Defect") return "amber";
  if (phase === "Verification") return "accept";
  if (phase === "Termination") return exitStatus === "Submitted" ? "accept" : "amber";
  return "cobalt";
}

async function showRun() {
  const data = await api("/api/run", { task: $("run-task").value, configuration: $("run-conf").value, seed: $("run-seed").value });
  $("run-out").hidden = false;
  const fig = $("run-figures");
  fig.textContent = "";
  const figures = [
    [data.resolved ? "Resolved" : "Not resolved", `${data.configuration}, seed ${data.seed}`],
    [`${data.target_tests[0]}/${data.target_tests[1]}`, "target tests passed"],
    [`${data.existing_tests[0]}/${data.existing_tests[1]}`, "existing tests still pass"],
    [String(data.steps_taken), data.exit_status === "Submitted" ? "steps, then submitted" : "steps, stopped at the limit"],
    [`${data.minutes} min`, "run time"],
  ];
  if (typeof data.tokens === "number") figures.push([data.tokens.toLocaleString(), "tokens used"]);
  for (const [value, label] of figures) fig.append(el("div", {}, el("dt", { text: label }), el("dd", { text: value })));

  $("run-out").querySelector(".run-annotation")?.remove();
  const ann = data.annotation;
  if (ann) {
    const summaryPills = Object.entries(ann.tool_summary || {}).map(([name, count]) =>
      el("span", { class: `tool-count${PATCHWORK_TOOLS.has(name) ? " patchwork" : ""}`, text: `${name}: ${count}` }));
    const box = el("div", { class: "run-annotation" },
      el("p", { class: "run-annotation-head", text: ann.headline || "" }),
      el("p", { class: "run-annotation-note", text: ann.final1_takeaway || "" }),
      summaryPills.length ? el("div", { class: "run-annotation-tools" }, ...summaryPills) : null);
    fig.after(box);
  }

  $("run-issue").textContent = data.issue;
  renderDiff($("run-patch"), data.patch || "(no patch)");
  const list = $("run-steps");
  list.textContent = "";
  data.steps.forEach((s, i) => {
    const stepNum = s.step || (i + 1);
    const stepAnn = ann?.key_steps?.[String(stepNum)];
    const stepHeader = el("div", { class: "stepno" }, `Step ${stepNum}`);
    let liAttrs = {};
    if (stepAnn) {
      const tone = annotationTone(stepAnn.phase, data.exit_status);
      stepHeader.append(el("span", { class: `phase-badge phase-${tone}`, text: stepAnn.badge || stepAnn.phase }));
      liAttrs = { class: `annotated tone-${tone}` };
    }
    const li = el("li", liAttrs, stepHeader);
    if (stepAnn?.note) li.append(el("p", { class: "step-note", text: stepAnn.note }));
    if (s.text) li.append(el("p", { class: "thought", text: s.text }));
    for (const c of s.calls) {
      const args = Object.entries(c.args).map(([k, v]) => `${k}: ${typeof v === "string" ? v : JSON.stringify(v)}`).join("\n");
      const details = el("details", {}, el("summary", { text: "Output received" }), el("pre", { class: "tool-output", text: c.output || "(empty)" }));
      li.append(el("div", { class: "call" },
        el("span", { class: `tool${PATCHWORK_TOOLS.has(c.tool) ? " patchwork" : ""}`, text: c.tool }),
        el("div", { class: "args", text: args }), details));
    }
    list.append(li);
  });
}

/* ---------- results ---------- */
async function loadResults() {
  const data = await api("/api/results");
  $("results-lede").textContent = `${data.runs} runs: ${data.tasks} recent SWE-rebench tasks, four tool configurations, three seeds. A task counts as resolved when its target tests pass and its existing tests still pass.`;
  const t = $("results-table");
  t.append(el("tr", {}, ...["Configuration", "Seed 42", "Seed 43", "Seed 44", "Resolved of 84", "Tokens vs. baseline"].map((h) => el("th", { text: h }))));
  for (const c of data.configurations) {
    t.append(el("tr", {}, el("td", { text: c.label }),
      ...["42", "43", "44"].map((s) => el("td", { text: String(c.per_seed[s]) })),
      el("td", { text: `${c.resolved} (${c.rate.toFixed(1)}%)` }),
      el("td", { text: c.token_change ? `+${c.token_change}%` : "-" })));
  }
  drawChart(data.configurations);
  const g = data.factorial.graph_tools_main;
  const e = data.factorial.guarded_editing_main;
  const findings = [
    `Graph tools: +${g.estimate_pp} points on average, but ${g.per_seed["44"].estimate_pp} points in seed 44; with seeds treated as repetitions, p = ${g.seed_level_p}.`,
    `Guarded editing: ${e.estimate_pp} points; no detectable effect.`,
    `${data.editor.outcomes.selector_not_found} of ${data.editor.edit_calls} edit calls named code in the wrong format; these runs did no worse than the same task without the editor.`,
    `${data.termination.exit_status_counts.LimitsExceeded} of ${data.runs} runs reached the 50-step limit.`,
  ];
  for (const f of findings) $("findings").append(el("li", { text: f }));
}

function drawChart(confs) {
  const W = 620, H = 300, padL = 44, padB = 44, padT = 16;
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const y = (v) => padT + (H - padT - padB) * (1 - v / 80);
  const mk = (tag, attrs, text) => {
    const n = document.createElementNS(ns, tag);
    for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
    if (text) n.textContent = text;
    svg.append(n);
    return n;
  };
  for (const v of [0, 20, 40, 60, 80]) {
    mk("line", { x1: padL, x2: W - 8, y1: y(v), y2: y(v), stroke: "#dde3ea" });
    mk("text", { x: padL - 8, y: y(v) + 4, "text-anchor": "end", "font-size": 12, fill: "#4a5a6c" }, `${v}%`);
  }
  const band = (W - padL - 8) / confs.length;
  const marks = { 42: "circle", 43: "rect", 44: "path" };
  confs.forEach((c, i) => {
    const cx = padL + band * i + band / 2;
    mk("rect", { x: cx - 26, width: 52, y: y(c.rate), height: y(0) - y(c.rate), fill: "#c9d6f3", stroke: "#2c5bd0" });
    mk("line", { x1: cx, x2: cx, y1: y(c.interval[0]), y2: y(c.interval[1]), stroke: "#13233b", "stroke-width": 1.5 });
    for (const end of c.interval) mk("line", { x1: cx - 7, x2: cx + 7, y1: y(end), y2: y(end), stroke: "#13233b", "stroke-width": 1.5 });
    Object.entries(c.per_seed).forEach(([seed, n], j) => {
      const v = (100 * n) / 28, px = cx - 16 + j * 16, py = y(v);
      if (marks[seed] === "circle") mk("circle", { cx: px, cy: py, r: 4.5, fill: "#fff", stroke: "#13233b", "stroke-width": 1.5 });
      else if (marks[seed] === "rect") mk("rect", { x: px - 4, y: py - 4, width: 8, height: 8, fill: "#fff", stroke: "#13233b", "stroke-width": 1.5 });
      else mk("path", { d: `M${px} ${py - 5} L${px + 5} ${py + 4} L${px - 5} ${py + 4} Z`, fill: "#fff", stroke: "#13233b", "stroke-width": 1.5 });
    });
    mk("text", { x: cx, y: H - padB + 20, "text-anchor": "middle", "font-size": 13, fill: "#13233b" }, c.label);
  });
  mk("text", { x: padL, y: H - 6, "font-size": 11.5, fill: "#4a5a6c" }, "Bars: all seeds with 95% interval. Markers: circle seed 42, square seed 43, triangle seed 44.");
  $("results-chart").append(svg);
}

/* ---------- status ---------- */
async function refreshStatus() {
  const s = await api("/api/status");
  const g = $("graph-pill");
  g.dataset.state = s.built ? "on" : "off";
  g.textContent = s.built ? `Graph built: ${s.nodes.toLocaleString()} nodes` : "Graph not built";
  const d = $("docker-pill");
  d.dataset.state = s.docker ? "on" : "warn";
  d.textContent = s.docker ? "Docker running" : "Docker not running";
  return s;
}

function selectRepo(key) {
  state.repo = key;
  const sample = state.samples.find((s) => s.key === key);
  $("issue").value = sample ? sample.issue : "";
  $("search-q").value = key === "shop" ? "discount" : "JSONDecodeError";
  $("trav-entity").value = "";
  for (const id of ["build-out", "rank-out", "edit-out", "test-out", "tool-out"]) $(id).hidden = true;
  document.querySelectorAll(".step").forEach((b) => b.classList.remove("done"));
  $("btn-test").disabled = !(sample && sample.has_tests);
  state.built = false;
  state.units = null;
}

async function init() {
  $("main").tabIndex = -1;
  document.querySelectorAll(".step").forEach((b) => b.addEventListener("click", () => show(b.dataset.view)));
  const s = await refreshStatus();
  state.samples = s.samples;
  for (const sample of s.samples) $("repo-select").append(el("option", { value: sample.key, text: sample.label }));
  $("repo-select").addEventListener("change", (e) => { selectRepo(e.target.value); show("build"); });
  selectRepo("shop");

  $("btn-build").addEventListener("click", (e) => withBusy(e.currentTarget, build));
  $("btn-rank").addEventListener("click", (e) => withBusy(e.currentTarget, rankCode));
  $("btn-search").addEventListener("click", (e) => withBusy(e.currentTarget,
    () => runTool("/api/search", { query: $("search-q").value }, "search_entity ran")));
  $("btn-traverse").addEventListener("click", (e) => withBusy(e.currentTarget,
    () => runTool("/api/traverse", { entity: $("trav-entity").value, direction: $("trav-dir").value, hops: Number($("trav-hops").value) }, "traverse_graph ran")));
  $("file").addEventListener("change", () => loadUnits().catch((err) => showError($("unit-code"), err.message)));
  $("unit").addEventListener("change", showUnit);
  document.querySelectorAll("[data-kind]").forEach((b) => b.addEventListener("click", (e) => withBusy(e.currentTarget, () => tryEdit(b.dataset.kind))));
  $("btn-reset").addEventListener("click", (e) => withBusy(e.currentTarget, resetFiles));
  $("btn-test").addEventListener("click", (e) => withBusy(e.currentTarget, runTests));
  $("btn-run").addEventListener("click", (e) => withBusy(e.currentTarget, showRun));
  await openFromAddress();
}

/* Opening the page at /?show=find (or build, edit, test, runs, results) runs that step live
   straight away; &repo=requests and &preset=broken|selector|fix (step 3) are optional. */
async function openFromAddress() {
  const params = new URLSearchParams(location.search);
  const view = params.get("show");
  if (!view) return;
  const repo = params.get("repo");
  if (repo && state.samples.some((s) => s.key === repo)) { $("repo-select").value = repo; selectRepo(repo); }
  if (["build", "find", "edit", "test"].includes(view)) await build();
  show(view);
  if (view === "find") { await rankCode(); await runTool("/api/search", { query: $("search-q").value }, "search_entity ran"); }
  if (view === "edit") { await tryEdit(PRESET_KIND[params.get("preset") || "fix"] || "fix"); window.scrollTo(0, 0); }
  if (view === "test") await runTests();
  if (view === "runs") {
    for (let i = 0; i < 50 && !$("examples").childElementCount; i++) await new Promise((r) => setTimeout(r, 100));
    $("examples").querySelector("button")?.click();
  }
}

init().catch((err) => {
  document.body.prepend(el("p", { class: "error", role: "alert", text: `The demo server is not reachable: ${err.message}` }));
});
