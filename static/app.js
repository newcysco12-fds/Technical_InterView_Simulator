(() => {
  "use strict";

  const state = {
    meta: null,
    selectedRole: "software_engineer",
    session: null,
    questionStartedAt: null,
    timerHandle: null,
    codeExpanded: false,
    busy: false,
  };

  const $ = (id) => document.getElementById(id);

  function escapeHtml(str) {
    return String(str ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");
  }

  function formatInlineCode(text) {
    // Escape first, then format `code` and **bold** safely
    return escapeHtml(text)
      .replace(/`([^`]+)`/g, "<code>$1</code>")
      .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  }

  function formatSeconds(sec) {
    const s = Math.max(0, Math.floor(sec || 0));
    const m = Math.floor(s / 60);
    const rem = s % 60;
    return `${String(m).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
  }

  function scoreClass(score) {
    if (score >= 7.5) return "score-high";
    if (score >= 5.0) return "score-mid";
    return "score-low";
  }

  function roleLabel(roleId) {
    const role = state.meta?.roles?.find((r) => r.id === roleId);
    return role ? role.label : roleId;
  }

  function showToast(message, type = "error") {
    const el = $("toast");
    el.textContent = message;
    el.className = `toast ${type === "info" ? "info" : ""}`;
    window.clearTimeout(el._hideTimer);
    el._hideTimer = window.setTimeout(() => {
      el.classList.add("hidden");
    }, 4500);
  }

  async function api(path, options = {}) {
    const res = await fetch(path, {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    });
    const text = await res.text();
    let data = null;
    try {
      data = text ? JSON.parse(text) : {};
    } catch {
      data = { error: text };
    }
    if (!res.ok) {
      throw new Error(data?.error || `Request failed (${res.status})`);
    }
    return data;
  }

  function switchView(viewName) {
    document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
    document.querySelectorAll(".nav-tab").forEach((t) => {
      t.classList.toggle("active", t.dataset.view === viewName);
    });
    const target = $(`view-${viewName}`);
    if (target) target.classList.add("active");
    if (viewName === "history") loadHistory();
  }

  function updateCountOptions() {
    const role = state.meta?.roles?.find((r) => r.id === state.selectedRole);
    const maxQ = role ? role.question_count : 5;
    const select = $("countSelect");
    const prev = Number(select.value) || 3;
    select.innerHTML = "";
    const choices = [2, 3, 4, 5, 6].filter((n) => n <= maxQ);
    for (const n of choices) {
      const opt = document.createElement("option");
      opt.value = String(n);
      opt.textContent = `${n} Question${n === 1 ? "" : "s"}`;
      select.appendChild(opt);
    }
    if (choices.includes(prev)) {
      select.value = String(prev);
    } else if (choices.includes(3)) {
      select.value = "3";
    } else if (choices.length) {
      select.value = String(choices[choices.length - 1]);
    }
  }

  function renderRoles() {
    const grid = $("roleGrid");
    grid.innerHTML = "";
    for (const role of state.meta?.roles || []) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `role-card ${role.id === state.selectedRole ? "selected" : ""}`;
      btn.innerHTML = `
        <div class="role-title">
          <span>${escapeHtml(role.label)}</span>
          <span class="role-count">${role.question_count} Qs</span>
        </div>
        <div class="role-desc">${escapeHtml(role.description)}</div>
      `;
      btn.addEventListener("click", () => {
        state.selectedRole = role.id;
        renderRoles();
        updateCountOptions();
      });
      grid.appendChild(btn);
    }
  }

  function startQuestionTimer() {
    stopQuestionTimer();
    state.questionStartedAt = Date.now();
    $("questionTimer").textContent = "00:00";
    state.timerHandle = window.setInterval(() => {
      const elapsed = Math.floor((Date.now() - state.questionStartedAt) / 1000);
      $("questionTimer").textContent = formatSeconds(elapsed);
    }, 1000);
  }

  function stopQuestionTimer() {
    if (state.timerHandle) {
      window.clearInterval(state.timerHandle);
      state.timerHandle = null;
    }
  }

  function elapsedSeconds() {
    if (!state.questionStartedAt) return 0;
    return Math.max(0, Math.floor((Date.now() - state.questionStartedAt) / 1000));
  }

  function renderRubricBars(container, averages) {
    const dims = [
      ["accuracy", "Technical Accuracy"],
      ["depth", "Depth & Trade-offs"],
      ["problem_solving", "Problem Solving"],
      ["clarity", "Clarity & Communication"],
    ];
    container.innerHTML = dims
      .map(([key, label]) => {
        const val = Number(averages?.[key] ?? 0);
        const pct = Math.max(0, Math.min(100, val * 10));
        return `
          <div class="bar-row">
            <div class="bar-label">
              <span>${escapeHtml(label)}</span>
              <span><strong>${val.toFixed(1)}</strong> / 10</span>
            </div>
            <div class="bar-track">
              <div class="bar-fill" style="width:${pct}%"></div>
            </div>
          </div>
        `;
      })
      .join("");
  }

  function renderTurnCard(turn, defaultOpen = false) {
    const ev = turn.evaluation;
    const sc = ev.scores.overall;
    const tag = turn.is_follow_up ? "Follow-up" : "Core";
    const card = document.createElement("div");
    card.className = "turn-card";
    card.innerHTML = `
      <div class="turn-head">
        <div>
          <strong>Turn ${turn.turn_index} · ${escapeHtml(turn.topic)}</strong>
          <span class="chip" style="margin-left:0.4rem">${escapeHtml(tag)}</span>
          <span class="chip" style="margin-left:0.2rem">${escapeHtml(turn.difficulty)}</span>
          ${turn.skipped ? '<span class="chip chip-miss" style="margin-left:0.2rem">Skipped</span>' : ""}
        </div>
        <span class="turn-score ${scoreClass(sc)}">${sc.toFixed(1)} / 10</span>
      </div>
      <div class="turn-body ${defaultOpen ? "" : "hidden"}">
        <div class="muted small"><strong>Q:</strong> ${formatInlineCode(turn.question_text)}</div>
        <div class="turn-answer-box">${
          turn.skipped ? "<em>Question skipped</em>" : escapeHtml(turn.answer_text || "(Code only)")
        }</div>
        ${turn.code_text ? `<pre class="code-block">${escapeHtml(turn.code_text)}</pre>` : ""}
        <div><strong>Feedback:</strong> ${formatInlineCode(ev.feedback)}</div>
        <div class="small muted">
          Accuracy ${ev.scores.accuracy.toFixed(1)} · Depth ${ev.scores.depth.toFixed(1)} ·
          Problem Solving ${ev.scores.problem_solving.toFixed(1)} · Clarity ${ev.scores.clarity.toFixed(1)}
          ${turn.hints_used ? ` · Hints used: ${turn.hints_used}` : ""}
        </div>
        <div class="outline-box">
          <strong>Reference Outline:</strong> ${formatInlineCode(ev.ideal_outline)}
        </div>
      </div>
    `;
    const head = card.querySelector(".turn-head");
    const body = card.querySelector(".turn-body");
    head.addEventListener("click", () => body.classList.toggle("hidden"));
    return card;
  }

  function renderSideSnapshot(session) {
    const turns = session.turns || [];
    if (!turns.length) {
      $("liveOverall").textContent = "--";
      $("liveTurnCount").textContent = "0 turns scored";
      renderRubricBars($("liveRubricBars"), {
        accuracy: 0,
        depth: 0,
        problem_solving: 0,
        clarity: 0,
      });
      $("lastEvalEmpty").classList.remove("hidden");
      $("lastEvalContent").classList.add("hidden");
      return;
    }

    const avg = (fn) => turns.reduce((acc, t) => acc + fn(t), 0) / turns.length;
    $("liveOverall").textContent = avg((t) => t.evaluation.scores.overall).toFixed(1);
    $("liveTurnCount").textContent = `${turns.length} turn${turns.length === 1 ? "" : "s"} scored`;
    renderRubricBars($("liveRubricBars"), {
      accuracy: avg((t) => t.evaluation.scores.accuracy),
      depth: avg((t) => t.evaluation.scores.depth),
      problem_solving: avg((t) => t.evaluation.scores.problem_solving),
      clarity: avg((t) => t.evaluation.scores.clarity),
    });

    const last = turns[turns.length - 1].evaluation;
    $("lastEvalEmpty").classList.add("hidden");
    $("lastEvalContent").classList.remove("hidden");
    $("lastEvalFeedback").innerHTML = formatInlineCode(last.feedback);
    $("matchedChips").innerHTML = last.matched_concepts.length
      ? last.matched_concepts.map((c) => `<span class="chip chip-good">${escapeHtml(c)}</span>`).join("")
      : '<span class="muted small">None yet</span>';
    $("missingChips").innerHTML = last.missing_concepts.length
      ? last.missing_concepts.map((c) => `<span class="chip chip-miss">${escapeHtml(c)}</span>`).join("")
      : '<span class="chip chip-good">All key concepts covered!</span>';
  }

  function renderInterview(session, resetInputs = false) {
    state.session = session;
    const isCompleted = session.status === "completed";
    $("tabInterview").disabled = isCompleted;
    $("tabReport").disabled = !isCompleted;

    $("sessionTitle").textContent = `${roleLabel(session.role)} · ${session.candidate_name}`;
    $("sessionSub").textContent =
      `Level: ${session.level.toUpperCase()} · Core answered: ${session.core_questions_answered} / ${session.target_questions}`;

    const diffBadge = $("difficultyBadge");
    diffBadge.textContent = session.current_difficulty.toUpperCase();
    diffBadge.className = `badge ${session.current_difficulty}`;

    const pct = Math.round((session.core_questions_answered / Math.max(1, session.target_questions)) * 100);
    $("progressFill").style.width = `${pct}%`;

    const timeline = $("turnTimeline");
    timeline.innerHTML = "";
    session.turns.forEach((turn, idx) => {
      const openLatest = idx === session.turns.length - 1;
      timeline.appendChild(renderTurnCard(turn, openLatest));
    });

    renderSideSnapshot(session);

    const pending = session.pending_question;
    if (!pending) {
      $("currentQuestionCard").classList.add("hidden");
      stopQuestionTimer();
      return;
    }

    $("currentQuestionCard").classList.remove("hidden");
    const typeChip = $("qTypeChip");
    typeChip.textContent = pending.is_follow_up ? "AI Follow-Up Probe" : "Core Question";
    typeChip.className = `chip ${pending.is_follow_up ? "chip-followup" : "chip-accent"}`;
    $("qTopicChip").textContent = pending.topic;
    $("qDiffChip").textContent = pending.difficulty.toUpperCase();
    $("qCounterLabel").textContent = pending.is_follow_up
      ? `Follow-up on Q${session.core_questions_answered}`
      : `Question ${Math.min(session.core_questions_answered + 1, session.target_questions)} of ${session.target_questions}`;
    $("qPrompt").innerHTML = formatInlineCode(pending.prompt);

    const hintsBox = $("hintsBox");
    if (pending.hints_revealed?.length) {
      hintsBox.classList.remove("hidden");
      hintsBox.innerHTML = `
        <strong>Hints revealed (${pending.hints_revealed.length}/${pending.total_hints}):</strong>
        <ul>${pending.hints_revealed.map((h) => `<li>${formatInlineCode(h)}</li>`).join("")}</ul>
      `;
    } else {
      hintsBox.classList.add("hidden");
      hintsBox.innerHTML = "";
    }

    const hintsLeft = Math.max(0, pending.total_hints - (pending.hints_revealed?.length || 0));
    $("hintBtn").disabled = pending.is_follow_up || hintsLeft === 0;
    $("hintBtn").textContent = pending.is_follow_up
      ? "No hints for follow-up"
      : hintsLeft > 0
        ? `Show Hint (${hintsLeft} left)`
        : "All Hints Shown";

    if (resetInputs) {
      $("answerInput").value = "";
      $("codeInput").value = "";
      $("wordCount").textContent = "0 words · Ctrl+Enter to submit";
      state.codeExpanded = Boolean(pending.supports_code);
      $("codePane").classList.toggle("hidden", !state.codeExpanded);
      $("toggleCodeBtn").textContent = state.codeExpanded
        ? "− Hide Code / Pseudocode"
        : "+ Add Code / Pseudocode";
      $("codeHint").textContent = pending.supports_code
        ? "Recommended: include code or pseudocode for this question."
        : "Optional scratchpad for snippets or queries.";
      startQuestionTimer();
      $("answerInput").focus();
    }
  }

  function renderReport(session) {
    state.session = session;
    stopQuestionTimer();
    $("tabInterview").disabled = true;
    $("tabReport").disabled = false;

    const sum = session.summary || {};
    const avg = sum.dimension_averages || {};
    const rec = sum.recommendation || "Incomplete";
    const overall = Number(sum.overall_score ?? 0);
    const topicBars = (sum.topic_scores || [])
      .map(
        (t) => `
          <div class="bar-row">
            <div class="bar-label">
              <span>${escapeHtml(t.topic)}</span>
              <span><strong>${Number(t.score).toFixed(1)}</strong> / 10</span>
            </div>
            <div class="bar-track">
              <div class="bar-fill" style="width:${Math.max(0, Math.min(100, t.score * 10))}%"></div>
            </div>
          </div>
        `
      )
      .join("");

    const turnHtml = (session.turns || [])
      .map((t) => {
        const ev = t.evaluation;
        return `
          <div class="turn-card" style="margin-bottom:0.75rem">
            <div class="turn-head" style="cursor:default">
              <div>
                <strong>Turn ${t.turn_index} · ${escapeHtml(t.topic)}</strong>
                <span class="chip" style="margin-left:0.35rem">${t.is_follow_up ? "Follow-up" : "Core"}</span>
                <span class="chip" style="margin-left:0.2rem">${escapeHtml(t.difficulty)}</span>
              </div>
              <span class="turn-score ${scoreClass(ev.scores.overall)}">${ev.scores.overall.toFixed(1)} / 10</span>
            </div>
            <div class="turn-body">
              <div class="muted small"><strong>Question:</strong> ${formatInlineCode(t.question_text)}</div>
              <div class="turn-answer-box">${
                t.skipped ? "<em>Skipped</em>" : escapeHtml(t.answer_text || "(Code only)")
              }</div>
              ${t.code_text ? `<pre class="code-block">${escapeHtml(t.code_text)}</pre>` : ""}
              <div><strong>Feedback:</strong> ${formatInlineCode(ev.feedback)}</div>
              <div class="chips">
                ${ev.matched_concepts.map((c) => `<span class="chip chip-good">${escapeHtml(c)}</span>`).join("")}
                ${ev.missing_concepts.map((c) => `<span class="chip chip-miss">${escapeHtml(c)}</span>`).join("")}
              </div>
              <div class="outline-box">
                <strong>Reference Outline:</strong> ${formatInlineCode(ev.ideal_outline)}
              </div>
            </div>
          </div>
        `;
      })
      .join("");

    $("reportContainer").innerHTML = `
      <div class="card report-hero">
        <div class="report-score-box">
          <div>
            <div class="report-score-num">${overall.toFixed(1)}</div>
            <div class="report-score-den">out of 10</div>
          </div>
        </div>
        <div>
          <span class="eyebrow" style="margin-bottom:0.4rem">${escapeHtml(rec)}</span>
          <h2 style="margin:0 0 0.25rem">${escapeHtml(session.candidate_name)} — ${escapeHtml(roleLabel(session.role))}</h2>
          <div class="muted small">
            Level: ${escapeHtml(session.level.toUpperCase())} ·
            Evaluator: <code>${escapeHtml(session.evaluator_mode)}</code> ·
            Session: <code>${escapeHtml(session.session_id)}</code>
          </div>
        </div>
        <div class="report-actions">
          <a class="btn btn-primary" href="/api/sessions/${encodeURIComponent(session.session_id)}/export?format=md">Download Markdown</a>
          <a class="btn btn-secondary" href="/api/sessions/${encodeURIComponent(session.session_id)}/export?format=json">Download JSON</a>
          <button class="btn btn-ghost" type="button" id="reportNewBtn">New Interview</button>
        </div>
      </div>

      <div class="kpi-grid">
        <div class="kpi-card"><div class="kpi-val">${sum.core_questions ?? 0}</div><div class="kpi-lbl">Core Questions</div></div>
        <div class="kpi-card"><div class="kpi-val">${sum.total_turns ?? 0}</div><div class="kpi-lbl">Total Responses</div></div>
        <div class="kpi-card"><div class="kpi-val">${formatSeconds(sum.total_time_seconds)}</div><div class="kpi-lbl">Total Time</div></div>
        <div class="kpi-card"><div class="kpi-val">${sum.hints_used ?? 0}</div><div class="kpi-lbl">Hints Used</div></div>
        <div class="kpi-card"><div class="kpi-val">${sum.skipped_count ?? 0}</div><div class="kpi-lbl">Skipped</div></div>
      </div>

      <div class="report-grid">
        <div class="card">
          <h3 style="margin-top:0">Rubric Breakdown</h3>
          <div class="bars" id="reportRubricBars"></div>
        </div>
        <div class="card">
          <h3 style="margin-top:0">Topic Performance</h3>
          <div class="bars">${topicBars || '<span class="muted small">No topics scored yet.</span>'}</div>
        </div>
      </div>

      <div class="report-grid">
        <div class="card">
          <h3 style="margin-top:0;color:#86efac">Key Strengths</h3>
          <ul class="report-list">${(sum.strengths || []).map((s) => `<li>${formatInlineCode(s)}</li>`).join("")}</ul>
        </div>
        <div class="card">
          <h3 style="margin-top:0;color:#fde68a">Growth Areas</h3>
          <ul class="report-list">${(sum.improvements || []).map((i) => `<li>${formatInlineCode(i)}</li>`).join("")}</ul>
        </div>
      </div>

      <div class="card">
        <h3 style="margin-top:0">Question-by-Question Review</h3>
        ${turnHtml || '<p class="muted">No answers recorded in this session.</p>'}
      </div>
    `;

    renderRubricBars($("reportRubricBars"), avg);
    $("reportNewBtn").addEventListener("click", () => switchView("setup"));
  }

  async function loadHistory() {
    const container = $("historyList");
    container.innerHTML = '<p class="muted small">Loading sessions…</p>';
    try {
      const data = await api("/api/sessions");
      const sessions = data.sessions || [];
      if (!sessions.length) {
        container.innerHTML = '<p class="muted">No saved sessions yet. Start a mock interview to see it here!</p>';
        return;
      }
      container.innerHTML = `
        <div style="overflow-x:auto">
          <table class="history-table">
            <thead>
              <tr>
                <th>Candidate</th>
                <th>Track</th>
                <th>Level</th>
                <th>Status</th>
                <th>Score</th>
                <th>Answers</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              ${sessions
                .map(
                  (s) => `
                  <tr>
                    <td><strong>${escapeHtml(s.candidate_name)}</strong><div class="small muted"><code>${escapeHtml(s.session_id)}</code></div></td>
                    <td>${escapeHtml(roleLabel(s.role))}</td>
                    <td>${escapeHtml(String(s.level).toUpperCase())}</td>
                    <td><span class="chip ${s.status === "completed" ? "chip-good" : "chip-accent"}">${escapeHtml(s.status)}</span></td>
                    <td>${s.overall_score != null ? `<strong>${Number(s.overall_score).toFixed(1)}</strong> / 10` : "—"}</td>
                    <td>${s.questions_answered}</td>
                    <td>
                      <div class="history-actions">
                        <button class="btn btn-secondary btn-sm" data-open="${escapeHtml(s.session_id)}">${s.status === "completed" ? "View Report" : "Resume"}</button>
                        <button class="btn btn-danger btn-sm" data-del="${escapeHtml(s.session_id)}">Delete</button>
                      </div>
                    </td>
                  </tr>
                `
                )
                .join("")}
            </tbody>
          </table>
        </div>
      `;

      container.querySelectorAll("[data-open]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          try {
            const session = await api(`/api/sessions/${encodeURIComponent(btn.dataset.open)}`);
            if (session.status === "completed") {
              renderReport(session);
              switchView("report");
            } else {
              renderInterview(session, true);
              switchView("interview");
            }
          } catch (err) {
            showToast(err.message);
          }
        });
      });

      container.querySelectorAll("[data-del]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          try {
            await api(`/api/sessions/${encodeURIComponent(btn.dataset.del)}`, { method: "DELETE" });
            showToast("Session deleted.", "info");
            loadHistory();
          } catch (err) {
            showToast(err.message);
          }
        });
      });
    } catch (err) {
      container.innerHTML = `<p class="muted">Failed to load history: ${escapeHtml(err.message)}</p>`;
    }
  }

  function setBusy(busy) {
    state.busy = busy;
    $("submitBtn").disabled = busy;
    $("skipBtn").disabled = busy;
    $("startBtn").disabled = busy;
    $("submitBtn").textContent = busy ? "Evaluating…" : "Submit Answer →";
  }

  async function handleSubmit(skipped = false) {
    if (!state.session || state.busy) return;
    const answerText = $("answerInput").value.trim();
    const codeText = $("codeInput").value;
    if (!skipped && !answerText && !codeText.trim()) {
      showToast("Please write an answer (or add code), or click Skip Question.");
      return;
    }

    setBusy(true);
    try {
      const res = await api(`/api/sessions/${encodeURIComponent(state.session.session_id)}/answer`, {
        method: "POST",
        body: JSON.stringify({
          answer_text: answerText,
          code_text: codeText,
          elapsed_seconds: elapsedSeconds(),
          skipped,
        }),
      });
      const updated = res.session;
      if (updated.status === "completed") {
        renderReport(updated);
        switchView("report");
        showToast("Interview complete! Your scorecard is ready.", "info");
      } else {
        renderInterview(updated, true);
        if (updated.pending_question?.is_follow_up) {
          showToast("AI interviewer asked a follow-up probe!", "info");
        }
      }
    } catch (err) {
      showToast(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function init() {
    document.querySelectorAll(".nav-tab").forEach((tab) => {
      tab.addEventListener("click", () => {
        if (!tab.disabled) switchView(tab.dataset.view);
      });
    });

    $("brandHome").addEventListener("click", () => switchView("setup"));
    $("refreshHistoryBtn").addEventListener("click", loadHistory);

    $("setupForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      if (state.busy) return;
      setBusy(true);
      try {
        const session = await api("/api/sessions", {
          method: "POST",
          body: JSON.stringify({
            candidate_name: $("candidateName").value.trim() || "Candidate",
            role: state.selectedRole,
            level: $("levelSelect").value,
            target_questions: Number($("countSelect").value),
          }),
        });
        renderInterview(session, true);
        switchView("interview");
      } catch (err) {
        showToast(err.message);
      } finally {
        setBusy(false);
      }
    });

    $("answerInput").addEventListener("input", () => {
      const words = $("answerInput").value.trim().split(/\s+/).filter(Boolean).length;
      $("wordCount").textContent = `${words} word${words === 1 ? "" : "s"} · Ctrl+Enter to submit`;
    });

    $("answerInput").addEventListener("keydown", (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
        e.preventDefault();
        handleSubmit(false);
      }
    });

    $("toggleCodeBtn").addEventListener("click", () => {
      state.codeExpanded = !state.codeExpanded;
      $("codePane").classList.toggle("hidden", !state.codeExpanded);
      $("toggleCodeBtn").textContent = state.codeExpanded
        ? "− Hide Code / Pseudocode"
        : "+ Add Code / Pseudocode";
    });

    $("submitBtn").addEventListener("click", () => handleSubmit(false));
    $("skipBtn").addEventListener("click", () => handleSubmit(true));

    $("hintBtn").addEventListener("click", async () => {
      if (!state.session) return;
      try {
        const res = await api(`/api/sessions/${encodeURIComponent(state.session.session_id)}/hint`, {
          method: "POST",
        });
        renderInterview(res.session, false);
        if (res.hint) showToast("Hint revealed (small penalty applied).", "info");
      } catch (err) {
        showToast(err.message);
      }
    });

    $("endEarlyBtn").addEventListener("click", async () => {
      if (!state.session) return;
      try {
        const updated = await api(
          `/api/sessions/${encodeURIComponent(state.session.session_id)}/finish`,
          { method: "POST" }
        );
        renderReport(updated);
        switchView("report");
      } catch (err) {
        showToast(err.message);
      }
    });

    try {
      state.meta = await api("/api/meta");
      $("modeBadgeText").textContent = state.meta.evaluator_mode || "offline-heuristic";
      renderRoles();
      updateCountOptions();
    } catch (err) {
      $("modeBadgeText").textContent = "Disconnected";
      showToast(`Could not load metadata: ${err.message}`);
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
