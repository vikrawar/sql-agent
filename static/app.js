(() => {
  const API_QUERY_URL = "/api/query";

  const elements = {
    form: document.getElementById("query-form"),
    questionInput: document.getElementById("question"),
    submitBtn: document.getElementById("submit"),
    statusEl: document.getElementById("status"),
    errorPanel: document.getElementById("error-panel"),
    infoPanel: document.getElementById("info-panel"),
    sqlPanel: document.getElementById("sql-panel"),
    sqlText: document.getElementById("sql-text"),
    attemptsEl: document.getElementById("attempts"),
    resultsPanel: document.getElementById("results-panel"),
    tableHead: document.getElementById("results-head"),
    tableBody: document.getElementById("results-body"),
  };
  const banners = {
    error: elements.errorPanel,
    info: elements.infoPanel,
  };

  function setHidden(el, hidden) {
    el.classList.toggle("hidden", hidden);
  }

  function setRequestInFlight(isRunning) {
    document.body.dataset.running = isRunning ? "true" : "false";
    elements.submitBtn.disabled = isRunning;
    elements.submitBtn.textContent = isRunning ? "Running" : "Run";
    elements.statusEl.textContent = isRunning ? "Running…" : "";
  }

  function clearTable() {
    elements.tableHead.innerHTML = "";
    elements.tableBody.innerHTML = "";
  }

  function clearPanels() {
    setHidden(banners.error, true);
    setHidden(banners.info, true);
    setHidden(elements.sqlPanel, true);
    setHidden(elements.resultsPanel, true);

    banners.error.textContent = "";
    banners.info.textContent = "";
    elements.sqlText.textContent = "";
    elements.attemptsEl.textContent = "";
  }

  function resetUi() {
    // Reset prior response state before each new request.
    clearPanels();
    clearTable();
  }

  function renderTable(columns, rows) {
    // Called only when API response includes tabular query results.
    const trHead = document.createElement("tr");
    for (const col of columns) {
      const th = document.createElement("th");
      th.textContent = col;
      trHead.appendChild(th);
    }
    elements.tableHead.appendChild(trHead);

    for (const row of rows) {
      const tr = document.createElement("tr");
      for (const col of columns) {
        const td = document.createElement("td");
        const value = row[col];
        td.textContent = value === null || value === undefined ? "" : String(value);
        tr.appendChild(td);
      }
      elements.tableBody.appendChild(tr);
    }
  }

  function showBanner(type, message) {
    const panel = banners[type];
    if (!panel) return;
    setHidden(panel, false);
    panel.textContent = message;
  }

  function showSql(payload) {
    setHidden(elements.sqlPanel, false);
    elements.sqlText.textContent = payload.sql_executed || "";
    elements.attemptsEl.textContent = `Attempts: ${payload.attempts}`;
  }

  function getHttpErrorDetail(response, payload) {
    if (payload && payload.detail) return JSON.stringify(payload.detail);
    return `HTTP ${response.status}`;
  }

  function isRowResult(payload) {
    return Array.isArray(payload.columns) && payload.columns.length > 0;
  }

  function isMutationMessage(payload) {
    return Boolean(payload.message) && !isRowResult(payload);
  }

  function renderSuccessfulPayload(payload) {
    showSql(payload);

    if (!payload.success) {
      showBanner("error", payload.message || "Request failed.");
      return;
    }

    if (isMutationMessage(payload)) {
      showBanner("info", payload.message);
    }

    if (isRowResult(payload)) {
      setHidden(elements.resultsPanel, false);
      renderTable(payload.columns, payload.rows || []);
    }
  }

  function submitFormFromKeyboard() {
    // Prefer native submit path with validation/submitter semantics.
    if (typeof elements.form.requestSubmit === "function") {
      // Some browsers support requestSubmit but not the submitter argument.
      // Try the full call first, then fall back to argument-less requestSubmit.
      try {
        elements.form.requestSubmit(elements.submitBtn);
      } catch (_err) {
        elements.form.requestSubmit();
      }
      return;
    }

    // Safari/legacy fallback: click submit button when available.
    if (elements.submitBtn && !elements.submitBtn.disabled) {
      elements.submitBtn.click();
      return;
    }

    // Last-resort fallback that still hits the form submit listener.
    elements.form.dispatchEvent(new Event("submit", { cancelable: true, bubbles: true }));
  }

  function handleQuestionKeydown(event) {
    // Keyboard UX: Enter submits; Shift+Enter keeps textarea newline behavior.
    const isEnter = event.key === "Enter" || event.code === "Enter" || event.code === "NumpadEnter";
    if (!isEnter) return;
    // Preserve multiline input shortcut and avoid modifier-key submits.
    if (event.shiftKey || event.altKey || event.ctrlKey || event.metaKey) return;
    // Avoid accidental submits while an IME composition is in progress.
    if (event.isComposing || event.keyCode === 229) return;

    event.preventDefault();
    submitFormFromKeyboard();
  }

  async function handleSubmit(event) {
    event.preventDefault();
    resetUi();

    const question = elements.questionInput.value.trim();
    if (!question) return;

    // Clear input immediately after capturing the outbound question payload.
    elements.questionInput.value = "";

    setRequestInFlight(true);

    try {
      const response = await fetch(API_QUERY_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question }),
      });

      const payload = await response.json().catch(() => null);
      if (!response.ok) {
        showBanner("error", getHttpErrorDetail(response, payload));
        return;
      }

      if (!payload || typeof payload !== "object") {
        showBanner("error", "Server returned an invalid response.");
        return;
      }

      renderSuccessfulPayload(payload);
    } catch (err) {
      showBanner("error", err instanceof Error ? err.message : String(err));
    } finally {
      setRequestInFlight(false);
    }
  }

  elements.questionInput.addEventListener("keydown", handleQuestionKeydown);
  elements.form.addEventListener("submit", handleSubmit);
})();
