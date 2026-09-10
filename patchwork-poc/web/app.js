/* =========================================================================
   Patchwork POC-Lite — front-end logic (vanilla JS, no framework, no CDN)
   Talks to the stdlib server in app.py. Graceful in-page error if the API
   is unreachable (e.g. opened via file:// without the server).
   ========================================================================= */
(function () {
  "use strict";

  var $ = function (id) { return document.getElementById(id); };
  var esc = function (s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  };

  // Human labels for the three issues (id -> short name).
  var ISSUE_LABELS = {
    "6628": "JSON pickling",
    "3772": "digest 401 guard",
    "1084": "redirect header purge"
  };

  var state = {
    results: null,
    graph: null,
    modes: null,
    issues: [],
    current: null,      // issue object
    running: false,
    lastAgentMode: null
  };

  // ------------------------------------------------------------------ util
  function pill(cls, text) {
    return '<span class="pill ' + cls + '">' + esc(text) + "</span>";
  }

  function mrow(k, v, brand) {
    return '<div class="mrow"><span class="k">' + esc(k) +
      '</span><span class="v' + (brand ? " brand" : "") + '">' + esc(v) +
      "</span></div>";
  }

  function showErr(msg) {
    var b = $("errBanner");
    b.textContent = msg;
    b.classList.add("show");
  }
  function hideErr() { $("errBanner").classList.remove("show"); }

  function setStage(id, cls) {
    var el = $(id);
    el.classList.remove("running", "done");
    if (cls) el.classList.add(cls);
  }

  // ------------------------------------------------------- markdown-lite
  // Renders **bold**, `code`, and ```blocks``` from a plain string.
  function mdLite(src) {
    var s = esc(src);
    // fenced code blocks
    s = s.replace(/```([\s\S]*?)```/g, function (_, code) {
      return "<pre><code>" + code.replace(/^\n/, "") + "</code></pre>";
    });
    // inline code
    s = s.replace(/`([^`]+)`/g, function (_, c) {
      return "<code>" + c + "</code>";
    });
    // bold
    s = s.replace(/\*\*([^*]+)\*\*/g, function (_, b) {
      return "<b>" + b + "</b>";
    });
    return s;
  }

  // ------------------------------------------------------- typewriter
  // Renders markdown-lite progressively at ~600 chars/sec via requestAnimationFrame.
  var typeToken = null;
  function stopType() {
    if (typeToken) { cancelAnimationFrame(typeToken); typeToken = null; }
  }
  function typewrite(el, fullHtml, done) {
    stopType();
    // We type on the raw text, then re-render markdown each frame.
    var raw = fullHtml; // we pass already-rendered html; instead type on text
    // Simpler: type on the plain text and render mdLite each frame.
    var text = el.__plainText || "";
    var i = 0;
    var last = performance.now();
    var RATE = 600; // chars per second
    function frame(now) {
      var dt = (now - last) / 1000;
      last = now;
      i += RATE * dt;
      var n = Math.min(text.length, Math.floor(i));
      el.innerHTML = mdLite(text.slice(0, n)) +
        (n < text.length ? '<span class="cursor"></span>' : "");
      if (n < text.length) {
        typeToken = requestAnimationFrame(frame);
      } else {
        el.innerHTML = mdLite(text);
        typeToken = null;
        if (done) done();
      }
    }
    typeToken = requestAnimationFrame(frame);
  }

  // ------------------------------------------------------- agent badge
  function updateAgentBadge() {
    var badge = $("agentBadge");
    var m = state.modes;
    if (!m) { badge.className = "pill muted"; badge.textContent = "agent: --"; return; }
    if (state.lastAgentMode) {
      var mode = state.lastAgentMode;
      var cls = mode === "live" ? "indigo" : (mode === "cached" ? "emerald" : "amber");
      badge.className = "pill " + cls;
      badge.textContent = "agent: " + mode.toUpperCase();
    } else {
      // before any call: show availability honestly
      var parts = [];
      if (m.modes.live) parts.push("LIVE");
      if (m.modes.cached) parts.push("CACHED");
      if (m.modes.heuristic) parts.push("HEURISTIC");
      var cls = m.modes.live ? "indigo" : (m.modes.cached ? "emerald" : "amber");
      badge.className = "pill " + cls;
      badge.textContent = "agent: " + (parts.join(" / ") || "OFFLINE");
    }
  }

  // ------------------------------------------------------- issue context
  function renderContext(issue) {
    var card = $("issueContext");
    card.hidden = false;
    $("ctxTitle").textContent = issue.title_or_context || "";
    var kws = (issue.keywords || []).map(function (k) {
      return pill("muted", k);
    }).join("");
    $("ctxKeywords").innerHTML = kws || "";

    var gt = issue.ground_truth || {};
    var files = (gt.files || []).join(", ");
    var symbols = (gt.symbols || []).join(", ");
    var quote = (gt.provenance_quotes && gt.provenance_quotes[0]) || null;
    var html =
      '<div class="lbl">Ground truth (verified fix)</div>' +
      "<div>file: <b style='color:var(--ink)'>" + esc(files) + "</b></div>" +
      "<div>symbol: <b style='color:var(--ink)'>" + esc(symbols) + "</b></div>";
    if (quote && quote.quote) {
      html += '<div class="quote">&ldquo;' + esc(quote.quote) +
        '&rdquo; <span class="src">&mdash; ' + esc(quote.file) + ":" +
        esc(quote.line) + "</span></div>";
    }
    $("ctxGroundTruth").innerHTML = html;
  }

  // ------------------------------------------------------- issue pills
  function renderIssuePills() {
    var row = $("issueRow");
    // remove existing pills (keep the run button)
    Array.prototype.slice.call(row.querySelectorAll(".issue-pill"))
      .forEach(function (el) { el.remove(); });
    var btn = $("runBtn");
    state.issues.forEach(function (issue) {
      var b = document.createElement("button");
      b.className = "issue-pill" + (state.current && state.current.id === issue.id ? " active" : "");
      b.innerHTML = '<span class="id">#' + esc(issue.id) + "</span> " +
        esc(ISSUE_LABELS[issue.id] || "");
      b.addEventListener("click", function () { selectIssue(issue); });
      row.insertBefore(b, btn);
    });
  }

  function selectIssue(issue) {
    state.current = issue;
    renderIssuePills();
    renderContext(issue);
    // reset pipeline visuals
    resetPipeline();
  }

  function resetPipeline() {
    ["stageGrep", "stageGraph", "stagePPR", "stageAgent"].forEach(function (id) {
      setStage(id, null);
    });
    $("grepBody").innerHTML = "";
    $("graphBody").innerHTML = "";
    $("pprMeta").innerHTML = "";
    $("pprBars").innerHTML = "";
    $("diagBody").innerHTML =
      '<span class="diag-empty">Press &ldquo;Run pipeline&rdquo; to execute the four stages.</span>';
    $("agentModePill").className = "pill muted";
    $("agentModePill").textContent = "auto";

    // M3/M4 are per-issue mocks — clear them on issue switch so a stale
    // simulation from a different issue doesn't linger on screen.
    ["stageM3", "stageM4"].forEach(function (id) { setStage(id, null); });
    $("m3Body").innerHTML = "";
    $("m4Body").innerHTML = "";
    $("m3Btn").disabled = false;
    $("m4Btn").disabled = false;
    $("m3Btn").textContent = "Simulate structural edit";
    $("m4Btn").textContent = "Simulate repair loop";
    simRunning.m3 = false;
    simRunning.m4 = false;
  }

  // ------------------------------------------------------- graph stats
  function renderGraphStats() {
    var g = state.graph;
    if (!g) return;
    // /api/graph returns node-link data (arrays), but tolerate a summary shape too
    var n = Array.isArray(g.nodes) ? g.nodes.length : g.nodes;
    var e = Array.isArray(g.edges) ? g.edges.length : g.edges;
    $("graphStats").textContent = n + " nodes \u00b7 " + e + " edges";
  }

  // ------------------------------------------------------- pillars
  function renderPillars() {
    var p = (state.results && state.results.pillars) || {};
    var ast = p.ast || {};
    var pg = p.pagerank || {};
    var cg = p.compile_gate || {};
    var dk = p.docker || {};
    var conv = (pg.converge_ms || []).map(function (x) { return x + "ms"; }).join(" / ");
    var items = [];
    items.push(
      '<div class="pillar"><div class="pl-lbl">AST build</div>' +
      '<div class="pl-val">' + esc(ast.build_seconds) + 's</div>' +
      '<div class="pl-sub">' + esc(ast.nodes) + " nodes / " + esc(ast.edges) +
      " edges</div></div>"
    );
    items.push(
      '<div class="pillar"><div class="pl-lbl">PageRank converge</div>' +
      '<div class="pl-val">' + esc(conv || "\u2014") + '</div>' +
      '<div class="pl-sub">best true-fix rank #' + esc(pg.best_rank_of_true_fix) +
      "</div></div>"
    );
    // total counts the original file too — the honest denominator is mutations only
    var mutTotal = (cg.total || 0) - (cg.original_accepted ? 1 : 0);
    items.push(
      '<div class="pillar"><div class="pl-lbl">Compile gate</div>' +
      '<div class="pl-val">' + esc(cg.malformed_rejected) + "/" + esc(mutTotal) +
      '</div><div class="pl-sub">malformed mutations rejected' +
      (cg.original_accepted ? " · original accepted" : "") + "</div></div>"
    );
    var dkCls = dk.status === "ok" ? "emerald" : "amber";
    items.push(
      '<div class="pillar"><div class="pl-lbl">Docker sandbox</div>' +
      '<div class="pl-val" style="color:var(--' + (dk.status === "ok" ? "emerald" : "amber") +
      ')">' + esc(dk.status || "n/a") + '</div>' +
      '<div class="pl-sub">' + esc(dk.reason || "") + "</div></div>"
    );
    $("pillars").innerHTML = items.join("");
  }

  // ------------------------------------------------------- pipeline run
  function runPipeline() {
    if (state.running) return;
    if (!state.current) { showErr("Select an issue first."); return; }
    state.running = true;
    $("runBtn").disabled = true;
    hideErr();
    resetPipeline();

    var issue = state.current;
    var t0 = performance.now();

    // Stage 1: grep (from committed results)
    setStage("stageGrep", "running");
    setTimeout(function () {
      var g = issue.grep || {};
      $("grepBody").innerHTML =
        mrow("files matched", g.files_matched) +
        mrow("relevant", g.relevant_matched) +
        mrow("file precision", g.file_precision) +
        mrow("elapsed", g.elapsed_ms + " ms") +
        '<div class="foot-note">1 of ' + g.files_matched +
        ' matches is the fix &mdash; the rest is noise.</div>';
      setStage("stageGrep", "done");

      // Stage 2: graph (from /api/graph)
      setStage("stageGraph", "running");
      setTimeout(function () {
        var gr = state.graph || {};
        var rMeta = (state.results && state.results.graph) || {};
        // node-link data carries arrays; the committed results.json carries counts
        var nCount = Array.isArray(gr.nodes) ? gr.nodes.length : (rMeta.nodes || gr.nodes);
        var eCount = Array.isArray(gr.edges) ? gr.edges.length : (rMeta.edges || gr.edges);
        $("graphBody").innerHTML =
          mrow("nodes", nCount) +
          mrow("edges", eCount) +
          mrow("build", (rMeta.build_seconds || gr.build_seconds) + " s") +
          '<div class="foot-note">' + esc(rMeta.source || gr.source || "") +
          " v" + esc(rMeta.version || gr.version || "") + "</div>";
        setStage("stageGraph", "done");

        // Stage 3: PPR (live from /api/rank)
        setStage("stagePPR", "running");
        fetch("/api/rank?issue=" + encodeURIComponent(issue.id))
          .then(function (r) {
            if (!r.ok) throw new Error("rank HTTP " + r.status);
            return r.json();
          })
          .then(function (ppr) {
            renderPPR(ppr);
            setStage("stagePPR", "done");

            // Stage 4: agent
            setStage("stageAgent", "running");
            var mode = $("modeSelect").value;
            fetch("/api/agent", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ issue_id: issue.id, mode: mode })
            })
              .then(function (r) {
                if (!r.ok) throw new Error("agent HTTP " + r.status);
                return r.json();
              })
              .then(function (res) {
                setStage("stageAgent", "done");
                state.lastAgentMode = res.mode_used;
                updateAgentBadge();
                var mp = $("agentModePill");
                var cls = res.mode_used === "live" ? "indigo"
                  : (res.mode_used === "cached" ? "emerald" : "amber");
                mp.className = "pill " + cls;
                mp.textContent = res.mode_used +
                  (res.model ? " \u00b7 " + res.model : "");
                $("agentSub").textContent =
                  "answered in " + res.latency_ms + " ms";
                var body = $("diagBody");
                body.__plainText = res.text || "";
                typewrite(body, null, function () {
                  finish();
                });
              })
              .catch(function (e) {
                setStage("stageAgent", "done");
                $("diagBody").innerHTML =
                  '<span class="diag-empty">agent error: ' + esc(e.message) +
                  "</span>";
                finish();
              });
          })
          .catch(function (e) {
            setStage("stagePPR", "done");
            $("pprMeta").innerHTML =
              '<div class="foot-note" style="color:var(--ruby)">PPR error: ' +
              esc(e.message) + "</div>";
            finish();
          });
      }, 350);
    }, 350);

    function finish() {
      var total = Math.round(performance.now() - t0);
      $("pprSub").textContent = "done in " + total + " ms total";
      state.running = false;
      $("runBtn").disabled = false;
    }
  }

  function renderPPR(ppr) {
    $("pprMeta").innerHTML =
      mrow("seeds", ppr.seed_count) +
      mrow("converge", ppr.elapsed_ms + " ms / " + ppr.converge_iters + " it") +
      mrow("file@10", ppr.precision_file_at_10) +
      mrow("func@10", ppr.precision_func_at_10) +
      mrow("true fix rank", "#" + ppr.rank_of_true_fix, true);
    var max = 0;
    (ppr.top10 || []).forEach(function (t) { if (t.score > max) max = t.score; });
    var html = (ppr.top10 || []).map(function (t, i) {
      var w = max > 0 ? Math.max(4, Math.round(100 * t.score / max)) : 4;
      var tag = t.is_ground_truth ? '<span class="gt-tag">GT</span>' : "";
      return '<div class="bar-row' + (t.is_ground_truth ? " gt" : "") + '">' +
        '<span class="lbl">' + (i + 1) + ". " + esc(t.node) + tag + "</span>" +
        '<span class="score">' + t.score + "</span>" +
        '<div class="bar-track"><div class="bar-fill" data-w="' + w + '"></div></div>' +
        "</div>";
    }).join("");
    $("pprBars").innerHTML = html;
    // animate widths on next frame
    requestAnimationFrame(function () {
      Array.prototype.slice.call($("pprBars").querySelectorAll(".bar-fill"))
        .forEach(function (el) { el.style.width = el.getAttribute("data-w") + "%"; });
    });
  }

  // ------------------------------------------------------- roadmap sims
  // M3 (Structural Editing) and M4 (Structural Repair) are not implemented
  // yet — these are scripted, front-end-only animations that show the
  // *shape* of what those modules will do. No network calls happen here.
  // Content is keyed by the selected issue (same 3 issues as M1/M2) using
  // each issue's real ground-truth symbol/file/quote from results.json, so
  // the mock edit/trace always matches whatever's on screen above it.
  // Where real numbers exist independent of the issue (compile-gate totals,
  // docker status) those are pulled from results.json too.
  var simRunning = { m3: false, m4: false };

  function delay(ms) { return new Promise(function (res) { setTimeout(res, ms); }); }

  var ISSUE_MOCKS = {
    "6628": {
      node: "JSONDecodeError.__reduce__",
      diff: [
        ["ctx", "class JSONDecodeError(InvalidJSONError, CompatJSONDecodeError):"],
        ["del", "-    pass"],
        ["add", "+    def __reduce__(self):"],
        ["add", "+        return (self.__class__, (self.args,), self.__dict__)"]
      ],
      trace: [
        "Traceback (most recent call last):",
        '&nbsp;&nbsp;File "multiprocessing/queues.py", line 245, in _feed',
        '&nbsp;&nbsp;File "pickle.py", line 578, in reduce',
        'HIT&nbsp;File "exceptions.py", line 55, in JSONDecodeError.__reduce__',
        "PicklingError: JSONDecodeError instance could not be pickled"
      ]
    },
    "3772": {
      node: "HTTPDigestAuth.handle_401",
      diff: [
        ["ctx", "def handle_401(self, r, **kwargs):"],
        ["add", "+    if not 400 <= r.status_code < 500:"],
        ["add", "+        return r"],
        ["ctx", "    s_auth = r.headers.get(\"www-authenticate\", \"\")"]
      ],
      trace: [
        "Traceback (most recent call last):",
        '&nbsp;&nbsp;File "sessions.py", line 701, in send',
        '&nbsp;&nbsp;File "auth.py", line 274, in handle_401',
        'HIT&nbsp;File "auth.py", line 281, in HTTPDigestAuth.handle_401',
        "AssertionError: digest auth attempted on a 200 response"
      ]
    },
    "1084": {
      node: "SessionRedirectMixin.resolve_redirects",
      diff: [
        ["ctx", "def resolve_redirects(self, resp, req, **kwargs):"],
        ["del", "-    prepared_request.headers = req.headers.copy()"],
        ["add", "+    purged_headers = (\"Content-Length\", \"Content-Type\", \"Transfer-Encoding\")"],
        ["add", "+    for header in purged_headers:"],
        ["add", "+        prepared_request.headers.pop(header, None)"]
      ],
      trace: [
        "Traceback (most recent call last):",
        '&nbsp;&nbsp;File "sessions.py", line 318, in resolve_redirects',
        '&nbsp;&nbsp;File "sessions.py", line 249, in resolve_redirects',
        'HIT&nbsp;File "sessions.py", line 254, in SessionRedirectMixin.resolve_redirects',
        "AssertionError: stale Content-Length header retained across redirect"
      ]
    }
  };

  function renderMockDiff(lines) {
    var html = '<div class="mock-diff">' + lines.map(function (l) {
      var cls = l[0], text = esc(l[1]);
      return '<span class="' + cls + '">' + text + "</span>";
    }).join("") + "</div>";
    return html;
  }

  function renderMockTrace(lines) {
    var html = '<div class="mock-trace">' + lines.map(function (raw) {
      var hit = raw.indexOf("HIT") === 0;
      var text = hit ? raw.slice(3) : raw;
      return '<div class="frame' + (hit ? " hit" : "") + '">' +
        (hit ? '<span class="arrow">&rarr;</span> ' : "") + text + "</div>";
    }).join("") + "</div>";
    return html;
  }

  function simulateM3() {
    if (simRunning.m3) return;
    if (!state.current) { showErr("Select an issue first."); return; }
    simRunning.m3 = true;
    var btn = $("m3Btn"), body = $("m3Body");
    btn.disabled = true;
    setStage("stageM3", "running");
    var issue = state.current;
    var mock = ISSUE_MOCKS[issue.id] || ISSUE_MOCKS["6628"];
    var cg = ((state.results && state.results.pillars) || {}).compile_gate || {};

    body.innerHTML = mrow("issue", "#" + issue.id) + mrow("target node", mock.node);
    delay(500)
      .then(function () {
        body.innerHTML += renderMockDiff(mock.diff);
        return delay(650);
      })
      .then(function () {
        var mutTotal = (cg.total || 0) - (cg.original_accepted ? 1 : 0);
        body.innerHTML += mrow(
          "compile gate",
          esc(cg.malformed_rejected) + "/" + esc(mutTotal) + " malformed rejected", true
        ) + '<div class="foot-note">gate numbers are real (from results.json) &mdash; the edit above is illustrative, for issue #' +
          esc(issue.id) + ".</div>";
        setStage("stageM3", "done");
        btn.disabled = false;
        btn.textContent = "Replay simulation";
        simRunning.m3 = false;
      });
  }

  function simulateM4() {
    if (simRunning.m4) return;
    if (!state.current) { showErr("Select an issue first."); return; }
    simRunning.m4 = true;
    var btn = $("m4Btn"), body = $("m4Body");
    btn.disabled = true;
    setStage("stageM4", "running");
    var issue = state.current;
    var mock = ISSUE_MOCKS[issue.id] || ISSUE_MOCKS["6628"];
    var dk = ((state.results && state.results.pillars) || {}).docker || {};
    var dkLine = dk.status === "ok"
      ? "sandbox: ok"
      : "sandbox: " + (dk.status || "unavailable") + " (" + (dk.reason || "n/a") + ")";

    body.innerHTML = mrow("issue", "#" + issue.id) +
      '<div class="foot-note">' + esc(dkLine) + " &mdash; real status, from results.json</div>";
    delay(500)
      .then(function () {
        body.innerHTML += renderMockTrace(mock.trace) +
          '<div class="foot-note">mapped failing frame to AST node <span class="mono">' +
          esc(mock.node) + "</span></div>";
        return delay(600);
      })
      .then(function () {
        body.innerHTML += '<div class="attempt-row pending" id="atRow1"><span class="dot"></span> attempt 1/3 &mdash; regenerating patch&hellip;</div>';
        return delay(550);
      })
      .then(function () {
        var r = $("atRow1"); r.className = "attempt-row fail";
        r.innerHTML = '<span class="dot"></span> attempt 1/3 &mdash; 7/10 tests passing';
        body.innerHTML += '<div class="attempt-row pending" id="atRow2"><span class="dot"></span> attempt 2/3 &mdash; regenerating patch&hellip;</div>';
        return delay(550);
      })
      .then(function () {
        var r = $("atRow2"); r.className = "attempt-row fail";
        r.innerHTML = '<span class="dot"></span> attempt 2/3 &mdash; 9/10 tests passing';
        body.innerHTML += '<div class="attempt-row pending" id="atRow3"><span class="dot"></span> attempt 3/3 &mdash; regenerating patch&hellip;</div>';
        return delay(550);
      })
      .then(function () {
        var r = $("atRow3"); r.className = "attempt-row pass";
        r.innerHTML = '<span class="dot"></span> attempt 3/3 &mdash; 10/10 tests passing (simulated)';
        setStage("stageM4", "done");
        btn.disabled = false;
        btn.textContent = "Replay simulation";
        simRunning.m4 = false;
      });
  }

  // ------------------------------------------------------- boot
  function boot() {
    // Load all three in parallel; the page degrades gracefully on failure.
    Promise.all([
      fetch("/api/results").then(function (r) {
        if (!r.ok) throw new Error("results HTTP " + r.status);
        return r.json();
      }),
      fetch("/api/graph").then(function (r) {
        if (!r.ok) throw new Error("graph HTTP " + r.status);
        return r.json();
      }),
      fetch("/api/agent/modes").then(function (r) {
        if (!r.ok) throw new Error("modes HTTP " + r.status);
        return r.json();
      })
    ]).then(function (res) {
      state.results = res[0];
      state.graph = res[1];
      state.modes = res[2];
      state.issues = state.results.issues || [];
      hideErr();
      renderGraphStats();
      renderPillars();
      updateAgentBadge();
      renderIssuePills();
      if (state.issues.length) selectIssue(state.issues[0]);
    }).catch(function (e) {
      showErr("Could not reach the Patchwork server (" + e.message +
        "). Start it with:  python app.py   (or open web/snapshot.html for the " +
        "offline static fallback).");
      $("graphStats").textContent = "offline";
    });

    $("runBtn").addEventListener("click", runPipeline);
    $("m3Btn").addEventListener("click", simulateM3);
    $("m4Btn").addEventListener("click", simulateM4);

    // ?autorun=1 (or #autorun) starts the pipeline once data is loaded —
    // presenter convenience and hands-free screenshot QA.
    if (new URLSearchParams(location.search).get("autorun") === "1" ||
        location.hash === "#autorun") {
      // let the boot fetches settle first so stage timing starts clean
      setTimeout(runPipeline, 400);
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
