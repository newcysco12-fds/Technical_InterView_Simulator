(() => {
  "use strict";

  const { SpeechRecognition, webkitSpeechRecognition } = window;
  const SpeechRecCtor = SpeechRecognition || webkitSpeechRecognition || null;
  const hasTTS = typeof window.speechSynthesis !== "undefined";

  const SILENCE_AUTO_SUBMIT_MS = 3500;
  const MIN_WORDS_FOR_AUTO_SUBMIT = 5;

  const state = {
    meta: null,
    selectedRole: "software_engineer",
    session: null,
    questionStartedAt: null,
    timerHandle: null,
    lastTestResults: null,
    busy: false,
    // Voice-only interview state
    spokenAnswer: "",
    interimAnswer: "",
    recognition: null,
    activeMicSide: null, // "candidate" | "interviewer" | null
    autoFlow: true,
    aiSpeaking: false,
    // Silence auto-submit timer
    silenceTimer: null,
    silenceTickHandle: null,
    silenceDeadline: 0,
    // Between-question feedback transition
    pendingAdvanceFn: null,
    advancePaused: false,
    advanceTimer: null,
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
    return escapeHtml(text)
      .replace(/`([^`]+)`/g, "<code>$1</code>")
      .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  }

  function stripMarkdownForSpeech(text) {
    return String(text ?? "")
      .replace(/`([^`]+)`/g, "$1")
      .replace(/\*\*([^*]+)\*\*/g, "$1")
      .replace(/\s+/g, " ")
      .trim();
  }

  function formatSeconds(sec) {
    const s = Math.max(0, Math.floor(sec || 0));
    const m = Math.floor(s / 60);
    const rem = s % 60;
    return `${String(m).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
  }

  function formatTimeShort(iso) {
    if (!iso) return "";
    try {
      return new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    } catch {
      return "";
    }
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

  function isCodingTurn(pending) {
    // Only show the coding IDE for core coding questions (never conceptual or follow-up turns)
    return Boolean(pending && !pending.is_follow_up && pending.supports_code);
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
    if (viewName !== "interview") {
      clearSilenceTimer();
      clearAdvanceTimer();
      stopRecognition();
      stopSpeechSynthesis();
    }
    document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
    document.querySelectorAll(".nav-tab").forEach((t) => {
      t.classList.toggle("active", t.dataset.view === viewName);
    });
    const target = $(`view-${viewName}`);
    if (target) target.classList.add("active");
    if (viewName === "history") loadHistory();
    if (viewName === "analytics") loadAnalytics();
  }

  /* ================= REALISTIC AI VOICE ORCHESTRATION ================= */

  function setAiBannerState(mode, labelText) {
    const banner = $("aiBanner");
    const avatar = $("aiAvatar");
    const waves = $("aiWaveBars");
    const label = $("aiStateLabel");
    if (!banner) return;
    banner.classList.remove("speaking", "listening");
    avatar.classList.remove("speaking");
    waves.classList.add("hidden");
    if (mode === "speaking") {
      banner.classList.add("speaking");
      avatar.classList.add("speaking");
      waves.classList.remove("hidden");
    } else if (mode === "listening") {
      banner.classList.add("listening");
    }
    if (label && labelText) label.textContent = labelText;
  }

  function stopSpeechSynthesis() {
    if (hasTTS) {
      try {
        window.speechSynthesis.cancel();
      } catch {
        // ignore
      }
    }
    state.aiSpeaking = false;
    const btn = $("speakQuestionBtn");
    if (btn) btn.textContent = "🔊 Replay AI Question";
  }

  async function logVoiceEvent(speaker, text, source = "stt") {
    if (!state.session || !text.trim()) return;
    try {
      const res = await api(
        `/api/sessions/${encodeURIComponent(state.session.session_id)}/voice`,
        {
          method: "POST",
          body: JSON.stringify({ speaker, text: text.trim(), source }),
        }
      );
      if (res.session) {
        state.session.voice_log = res.session.voice_log || [];
        renderVoiceTranscript(state.session);
      }
    } catch {
      // Non-fatal
    }
  }

  function speakText(rawText, { onDone, logSpeaker = "interviewer", logSource = "tts" } = {}) {
    const clean = stripMarkdownForSpeech(rawText);
    if (!clean) {
      if (onDone) onDone();
      return;
    }
    if (logSpeaker) {
      logVoiceEvent(logSpeaker, clean, logSource);
    }
    if (!hasTTS) {
      if (onDone) window.setTimeout(onDone, 1800);
      return;
    }

    stopSpeechSynthesis();
    stopRecognition();

    const utter = new SpeechSynthesisUtterance(clean);
    utter.lang = $("voiceLangSelect")?.value || "en-US";
    utter.rate = 1.02;

    state.aiSpeaking = true;
    setAiBannerState("speaking", "AI Interviewer is speaking…");
    $("speakQuestionBtn").textContent = "⏹ Stop AI Voice";

    let finished = false;
    const finishOnce = () => {
      if (finished) return;
      finished = true;
      state.aiSpeaking = false;
      $("speakQuestionBtn").textContent = "🔊 Replay AI Question";
      if (onDone) onDone();
    };

    utter.onend = finishOnce;
    utter.onerror = finishOnce;
    window.speechSynthesis.speak(utter);

    // Safety fallback in case browser TTS stalls silently
    const maxWaitMs = Math.min(28000, Math.max(5000, clean.length * 95));
    window.setTimeout(finishOnce, maxWaitMs);
  }

  function clearSilenceTimer() {
    if (state.silenceTimer) {
      window.clearTimeout(state.silenceTimer);
      state.silenceTimer = null;
    }
    if (state.silenceTickHandle) {
      window.clearInterval(state.silenceTickHandle);
      state.silenceTickHandle = null;
    }
    $("silenceTimerWrap")?.classList.add("hidden");
    if ($("silenceFill")) $("silenceFill").style.width = "0%";
  }

  function scheduleSilenceAutoSubmit() {
    clearSilenceTimer();
    const pending = state.session?.pending_question;
    if (!pending || !state.autoFlow || state.busy || state.activeMicSide !== "candidate") return;
    // Never auto-submit while the candidate is solving a coding question!
    if (isCodingTurn(pending)) return;
    const words = state.spokenAnswer.trim().split(/\s+/).filter(Boolean).length;
    if (words < MIN_WORDS_FOR_AUTO_SUBMIT) return;

    state.silenceDeadline = Date.now() + SILENCE_AUTO_SUBMIT_MS;
    $("silenceTimerWrap").classList.remove("hidden");
    $("silenceFill").style.width = "0%";

    state.silenceTickHandle = window.setInterval(() => {
      const remaining = Math.max(0, state.silenceDeadline - Date.now());
      const pct = Math.min(100, ((SILENCE_AUTO_SUBMIT_MS - remaining) / SILENCE_AUTO_SUBMIT_MS) * 100);
      $("silenceFill").style.width = `${pct}%`;
      $("silenceTimerText").textContent = `Pause detected — submitting answer in ${Math.ceil(remaining / 1000)}s… (keep speaking to continue)`;
    }, 150);

    state.silenceTimer = window.setTimeout(() => {
      clearSilenceTimer();
      if (!state.busy && state.spokenAnswer.trim()) {
        handleSubmit(false);
      }
    }, SILENCE_AUTO_SUBMIT_MS);
  }

  function updateTranscriptUI() {
    const finalEl = $("speechFinalText");
    const interimEl = $("speechInterimText");
    const placeholder = $("speechPlaceholder");
    const wc = $("wordCount");
    if (!finalEl) return;

    finalEl.textContent = state.spokenAnswer;
    interimEl.textContent = state.interimAnswer ? ` ${state.interimAnswer}` : "";
    const hasText = Boolean(state.spokenAnswer.trim() || state.interimAnswer.trim());
    placeholder.classList.toggle("hidden", hasText);

    const words = state.spokenAnswer.trim().split(/\s+/).filter(Boolean).length;
    wc.textContent = `${words} word${words === 1 ? "" : "s"} spoken`;
  }

  function updateMicUI() {
    const active = state.activeMicSide;
    const stage = $("voiceStage");
    const dot = $("candPulseDot");
    const label = $("candStageLabel");
    const candBtn = $("candidateMicBtn");
    const intBtn = $("interviewerMicBtn");

    if (stage) stage.classList.toggle("listening", active === "candidate");
    if (dot) dot.classList.toggle("hidden", active !== "candidate");
    if (candBtn) {
      candBtn.classList.toggle("listening", active === "candidate");
      candBtn.textContent = active === "candidate" ? "⏹ Pause Microphone" : "🎤 Start Speaking";
    }
    if (intBtn) {
      intBtn.classList.toggle("voice-recording", active === "interviewer");
      intBtn.textContent = active === "interviewer" ? "⏹ Stop Interviewer Mic" : "🎤 Interviewer Mic";
    }
    if (label) {
      if (active === "candidate") {
        label.textContent = "Listening to your answer… speak clearly";
        setAiBannerState("listening", "AI Interviewer is listening…");
      } else if (active === "interviewer") {
        label.textContent = "Interviewer microphone active (capturing spoken prompt)";
      } else if (state.aiSpeaking) {
        label.textContent = "AI Interviewer is speaking the question…";
      } else if (!SpeechRecCtor) {
        label.textContent = "Microphone API unavailable — please open in Chrome or Edge";
      } else {
        label.textContent = state.spokenAnswer.trim()
          ? "Paused — resume speaking or click Done Speaking & Submit"
          : "Click Start Speaking to answer this question";
        setAiBannerState("idle", "AI Interviewer Ready");
      }
    }
  }

  function stopRecognition() {
    clearSilenceTimer();
    if (state.recognition) {
      try {
        state.recognition.onend = null;
        state.recognition.stop();
      } catch {
        // ignore
      }
      state.recognition = null;
    }
    state.activeMicSide = null;
    state.interimAnswer = "";
    updateTranscriptUI();
    updateMicUI();
  }

  function startMic(side) {
    if (!SpeechRecCtor) {
      showToast("Live speech-to-text requires Google Chrome, Microsoft Edge, or Safari.");
      return;
    }
    if (state.activeMicSide === side) return;

    stopRecognition();
    stopSpeechSynthesis();

    const rec = new SpeechRecCtor();
    rec.lang = $("voiceLangSelect")?.value || "en-US";
    rec.continuous = true;
    rec.interimResults = true;

    state.recognition = rec;
    state.activeMicSide = side;
    updateMicUI();

    rec.onresult = (event) => {
      let interim = "";
      let finalChunk = "";
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const transcript = event.results[i][0].transcript;
        if (event.results[i].isFinal) {
          finalChunk += transcript + " ";
        } else {
          interim += transcript;
        }
      }
      if (side === "candidate") {
        // Cancel silence countdown as soon as the user keeps talking
        clearSilenceTimer();
        state.interimAnswer = interim.trim();
        if (finalChunk.trim()) {
          const cleaned = finalChunk.trim();
          state.spokenAnswer = state.spokenAnswer.trim()
            ? `${state.spokenAnswer.trim()} ${cleaned}`
            : cleaned;
          logVoiceEvent("candidate", cleaned, "stt");
          scheduleSilenceAutoSubmit();
        }
        updateTranscriptUI();
      } else {
        if (finalChunk.trim()) {
          const cleaned = finalChunk.trim();
          logVoiceEvent("interviewer", cleaned, "stt");
          showToast(`Interviewer spoke: "${cleaned.slice(0, 70)}"`, "info");
        }
      }
    };

    rec.onerror = (event) => {
      if (event.error === "not-allowed" || event.error === "service-not-allowed") {
        showToast("Microphone permission denied. Please allow microphone access in your browser.");
        stopRecognition();
      } else if (event.error === "no-speech") {
        // Keep calm; browser will end recognition naturally
      } else if (event.error !== "aborted") {
        showToast(`Speech error: ${event.error}`);
        stopRecognition();
      }
    };

    rec.onend = () => {
      const wasCandidate = state.activeMicSide === "candidate";
      state.recognition = null;
      state.activeMicSide = null;
      state.interimAnswer = "";
      updateTranscriptUI();
      updateMicUI();
      if (wasCandidate) scheduleSilenceAutoSubmit();
    };

    try {
      rec.start();
    } catch (err) {
      showToast(`Could not start microphone: ${err.message}`);
      stopRecognition();
    }
  }

  function toggleMic(side) {
    if (state.activeMicSide === side) {
      stopRecognition();
    } else {
      startMic(side);
    }
  }

  function renderVoiceTranscript(session) {
    const list = $("voiceTranscriptList");
    const badge = $("voiceCountBadge");
    if (!list || !badge) return;
    const logs = session?.voice_log || [];
    badge.textContent = `${logs.length} msg${logs.length === 1 ? "" : "s"}`;
    if (!logs.length) {
      list.innerHTML =
        '<p class="muted small" style="margin:0">Spoken questions from the AI assistant and your voice answers appear here automatically.</p>';
      return;
    }
    list.innerHTML = logs
      .slice(-18)
      .reverse()
      .map((entry) => {
        const isInt = entry.speaker === "interviewer";
        const label = isInt ? "AI Interviewer" : "Candidate";
        const src = (entry.source || "stt").toUpperCase();
        return `
          <div class="voice-msg ${isInt ? "interviewer" : "candidate"}">
            <div class="voice-msg-head">
              <span>${label} · ${src}</span>
              <span>${escapeHtml(formatTimeShort(entry.timestamp))}</span>
            </div>
            <div>${escapeHtml(entry.text)}</div>
          </div>
        `;
      })
      .join("");
  }

  /* ================= AI FEEDBACK & AUTO-ADVANCE ================= */

  function clearAdvanceTimer() {
    if (state.advanceTimer) {
      window.clearTimeout(state.advanceTimer);
      state.advanceTimer = null;
    }
  }

  function buildSpokenFeedback(turn, nextSession) {
    const ev = turn.evaluation;
    const score = ev.scores.overall.toFixed(1);
    if (turn.skipped) {
      return nextSession.status === "completed"
        ? "Question skipped. That concludes our interview. Let's review your final scorecard."
        : "Question skipped. Let's move on to the next question.";
    }
    const parts = [`You scored ${score} out of 10.`];
    if (ev.feedback) {
      parts.push(stripMarkdownForSpeech(ev.feedback));
    }
    if (ev.missing_concepts?.length && ev.scores.overall < 8.5) {
      parts.push(`Next time, also mention ${ev.missing_concepts[0]}.`);
    }
    if (nextSession.status === "completed") {
      parts.push("That wraps up our interview! Opening your final scorecard now.");
    } else if (nextSession.pending_question?.is_follow_up) {
      parts.push("Let's do a quick follow-up on that.");
    } else {
      parts.push("Let's move to the next question.");
    }
    return parts.join(" ");
  }

  function showFeedbackStage(turn, nextSession) {
    clearSilenceTimer();
    clearAdvanceTimer();
    stopRecognition();

    const ev = turn.evaluation;
    const sc = ev.scores.overall;
    const card = $("feedbackStageCard");
    const qCard = $("currentQuestionCard");

    qCard.classList.add("hidden");
    card.classList.remove("hidden");
    state.advancePaused = false;
    $("pauseAdvanceBtn").textContent = "Pause";

    const isDone = nextSession.status === "completed";
    $("feedbackStageTitle").textContent = isDone
      ? "Interview Complete — Final Feedback"
      : nextSession.pending_question?.is_follow_up
        ? "AI Feedback → Follow-Up Coming Up"
        : "AI Feedback → Next Question Coming Up";
    $("feedbackStageSub").textContent = "Speaking evaluation aloud…";
    const scoreBadge = $("feedbackStageScore");
    scoreBadge.textContent = `${sc.toFixed(1)} / 10`;
    scoreBadge.className = `turn-score ${scoreClass(sc)}`;
    $("feedbackStageText").innerHTML = formatInlineCode(ev.feedback);
    $("feedbackStageChips").innerHTML = [
      ...ev.matched_concepts.slice(0, 4).map((c) => `<span class="chip chip-good">✓ ${escapeHtml(c)}</span>`),
      ...ev.missing_concepts.slice(0, 2).map((c) => `<span class="chip chip-miss">+ ${escapeHtml(c)}</span>`),
    ].join("");
    $("nextNowBtn").textContent = isDone ? "View Scorecard →" : "Next Question →";
    $("autoAdvanceStatus").textContent = state.autoFlow
      ? "Automatically continuing after AI speaks…"
      : "Auto-flow paused — click Next Question when ready.";

    const proceed = () => {
      clearAdvanceTimer();
      stopSpeechSynthesis();
      card.classList.add("hidden");
      state.pendingAdvanceFn = null;
      if (isDone) {
        renderReport(nextSession);
        switchView("report");
        showToast("Interview complete! Your scorecard is ready.", "info");
      } else {
        renderInterview(nextSession, true);
      }
    };
    state.pendingAdvanceFn = proceed;

    const spokenText = buildSpokenFeedback(turn, nextSession);
    speakText(spokenText, {
      logSpeaker: "interviewer",
      logSource: "tts",
      onDone: () => {
        $("feedbackStageSub").textContent = isDone ? "Ready for scorecard" : "Ready for next question";
        if (state.autoFlow && !state.advancePaused && state.pendingAdvanceFn) {
          $("autoAdvanceStatus").textContent = isDone
            ? "Opening scorecard in 1s…"
            : "Starting next question in 1s…";
          state.advanceTimer = window.setTimeout(() => {
            if (!state.advancePaused && state.pendingAdvanceFn) {
              state.pendingAdvanceFn();
            }
          }, 1100);
        }
      },
    });
  }

  /* ================= INTEGRATED CODING IDE (CODING QUESTIONS ONLY) ================= */

  function updateIdeGutter() {
    const editor = $("codeInput");
    const gutter = $("ideGutter");
    if (!editor || !gutter) return;
    const lineCount = Math.max(1, editor.value.split("\n").length);
    const nums = [];
    for (let i = 1; i <= lineCount; i++) nums.push(i);
    gutter.textContent = nums.join("\n");
  }

  function renderCodeRunOutput(res) {
    const panel = $("ideOutputPanel");
    const statusBadge = $("ideOutputStatus");
    const runtimeEl = $("ideRuntime");
    const testsEl = $("ideTestResults");
    const stdoutEl = $("ideStdout");
    const stderrEl = $("ideStderr");

    panel.classList.remove("hidden");
    runtimeEl.textContent = res.runtime_ms != null ? `${Number(res.runtime_ms).toFixed(1)} ms` : "";
    testsEl.innerHTML = "";
    stdoutEl.classList.add("hidden");
    stderrEl.classList.add("hidden");

    if (res.mode === "tests") {
      if (res.compile_error) {
        statusBadge.textContent = res.timed_out ? "TIMEOUT" : "ERROR";
        statusBadge.className = "ide-status-badge fail";
        stderrEl.textContent = res.compile_error;
        stderrEl.classList.remove("hidden");
      } else {
        const passed = res.passed || 0;
        const total = res.total || 0;
        statusBadge.textContent = `${passed}/${total} TESTS PASSED`;
        statusBadge.className = `ide-status-badge ${passed === total && total > 0 ? "pass" : passed > 0 ? "warn" : "fail"}`;
        testsEl.innerHTML = (res.results || [])
          .map(
            (tc) => `
            <div class="ide-test-row ${tc.passed ? "pass" : "fail"}">
              <div class="ide-test-top">
                <span>${tc.passed ? "✓" : "✕"} ${escapeHtml(tc.name)}</span>
                <span class="tiny muted">${Number(tc.runtime_ms || 0).toFixed(2)} ms</span>
              </div>
              <div class="ide-test-detail">
                <div><strong>Input:</strong> ${escapeHtml(tc.input)}</div>
                <div><strong>Expected:</strong> ${escapeHtml(tc.expected)}</div>
                ${tc.error ? `<div style="color:#fca5a5"><strong>Error:</strong> ${escapeHtml(tc.error)}</div>` : `<div><strong>Actual:</strong> ${escapeHtml(tc.actual)}</div>`}
              </div>
            </div>
          `
          )
          .join("");
      }
      if (res.stdout) {
        stdoutEl.textContent = `stdout:\n${res.stdout}`;
        stdoutEl.classList.remove("hidden");
      }
      if (res.stderr && !res.compile_error) {
        stderrEl.textContent = res.stderr;
        stderrEl.classList.remove("hidden");
      }
    } else {
      statusBadge.textContent = res.timed_out
        ? "TIMEOUT"
        : res.ok
          ? "EXIT 0 · OK"
          : `EXIT ${res.exit_code}`;
      statusBadge.className = `ide-status-badge ${res.ok ? "pass" : "fail"}`;
      if (res.stdout) {
        stdoutEl.textContent = res.stdout;
        stdoutEl.classList.remove("hidden");
      }
      if (res.stderr) {
        stderrEl.textContent = res.stderr;
        stderrEl.classList.remove("hidden");
      }
      if (!res.stdout && !res.stderr) {
        stdoutEl.textContent = "(Program finished with no output)";
        stdoutEl.classList.remove("hidden");
      }
    }
  }

  async function handleRunCode(runTests) {
    const pending = state.session?.pending_question;
    if (!state.session || !pending || !isCodingTurn(pending)) return;
    const codeText = $("codeInput").value;
    if (!codeText.trim()) {
      showToast("Write some Python code in the editor first.");
      return;
    }
    if (pending.code_language === "sql" && runTests) {
      showToast("Automated runner executes Python code; SQL queries are graded by the rubric.", "info");
      return;
    }

    const btnRun = $("ideRunCodeBtn");
    const btnTest = $("ideRunTestsBtn");
    btnRun.disabled = true;
    btnTest.disabled = true;
    try {
      const res = await api(
        `/api/sessions/${encodeURIComponent(state.session.session_id)}/code/run`,
        {
          method: "POST",
          body: JSON.stringify({
            code_text: codeText,
            question_id: pending.question_id,
            stdin_text: $("ideStdin").value,
            run_tests: Boolean(runTests),
          }),
        }
      );
      if (res.mode === "tests") {
        state.lastTestResults = res;
      }
      renderCodeRunOutput(res);
    } catch (err) {
      showToast(err.message);
    } finally {
      btnRun.disabled = false;
      btnTest.disabled = false;
    }
  }

  /* ================= SETUP & INTERVIEW ROOM ================= */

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
    if (choices.includes(prev)) select.value = String(prev);
    else if (choices.includes(3)) select.value = "3";
    else if (choices.length) select.value = String(choices[choices.length - 1]);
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
    const tr = turn.code_test_results;
    const testChip =
      tr && tr.total > 0
        ? `<span class="chip ${tr.passed === tr.total ? "chip-good" : "chip-miss"}" style="margin-left:0.2rem">Tests ${tr.passed}/${tr.total}</span>`
        : "";
    const card = document.createElement("div");
    card.className = "turn-card";
    const modeChip = turn.input_mode === "code"
      ? `<span class="chip chip-code" style="margin-left:0.2rem">Coding Only</span>`
      : `<span class="chip chip-accent" style="margin-left:0.2rem">Voice Only</span>`;
    card.innerHTML = `
      <div class="turn-head">
        <div>
          <strong>Turn ${turn.turn_index} · ${escapeHtml(turn.topic)}</strong>
          <span class="chip" style="margin-left:0.4rem">${escapeHtml(tag)}</span>
          <span class="chip" style="margin-left:0.2rem">${escapeHtml(turn.difficulty)}</span>
          ${modeChip}
          ${testChip}
          ${turn.skipped ? '<span class="chip chip-miss" style="margin-left:0.2rem">Skipped</span>' : ""}
        </div>
        <span class="turn-score ${scoreClass(sc)}">${sc.toFixed(1)} / 10</span>
      </div>
      <div class="turn-body ${defaultOpen ? "" : "hidden"}">
        <div class="muted small"><strong>AI Asked:</strong> ${formatInlineCode(turn.question_text)}</div>
        <div class="turn-answer-box">${
          turn.skipped ? "<em>Question skipped</em>" : escapeHtml(turn.answer_text || "(Code submission only)")
        }</div>
        ${turn.code_text ? `<pre class="code-block">${escapeHtml(turn.code_text)}</pre>` : ""}
        <div><strong>AI Feedback:</strong> ${formatInlineCode(ev.feedback)}</div>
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

  function renderInterview(session, startNewTurn = false) {
    state.session = session;
    const isCompleted = session.status === "completed";
    $("tabInterview").disabled = isCompleted;
    $("tabReport").disabled = !isCompleted;

    $("feedbackStageCard").classList.add("hidden");

    $("sessionTitle").textContent = `${roleLabel(session.role)} · ${session.candidate_name}`;
    $("sessionSub").textContent =
      `Level: ${session.level.toUpperCase()} · Core answered: ${session.core_questions_answered} / ${session.target_questions}`;

    const mixBadge = $("sessionMixBadge");
    if (mixBadge) {
      const th = session.planned_theory_count ?? 0;
      const co = session.planned_coding_count ?? 0;
      mixBadge.textContent = co > 0 ? `${th} Theory · ${co} Coding` : `${th || session.target_questions} Theory`;
    }

    const diffBadge = $("difficultyBadge");
    diffBadge.textContent = session.current_difficulty.toUpperCase();
    diffBadge.className = `badge ${session.current_difficulty}`;

    const pct = Math.round((session.core_questions_answered / Math.max(1, session.target_questions)) * 100);
    $("progressFill").style.width = `${pct}%`;

    const timeline = $("turnTimeline");
    timeline.innerHTML = "";
    session.turns.forEach((turn, idx) => {
      timeline.appendChild(renderTurnCard(turn, idx === session.turns.length - 1 && false));
    });

    renderSideSnapshot(session);
    renderVoiceTranscript(session);

    const pending = session.pending_question;
    if (!pending) {
      $("currentQuestionCard").classList.add("hidden");
      stopQuestionTimer();
      return;
    }

    $("currentQuestionCard").classList.remove("hidden");
    const codingActive = isCodingTurn(pending);

    const typeChip = $("qTypeChip");
    typeChip.textContent = pending.is_follow_up
      ? "AI Follow-Up Probe"
      : codingActive
        ? "Coding Question"
        : "Voice Question";
    typeChip.className = `chip ${pending.is_follow_up ? "chip-followup" : codingActive ? "chip-code" : "chip-accent"}`;
    $("qTopicChip").textContent = pending.topic;
    $("qDiffChip").textContent = pending.difficulty.toUpperCase();

    const testChip = $("qTestChip");
    if (codingActive && pending.test_case_count > 0) {
      testChip.textContent = `${pending.test_case_count} Auto Tests`;
      testChip.classList.remove("hidden");
    } else {
      testChip.classList.add("hidden");
    }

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

    // STRICTLY mutually exclusive:
    // - Theory question -> ONLY Voice Q&A stage (NO coding editor!)
    // - Coding question -> ONLY Plain Blank Coding Editor (NO voice answer box!)
    $("voiceStage").classList.toggle("hidden", codingActive);
    $("codingSection").classList.toggle("hidden", !codingActive);

    if (startNewTurn) {
      stopRecognition();
      clearSilenceTimer();
      state.spokenAnswer = "";
      state.interimAnswer = "";
      state.lastTestResults = null;
      updateTranscriptUI();

      if (codingActive) {
        $("ideLangBadge").textContent = "PYTHON 3";
        $("ideEntryLabel").textContent = pending.entry_point ? `Write: ${pending.entry_point}(...)` : "plain editor";
        $("ideRunTestsBtn").classList.toggle("hidden", !(pending.test_case_count > 0 && pending.code_language === "python"));
        $("ideRunCodeBtn").classList.remove("hidden");
        $("ideOutputPanel").classList.add("hidden");
        $("ideStdin").value = "";
        // Always open as a completely blank plain editor — never pre-fill code!
        $("codeInput").value = "";
        updateIdeGutter();
        $("codeHint").textContent = pending.test_case_count > 0
          ? `Plain blank coding editor (${pending.test_case_count} auto tests). Write and run your code below.`
          : "Plain blank coding editor. Write your code below.";
        $("submitBtn").textContent = "Submit Code →";
      } else {
        $("codeInput").value = "";
        $("submitBtn").textContent = "Done Speaking & Submit →";
      }

      startQuestionTimer();

      // AI speaks the question aloud.
      // Only auto-open the candidate microphone for THEORY questions (never on coding questions!).
      if (state.autoFlow) {
        speakText(pending.prompt, {
          logSpeaker: "interviewer",
          logSource: "tts",
          onDone: () => {
            if (!codingActive && state.autoFlow && !state.busy && state.session?.pending_question?.prompt === pending.prompt) {
              if (SpeechRecCtor) {
                startMic("candidate");
              } else {
                updateMicUI();
              }
            } else {
              setAiBannerState("idle", codingActive ? "Coding Challenge — Write your solution below" : "AI Interviewer Ready");
            }
          },
        });
      } else {
        updateMicUI();
      }
    }
  }

  /* ================= REPORT VIEW ================= */

  function renderReport(session) {
    state.session = session;
    stopQuestionTimer();
    stopRecognition();
    stopSpeechSynthesis();
    clearAdvanceTimer();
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
        const tr = t.code_test_results;
        return `
          <div class="turn-card" style="margin-bottom:0.75rem">
            <div class="turn-head" style="cursor:default">
              <div>
                <strong>Turn ${t.turn_index} · ${escapeHtml(t.topic)}</strong>
                <span class="chip" style="margin-left:0.35rem">${t.is_follow_up ? "Follow-up" : "Core"}</span>
                <span class="chip" style="margin-left:0.2rem">${escapeHtml(t.difficulty)}</span>
                ${tr && tr.total > 0 ? `<span class="chip ${tr.passed === tr.total ? "chip-good" : "chip-miss"}" style="margin-left:0.2rem">Tests ${tr.passed}/${tr.total}</span>` : ""}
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
          <button class="btn btn-secondary" type="button" id="reportAnalyticsBtn">View Analytics</button>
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
    $("reportAnalyticsBtn").addEventListener("click", () => switchView("analytics"));
  }

  /* ================= PERFORMANCE ANALYTICS DASHBOARD ================= */

  function buildTrendSvg(points) {
    const w = 560;
    const h = 210;
    const padL = 36;
    const padR = 18;
    const padT = 18;
    const padB = 34;
    const plotW = w - padL - padR;
    const plotH = h - padT - padB;

    if (!points.length) {
      return `<div class="muted small" style="padding:2rem 0;text-align:center">Complete at least one interview turn to plot score trends.</div>`;
    }

    const xFor = (i) => (points.length === 1 ? padL + plotW / 2 : padL + (i / (points.length - 1)) * plotW);
    const yFor = (val) => padT + plotH - (Math.max(0, Math.min(10, val)) / 10) * plotH;

    const gridLines = [0, 2.5, 5, 7.5, 10]
      .map((tick) => {
        const y = yFor(tick);
        return `
          <line x1="${padL}" y1="${y}" x2="${w - padR}" y2="${y}" stroke="#243154" stroke-dasharray="3 4"/>
          <text x="${padL - 8}" y="${y + 4}" text-anchor="end" fill="#93a4cc" font-size="10">${tick.toFixed(1).replace(".0", "")}</text>
        `;
      })
      .join("");

    const coords = points.map((p, i) => `${xFor(i).toFixed(1)},${yFor(p.overall_score).toFixed(1)}`);
    const linePath = points.length > 1 ? `<polyline fill="none" stroke="#22d3ee" stroke-width="2.5" points="${coords.join(" ")}"/>` : "";
    const areaPath =
      points.length > 1
        ? `<polygon fill="url(#trendGrad)" points="${padL},${padT + plotH} ${coords.join(" ")} ${xFor(points.length - 1).toFixed(1)},${padT + plotH}"/>`
        : "";

    const dots = points
      .map((p, i) => {
        const cx = xFor(i);
        const cy = yFor(p.overall_score);
        const showLabel = points.length <= 10 || i === 0 || i === points.length - 1;
        return `
          <g>
            <title>${escapeHtml(p.candidate_name)} · ${escapeHtml(p.role_label)} · ${p.overall_score.toFixed(2)}/10 (${escapeHtml(p.date)})</title>
            <circle cx="${cx}" cy="${cy}" r="5" fill="#6366f1" stroke="#e8eefc" stroke-width="1.5"/>
            <text x="${cx}" y="${Math.max(12, cy - 9)}" text-anchor="middle" fill="#e2e8f0" font-size="10" font-weight="700">${p.overall_score.toFixed(1)}</text>
            ${showLabel ? `<text x="${cx}" y="${h - 10}" text-anchor="middle" fill="#93a4cc" font-size="9.5">${escapeHtml((p.date || "").slice(5) || `#${i + 1}`)}</text>` : ""}
          </g>
        `;
      })
      .join("");

    return `
      <svg viewBox="0 0 ${w} ${h}" role="img" aria-label="Interview score trend over time">
        <defs>
          <linearGradient id="trendGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#22d3ee" stop-opacity="0.32"/>
            <stop offset="100%" stop-color="#22d3ee" stop-opacity="0"/>
          </linearGradient>
        </defs>
        ${gridLines}
        ${areaPath}
        ${linePath}
        ${dots}
      </svg>
    `;
  }

  function buildRadarSvg(dims) {
    const cx = 115;
    const cy = 108;
    const maxR = 72;
    const axes = [
      { key: "accuracy", label: "Accuracy", angle: -Math.PI / 2 },
      { key: "depth", label: "Depth", angle: 0 },
      { key: "problem_solving", label: "Problem Solv.", angle: Math.PI / 2 },
      { key: "clarity", label: "Clarity", angle: Math.PI },
    ];
    const rings = [0.25, 0.5, 0.75, 1.0]
      .map((f) => {
        const pts = axes
          .map((a) => `${(cx + Math.cos(a.angle) * maxR * f).toFixed(1)},${(cy + Math.sin(a.angle) * maxR * f).toFixed(1)}`)
          .join(" ");
        return `<polygon points="${pts}" fill="none" stroke="#2a3a63" stroke-width="1"/>`;
      })
      .join("");
    const spokes = axes
      .map((a) => {
        const ex = cx + Math.cos(a.angle) * maxR;
        const ey = cy + Math.sin(a.angle) * maxR;
        const lx = cx + Math.cos(a.angle) * (maxR + 20);
        const ly = cy + Math.sin(a.angle) * (maxR + 15);
        return `
          <line x1="${cx}" y1="${cy}" x2="${ex.toFixed(1)}" y2="${ey.toFixed(1)}" stroke="#243154"/>
          <text x="${lx.toFixed(1)}" y="${(ly + 3).toFixed(1)}" text-anchor="middle" fill="#cbd5e1" font-size="10" font-weight="600">${a.label}</text>
        `;
      })
      .join("");
    const dataPts = axes
      .map((a) => {
        const val = Math.max(0, Math.min(10, Number(dims?.[a.key] ?? 0))) / 10;
        return `${(cx + Math.cos(a.angle) * maxR * val).toFixed(1)},${(cy + Math.sin(a.angle) * maxR * val).toFixed(1)}`;
      })
      .join(" ");

    return `
      <svg viewBox="0 0 230 216" role="img" aria-label="Rubric radar chart">
        ${rings}
        ${spokes}
        <polygon points="${dataPts}" fill="rgba(99,102,241,0.32)" stroke="#22d3ee" stroke-width="2"/>
      </svg>
    `;
  }

  async function loadAnalytics() {
    const container = $("analyticsContainer");
    const candSel = $("analyticsCandidateFilter");
    const roleSel = $("analyticsRoleFilter");
    const candVal = candSel.value || "";
    const roleVal = roleSel.value || "";

    container.innerHTML = '<div class="card muted small">Computing analytics…</div>';
    try {
      const qs = new URLSearchParams();
      if (candVal) qs.set("candidate", candVal);
      if (roleVal) qs.set("role", roleVal);
      const data = await api(`/api/analytics${qs.toString() ? "?" + qs.toString() : ""}`);

      const prevCand = data.filters.active_candidate;
      candSel.innerHTML =
        '<option value="">All Candidates</option>' +
        data.filters.candidates
          .map((c) => `<option value="${escapeHtml(c)}" ${c === prevCand ? "selected" : ""}>${escapeHtml(c)}</option>`)
          .join("");
      const prevRole = data.filters.active_role;
      roleSel.innerHTML =
        '<option value="">All Tracks</option>' +
        data.filters.roles
          .map((r) => `<option value="${escapeHtml(r.id)}" ${r.id === prevRole ? "selected" : ""}>${escapeHtml(r.label)}</option>`)
          .join("");

      const k = data.kpis;
      if (!k.total_sessions) {
        container.innerHTML =
          '<div class="card"><p class="muted" style="margin:0">No sessions match this filter yet. Complete a mock interview to unlock performance analytics.</p></div>';
        return;
      }

      const roleBars = data.role_breakdown
        .map(
          (r) => `
          <div class="bar-row">
            <div class="bar-label">
              <span>${escapeHtml(r.label)} <span class="muted tiny">(${r.sessions})</span></span>
              <span><strong>${r.avg_score.toFixed(1)}</strong> / 10</span>
            </div>
            <div class="bar-track"><div class="bar-fill" style="width:${Math.min(100, r.avg_score * 10)}%"></div></div>
          </div>
        `
        )
        .join("");

      const diffCols = data.difficulty_breakdown
        .map((d) => {
          const pct = Math.max(4, Math.min(100, d.avg_score * 10));
          return `
            <div class="diff-col">
              <div class="tiny" style="font-weight:700">${d.turns ? d.avg_score.toFixed(1) : "—"}</div>
              <div class="diff-col-bar ${d.difficulty}" style="height:${d.turns ? pct : 6}%"></div>
              <div class="tiny muted" style="text-transform:uppercase;font-weight:700">${d.difficulty}</div>
              <div class="tiny muted">${d.turns} turn${d.turns === 1 ? "" : "s"}</div>
            </div>
          `;
        })
        .join("");

      const recRows = Object.entries(data.recommendation_distribution)
        .map(
          ([label, count]) => `
          <div class="rec-dist-row">
            <span>${escapeHtml(label)}</span>
            <span class="chip ${count > 0 ? "chip-accent" : ""}">${count}</span>
          </div>
        `
        )
        .join("");

      const leaderboardRows = data.candidate_leaderboard
        .map(
          (c) => `
          <tr>
            <td><strong>${escapeHtml(c.candidate_name)}</strong><div class="tiny muted">${escapeHtml(c.latest_date || "—")}</div></td>
            <td>${c.sessions} (${c.completed} done)</td>
            <td><strong>${c.avg_score.toFixed(2)}</strong> / 10</td>
            <td>${c.best_score.toFixed(2)}</td>
            <td>${c.test_pass_rate_pct != null ? `${c.test_pass_rate_pct}%` : "—"}</td>
            <td>${formatSeconds(c.total_time_seconds)}</td>
            <td><span class="chip ${c.recommendation === "Strong Hire" || c.recommendation === "Hire" ? "chip-good" : "chip-accent"}">${escapeHtml(c.recommendation)}</span></td>
          </tr>
        `
        )
        .join("");

      const topicList = (items) =>
        items.length
          ? items
              .map(
                (t) => `
                <div class="bar-row">
                  <div class="bar-label">
                    <span>${escapeHtml(t.topic)} <span class="tiny muted">(${t.turns})</span></span>
                    <span><strong>${t.avg_score.toFixed(1)}</strong>/10</span>
                  </div>
                  <div class="bar-track"><div class="bar-fill" style="width:${Math.min(100, t.avg_score * 10)}%"></div></div>
                </div>
              `
              )
              .join("")
          : '<p class="muted small">Not enough data yet.</p>';

      container.innerHTML = `
        <div class="kpi-grid">
          <div class="kpi-card"><div class="kpi-val">${k.total_sessions}</div><div class="kpi-lbl">Total Sessions</div></div>
          <div class="kpi-card"><div class="kpi-val" style="color:var(--accent-2)">${k.avg_score.toFixed(2)}</div><div class="kpi-lbl">Average Score / 10</div></div>
          <div class="kpi-card"><div class="kpi-val" style="color:#86efac">${k.best_score.toFixed(2)}</div><div class="kpi-lbl">Best Session Score</div></div>
          <div class="kpi-card"><div class="kpi-val">${k.completion_rate_pct}%</div><div class="kpi-lbl">Completion Rate</div></div>
          <div class="kpi-card"><div class="kpi-val">${formatSeconds(k.avg_response_seconds)}</div><div class="kpi-lbl">Avg Response Time</div></div>
          <div class="kpi-card"><div class="kpi-val">${k.coding_test_pass_rate_pct != null ? `${k.coding_test_pass_rate_pct}%` : "—"}</div><div class="kpi-lbl">Coding Test Pass Rate</div></div>
          <div class="kpi-card"><div class="kpi-val">${k.hint_usage_rate_pct}%</div><div class="kpi-lbl">Hint Usage Rate</div></div>
          <div class="kpi-card"><div class="kpi-val">${k.voice_turns_count}</div><div class="kpi-lbl">Voice Responses</div></div>
        </div>

        <div class="report-grid">
          <div class="card chart-card">
            <h3 style="margin-top:0">Score Trend Over Time</h3>
            ${buildTrendSvg(data.score_trend)}
          </div>
          <div class="card chart-card">
            <h3 style="margin-top:0">Rubric Dimension Balance</h3>
            <div class="radar-wrap">
              ${buildRadarSvg(data.dimension_averages)}
              <div class="bars" id="analyticsRubricBars"></div>
            </div>
          </div>
        </div>

        <div class="analytics-3col">
          <div class="card">
            <h3 style="margin-top:0">By Track / Role</h3>
            <div class="bars">${roleBars || '<p class="muted small">No scored tracks yet.</p>'}</div>
          </div>
          <div class="card">
            <h3 style="margin-top:0">By Difficulty</h3>
            <div class="diff-bars">${diffCols}</div>
          </div>
          <div class="card">
            <h3 style="margin-top:0">Hiring Recommendations</h3>
            ${recRows}
          </div>
        </div>

        <div class="report-grid">
          <div class="card">
            <h3 style="margin-top:0;color:#86efac">Strongest Topics</h3>
            <div class="bars">${topicList(data.strengths_topics)}</div>
          </div>
          <div class="card">
            <h3 style="margin-top:0;color:#fde68a">Topics to Improve</h3>
            <div class="bars">${topicList(data.weak_topics)}</div>
          </div>
        </div>

        <div class="card" style="margin-bottom:1.15rem">
          <h3 style="margin-top:0">Hint Usage Impact</h3>
          <div class="report-grid" style="margin-bottom:0">
            <div class="kpi-card">
              <div class="kpi-val" style="color:#86efac">${data.hint_impact.turns_without_hints ? data.hint_impact.without_hints_avg.toFixed(2) : "—"}</div>
              <div class="kpi-lbl">Avg Score Without Hints (${data.hint_impact.turns_without_hints} turns)</div>
            </div>
            <div class="kpi-card">
              <div class="kpi-val" style="color:#fde68a">${data.hint_impact.turns_with_hints ? data.hint_impact.with_hints_avg.toFixed(2) : "—"}</div>
              <div class="kpi-lbl">Avg Score With Hints (${data.hint_impact.turns_with_hints} turns)</div>
            </div>
          </div>
        </div>

        <div class="card">
          <h3 style="margin-top:0">Candidate Leaderboard</h3>
          <div style="overflow-x:auto">
            <table class="history-table">
              <thead>
                <tr>
                  <th>Candidate</th>
                  <th>Sessions</th>
                  <th>Avg Score</th>
                  <th>Best</th>
                  <th>Code Tests</th>
                  <th>Total Time</th>
                  <th>Latest Decision</th>
                </tr>
              </thead>
              <tbody>${leaderboardRows}</tbody>
            </table>
          </div>
        </div>
      `;
      renderRubricBars($("analyticsRubricBars"), data.dimension_averages);
    } catch (err) {
      container.innerHTML = `<div class="card muted">Failed to load analytics: ${escapeHtml(err.message)}</div>`;
    }
  }

  /* ================= HISTORY VIEW ================= */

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
              switchView("interview");
              renderInterview(session, true);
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

  /* ================= SUBMISSION & BOOTSTRAP ================= */

  function setBusy(busy) {
    state.busy = busy;
    $("submitBtn").disabled = busy;
    $("skipBtn").disabled = busy;
    $("startBtn").disabled = busy;
    if (busy) {
      $("submitBtn").textContent = "Evaluating…";
    } else {
      const coding = isCodingTurn(state.session?.pending_question);
      $("submitBtn").textContent = coding
        ? "Submit Code →"
        : "Done Speaking & Submit →";
    }
  }

  async function handleSubmit(skipped = false) {
    if (!state.session || state.busy) return;
    clearSilenceTimer();
    stopRecognition();
    stopSpeechSynthesis();

    const pending = state.session.pending_question;
    const codingActive = isCodingTurn(pending);
    const answerText = codingActive ? "" : state.spokenAnswer.trim();
    const codeText = codingActive ? $("codeInput").value : "";

    if (!skipped && !answerText && !codeText.trim()) {
      showToast(
        codingActive
          ? "Please write your code in the editor first (or click Skip Question)."
          : "Please speak your answer using the microphone first (or click Skip Question)."
      );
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
          code_test_results: codingActive ? state.lastTestResults : null,
          input_mode: codingActive ? "code" : "voice",
        }),
      });
      const updated = res.session;
      const lastTurn = res.last_turn;

      // Update completed timeline & sidebar right away, then show AI spoken feedback stage
      state.session = updated;
      const timeline = $("turnTimeline");
      timeline.innerHTML = "";
      updated.turns.forEach((turn) => timeline.appendChild(renderTurnCard(turn, false)));
      renderSideSnapshot(updated);
      renderVoiceTranscript(updated);

      showFeedbackStage(lastTurn, updated);
    } catch (err) {
      showToast(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function init() {
    if (!SpeechRecCtor) {
      $("browserVoiceWarning")?.classList.remove("hidden");
    }

    document.querySelectorAll(".nav-tab").forEach((tab) => {
      tab.addEventListener("click", () => {
        if (!tab.disabled) switchView(tab.dataset.view);
      });
    });

    $("brandHome").addEventListener("click", () => switchView("setup"));
    $("refreshHistoryBtn").addEventListener("click", loadHistory);
    $("refreshAnalyticsBtn").addEventListener("click", loadAnalytics);
    $("analyticsCandidateFilter").addEventListener("change", loadAnalytics);
    $("analyticsRoleFilter").addEventListener("change", loadAnalytics);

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
        switchView("interview");
        renderInterview(session, true);
      } catch (err) {
        showToast(err.message);
      } finally {
        setBusy(false);
      }
    });

    // Coding IDE events (only active for coding questions)
    $("codeInput").addEventListener("input", updateIdeGutter);
    $("codeInput").addEventListener("scroll", () => {
      $("ideGutter").scrollTop = $("codeInput").scrollTop;
    });
    $("codeInput").addEventListener("keydown", (e) => {
      if (e.key === "Tab") {
        e.preventDefault();
        const el = e.target;
        const start = el.selectionStart;
        const end = el.selectionEnd;
        el.value = el.value.slice(0, start) + "    " + el.value.slice(end);
        el.selectionStart = el.selectionEnd = start + 4;
        updateIdeGutter();
      }
    });

    $("ideResetBtn").addEventListener("click", () => {
      $("codeInput").value = "";
      state.lastTestResults = null;
      $("ideOutputPanel").classList.add("hidden");
      updateIdeGutter();
      showToast("Editor cleared.", "info");
    });
    $("ideRunCodeBtn").addEventListener("click", () => handleRunCode(false));
    $("ideRunTestsBtn").addEventListener("click", () => handleRunCode(true));

    // Voice controls
    $("autoFlowToggle").addEventListener("change", (e) => {
      state.autoFlow = Boolean(e.target.checked);
      if (!state.autoFlow) clearSilenceTimer();
    });
    $("speakQuestionBtn").addEventListener("click", () => {
      if (state.aiSpeaking) {
        stopSpeechSynthesis();
        updateMicUI();
        return;
      }
      const promptText = state.session?.pending_question?.prompt || "";
      speakText(promptText, {
        logSpeaker: "interviewer",
        logSource: "tts",
        onDone: () => updateMicUI(),
      });
    });
    $("interviewerMicBtn").addEventListener("click", () => toggleMic("interviewer"));
    $("candidateMicBtn").addEventListener("click", () => toggleMic("candidate"));
    $("clearSpeechBtn").addEventListener("click", () => {
      clearSilenceTimer();
      state.spokenAnswer = "";
      state.interimAnswer = "";
      updateTranscriptUI();
      if (SpeechRecCtor && state.activeMicSide !== "candidate") {
        startMic("candidate");
      }
    });

    // AI Feedback Transition Card controls
    $("pauseAdvanceBtn").addEventListener("click", () => {
      state.advancePaused = !state.advancePaused;
      if (state.advancePaused) {
        clearAdvanceTimer();
        stopSpeechSynthesis();
        $("pauseAdvanceBtn").textContent = "Paused";
        $("autoAdvanceStatus").textContent = "Paused — click Next Question when ready.";
      } else {
        $("pauseAdvanceBtn").textContent = "Pause";
        if (state.pendingAdvanceFn) state.pendingAdvanceFn();
      }
    });
    $("nextNowBtn").addEventListener("click", () => {
      if (state.pendingAdvanceFn) state.pendingAdvanceFn();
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
        if (res.hint) {
          showToast("Hint revealed (small penalty applied).", "info");
          if (state.autoFlow) {
            speakText(`Here is a hint: ${res.hint}`, { logSpeaker: "interviewer", logSource: "tts" });
          }
        }
      } catch (err) {
        showToast(err.message);
      }
    });

    $("endEarlyBtn").addEventListener("click", async () => {
      if (!state.session) return;
      clearSilenceTimer();
      clearAdvanceTimer();
      stopRecognition();
      stopSpeechSynthesis();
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
