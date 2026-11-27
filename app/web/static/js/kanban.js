(() => {
  "use strict";

  const shell = document.querySelector("[data-kanban-board]");
  if (!shell) return;
  const feedback = shell.querySelector("[data-kanban-feedback]");
  const scroller = shell.querySelector(".kanban-board");
  const columns = [...shell.querySelectorAll("[data-kanban-column]")];
  let cards = [...shell.querySelectorAll("[data-kanban-card]")];
  const filters = Object.fromEntries([...shell.querySelectorAll("[data-kanban-filter]")].map((field) => [field.dataset.kanbanFilter, field]));
  const columnToggles = [...shell.querySelectorAll("[data-kanban-column-toggle]")];
  const groupField = shell.querySelector("[data-kanban-group]");
  const sortField = shell.querySelector("[data-kanban-sort]");
  const densityField = shell.querySelector("[data-kanban-density]");
  const presetField = shell.querySelector("[data-kanban-preset-select]");
  const focusButton = shell.querySelector("[data-kanban-focus]");
  const mainColumns = columns.filter((column) => column.dataset.columnExceptional !== "true");
  const terminalColumns = columns.filter((column) => column.dataset.columnExceptional === "true");
  const transverseSources = (shell.dataset.kanbanTransverse || "").split(",").filter(Boolean);
  const loadedTransverseSources = new Set();
  const preferenceKey = `govflow:kanban:v3:${shell.dataset.preferenceKey || "anonymous"}`;
  let dragged = null;
  let checkingTransition = false;

  const presets = {
    full: mainColumns.map((column) => column.dataset.kanbanColumn),
    operation: ["triagem", "analise", "priorizacao", "planejamento", "execucao", "validacao-tecnica", "homologacao"],
    deployment: ["homologacao", "implantacao", "producao-monitoramento", "recebimento", "encerramento"],
    exceptions: [...mainColumns, ...terminalColumns].map((column) => column.dataset.kanbanColumn),
    critical: ["execucao", "validacao-tecnica", "homologacao", "implantacao", "producao-monitoramento", "recebimento", "encerramento"],
    mine: mainColumns.map((column) => column.dataset.kanbanColumn),
  };

  const announce = (message, error = false) => {
    feedback.textContent = message;
    feedback.classList.toggle("is-error", error);
  };
  const savePreferences = () => {
    const value = {
      columns: columnToggles.filter((field) => field.checked).map((field) => field.value),
      group: groupField?.value || "",
      sort: sortField?.value || "updated",
      density: densityField?.value || "comfortable",
      preset: presetField?.value || "full",
      focus: document.body.classList.contains("kanban-focus-mode"),
    };
    try { window.localStorage.setItem(preferenceKey, JSON.stringify(value)); } catch (_error) { /* Preferência visual opcional. */ }
  };
  const setFocus = (active, persist = true) => {
    document.body.classList.toggle("kanban-focus-mode", active);
    focusButton?.setAttribute("aria-pressed", String(active));
    if (focusButton) focusButton.textContent = active ? "Sair do modo foco" : "Modo foco";
    if (persist) savePreferences();
  };
  const setDensity = (density) => shell.classList.toggle("kanban-density-compact", density === "compact");
  const setColumns = (visible) => {
    const selected = new Set(visible);
    columnToggles.forEach((field) => { field.checked = selected.has(field.value); });
    columns.forEach((column) => {
      const isSelected = selected.has(column.dataset.kanbanColumn);
      column.dataset.selected = String(isSelected);
      column.hidden = !isSelected;
    });
  };
  const clearTargets = () => shell.querySelectorAll(".is-drop-target, .is-drop-forbidden").forEach((column) => column.classList.remove("is-drop-target", "is-drop-forbidden"));
  const formatDates = (scope) => scope.querySelectorAll("[data-kanban-date]").forEach((element) => {
    const raw = element.textContent.trim();
    if (!/^\d{4}-\d{2}-\d{2}$/.test(raw)) return;
    const [year, month, day] = raw.split("-");
    element.textContent = `${day}/${month}/${year}`;
  });
  const syncCatalog = (field, values) => {
    if (!field) return;
    const known = new Set([...field.options].map((option) => option.value));
    [...new Set(values.filter((value) => value && !value.startsWith("Não inform") && !known.has(value)))]
      .sort((left, right) => left.localeCompare(right, "pt-BR"))
      .forEach((value) => field.add(new Option(value, value)));
  };
  const refreshCatalogs = () => {
    syncCatalog(filters.area, cards.map((card) => card.dataset.area));
    syncCatalog(filters.risk, cards.map((card) => card.dataset.risk));
  };
  const columnUrl = (column) => {
    const query = new URLSearchParams(window.location.search);
    query.delete("page");
    query.delete("view");
    query.set("column", column.dataset.kanbanColumn);
    query.set("page", "1");
    return `/demands/kanban-column?${query}`;
  };
  const setColumnMore = (column, nextUrl) => {
    column.querySelector("[data-kanban-column-more]")?.remove();
    if (!nextUrl) return;
    const button = document.createElement("button");
    button.type = "button";
    button.className = "kanban-column-more";
    button.dataset.kanbanColumnMore = "";
    button.dataset.nextUrl = nextUrl;
    button.textContent = "Carregar mais nesta etapa";
    button.addEventListener("click", () => loadColumn(column, button.dataset.nextUrl, false));
    column.querySelector("[data-kanban-card-list]")?.insertAdjacentElement("beforeend", button);
  };
  const loadColumn = async (column, url = columnUrl(column), replace = true) => {
    if (column.dataset.loading === "true" || (replace && column.dataset.lazyLoaded === "true")) return;
    const horizontalPosition = scroller.scrollLeft;
    const button = column.querySelector("[data-kanban-column-more]");
    column.dataset.loading = "true";
    column.setAttribute("aria-busy", "true");
    column.classList.add("is-loading");
    if (button) { button.disabled = true; button.textContent = "Carregando…"; }
    try {
      const response = await fetch(url, { headers: { Accept: "text/html" } });
      if (!response.ok) throw new Error("Não foi possível carregar esta etapa do Kanban.");
      const documentFragment = new DOMParser().parseFromString(await response.text(), "text/html");
      const fragment = documentFragment.querySelector("[data-kanban-column-fragment]");
      if (!fragment) throw new Error("O servidor não retornou uma coluna válida do Kanban.");
      const list = column.querySelector("[data-kanban-card-list]");
      if (replace) {
        const removedIds = new Set([...list.querySelectorAll("[data-kanban-card]")].map((card) => card.dataset.issueId));
        list.querySelectorAll("[data-kanban-card]").forEach((card) => card.remove());
        cards = cards.filter((card) => !removedIds.has(card.dataset.issueId));
      }
      let inserted = 0;
      [...fragment.querySelectorAll("[data-kanban-card]")].forEach((card) => {
        if (cards.some((current) => current.dataset.issueId === card.dataset.issueId)) return;
        list.insertAdjacentElement("beforeend", card);
        cards.push(card);
        initializeCard(card);
        inserted += 1;
      });
      column.dataset.lazyLoaded = "true";
      column.dataset.total = fragment.dataset.total || String(inserted);
      setColumnMore(column, fragment.dataset.nextUrl || "");
      formatDates(column);
      refreshCatalogs();
      applyFilters();
      scroller.scrollLeft = horizontalPosition;
    } catch (error) {
      if (button) { button.disabled = false; button.textContent = "Tentar novamente"; }
      announce(error instanceof Error ? error.message : "Falha ao carregar a etapa.", true);
      scroller.scrollLeft = horizontalPosition;
    } finally {
      column.dataset.loading = "false";
      column.removeAttribute("aria-busy");
      column.classList.remove("is-loading");
    }
  };
  const hydrateColumns = async (targets) => {
    for (let offset = 0; offset < targets.length; offset += 3) {
      await Promise.allSettled(targets.slice(offset, offset + 3).map((column) => loadColumn(column)));
    }
  };
  const transverseUrl = (source) => {
    const query = new URLSearchParams(window.location.search);
    query.delete("page");
    query.delete("view");
    query.set("column", source);
    query.set("page", "1");
    return `/demands/kanban-column?${query}`;
  };
  const setTransverseMore = (source, targetColumn, nextUrl) => {
    shell.querySelector(`[data-kanban-transverse-more="${source}"]`)?.remove();
    if (!nextUrl || !targetColumn) return;
    const button = document.createElement("button");
    button.type = "button";
    button.className = "kanban-column-more";
    button.dataset.kanbanTransverseMore = source;
    button.textContent = "Carregar mais pendências desta etapa";
    button.addEventListener("click", () => loadTransverse(source, nextUrl, false));
    targetColumn.querySelector("[data-kanban-card-list]")?.insertAdjacentElement("beforeend", button);
  };
  const loadTransverse = async (source, url = transverseUrl(source), firstPage = true) => {
    if (firstPage && loadedTransverseSources.has(source)) return;
    const horizontalPosition = scroller.scrollLeft;
    try {
      const response = await fetch(url, { headers: { Accept: "text/html" } });
      if (!response.ok) throw new Error("Não foi possível carregar os estados operacionais do Kanban.");
      const documentFragment = new DOMParser().parseFromString(await response.text(), "text/html");
      const fragment = documentFragment.querySelector("[data-kanban-column-fragment]");
      if (!fragment) throw new Error("O servidor não retornou estados operacionais válidos.");
      let lastTarget = null;
      [...fragment.querySelectorAll("[data-kanban-card]")].forEach((card) => {
        const targetColumn = shell.querySelector(`[data-kanban-column="${card.dataset.column}"]`);
        const list = targetColumn?.querySelector("[data-kanban-card-list]");
        if (!list || cards.some((current) => current.dataset.issueId === card.dataset.issueId)) return;
        list.insertAdjacentElement("beforeend", card);
        cards.push(card);
        initializeCard(card);
        lastTarget = targetColumn;
      });
      loadedTransverseSources.add(source);
      setTransverseMore(source, lastTarget, fragment.dataset.nextUrl || "");
      formatDates(shell);
      refreshCatalogs();
      applyFilters();
      scroller.scrollLeft = horizontalPosition;
    } catch (error) {
      announce(error instanceof Error ? error.message : "Falha ao carregar estados operacionais.", true);
      scroller.scrollLeft = horizontalPosition;
    }
  };
  const hydrateTransverse = () => Promise.allSettled(transverseSources.map((source) => loadTransverse(source)));
  const isOverdue = (card) => {
    const raw = card.dataset.dueDate || "";
    return /^\d{4}-\d{2}-\d{2}$/.test(raw) && new Date(`${raw}T23:59:59`) < new Date() && card.dataset.column !== "encerramento";
  };
  const priorityRank = (value) => ({ urgentíssima: 0, urgente: 0, alta: 1, normal: 2, média: 2, baixa: 3 }[value.toLocaleLowerCase("pt-BR")] ?? 4);
  const elapsedMinutes = (value) => {
    const match = String(value || "").match(/(\d+)\s*(d|h|min)/);
    return match ? Number(match[1]) * ({ d: 1440, h: 60, min: 1 }[match[2]] || 1) : 0;
  };
  const sortValue = (card) => {
    if (sortField?.value === "priority") return priorityRank(card.dataset.priority || "");
    if (sortField?.value === "due") return Date.parse(card.dataset.dueDate || "9999-12-31") || Number.MAX_SAFE_INTEGER;
    if (sortField?.value === "time") return -elapsedMinutes(card.dataset.timeInState);
    return -(Date.parse(card.dataset.updated || "1970-01-01") || 0);
  };
  const groupValue = (card) => groupField?.value ? (card.dataset[groupField.value] || "Não informado") : "";
  const applyLayout = () => {
    shell.querySelectorAll(".kanban-group-label").forEach((label) => label.remove());
    columns.forEach((column) => {
      const list = column.querySelector("[data-kanban-card-list]");
      const visible = [...list.querySelectorAll("[data-kanban-card]")].filter((card) => !card.hidden);
      visible.sort((left, right) => groupValue(left).localeCompare(groupValue(right), "pt-BR") || sortValue(left) - sortValue(right) || Number(left.dataset.issueId) - Number(right.dataset.issueId));
      let order = 1;
      let previousGroup = null;
      visible.forEach((card) => {
        const group = groupValue(card);
        if (group && group !== previousGroup) {
          const label = document.createElement("div");
          label.className = "kanban-group-label";
          label.textContent = group;
          label.style.order = String(order++);
          list.insertAdjacentElement("afterbegin", label);
          previousGroup = group;
        }
        card.style.order = String(order++);
      });
      const empty = list.querySelector(".kanban-empty");
      if (empty) empty.hidden = visible.length > 0;
    });
  };
  const applyFilters = () => {
    const exceptionalPreset = presetField?.value === "exceptions";
    const terminalKeys = new Set(terminalColumns.map((column) => column.dataset.kanbanColumn));
    cards.forEach((card) => {
      const visible = (!filters.stage?.value || card.dataset.column === filters.stage.value)
        && (!filters.area?.value || card.dataset.area === filters.area.value)
        && (!filters.risk?.value || card.dataset.risk === filters.risk.value)
        && (!filters.gate?.value || card.dataset.gate === filters.gate.value)
        && (!filters.gateState?.value || card.dataset.gateState === filters.gateState.value)
        && (!filters.blocked?.checked || card.dataset.blocked === "true")
        && (!filters.overdue?.checked || isOverdue(card))
        && (!filters.pending?.checked || card.dataset.pending === "true")
        && (!filters.unassigned?.checked || card.dataset.unassigned === "true")
        && (!filters.myWork?.checked || card.dataset.myWork === "true")
        && (!exceptionalPreset || Boolean(card.dataset.operationalState) || terminalKeys.has(card.dataset.column));
      card.hidden = !visible;
    });
    columns.forEach((column) => {
      const visibleCards = [...column.querySelectorAll("[data-kanban-card]")].filter((card) => !card.hidden);
      const counter = column.querySelector(".kanban-count");
      counter.textContent = String(visibleCards.length);
      counter.setAttribute("aria-label", `${visibleCards.length} demanda(s)`);
      const selected = column.dataset.selected !== "false";
      column.hidden = !selected || (exceptionalPreset && visibleCards.length === 0);
    });
    applyLayout();
    announce(`${cards.filter((card) => !card.hidden).length} demanda(s) visível(is) no quadro.`);
  };
  const initializeCard = (card) => {
    card.addEventListener("dragstart", (event) => {
      if (event.target.closest("[data-kanban-actions]")) {
        event.preventDefault();
        return;
      }
      dragged = card;
      card.classList.add("is-dragging");
      event.dataTransfer.effectAllowed = "move";
      event.dataTransfer.setData("text/plain", card.dataset.issueId);
      announce(`Movendo a demanda #${card.dataset.issueId}. Escolha uma etapa permitida.`);
    });
    card.addEventListener("dragend", () => {
      card.classList.remove("is-dragging");
      clearTargets();
      dragged = null;
    });
  };

  Object.values(filters).forEach((field) => field?.addEventListener("change", () => {
    const exceptional = terminalColumns.find((column) => column.dataset.kanbanColumn === filters.stage?.value);
    if (exceptional) loadColumn(exceptional);
    applyFilters();
  }));
  groupField?.addEventListener("change", () => { applyLayout(); savePreferences(); });
  sortField?.addEventListener("change", () => { applyLayout(); savePreferences(); });
  densityField?.addEventListener("change", () => { setDensity(densityField.value); savePreferences(); });
  focusButton?.addEventListener("click", () => setFocus(!document.body.classList.contains("kanban-focus-mode")));
  columnToggles.forEach((field) => field.addEventListener("change", () => {
    setColumns(columnToggles.filter((item) => item.checked).map((item) => item.value));
    if (field.checked) {
      const column = terminalColumns.find((item) => item.dataset.kanbanColumn === field.value);
      if (column) loadColumn(column);
    }
    savePreferences();
  }));
  shell.querySelector("[data-kanban-columns-all]")?.addEventListener("click", () => { setColumns(presets.full); if (presetField) presetField.value = "full"; savePreferences(); });
  shell.querySelectorAll("[data-kanban-quick]").forEach((button) => button.addEventListener("click", () => {
    const field = filters[button.dataset.kanbanQuick];
    if (!field) return;
    field.checked = !field.checked;
    button.classList.toggle("is-active", field.checked);
    applyFilters();
  }));
  presetField?.addEventListener("change", () => {
    const preset = presetField.value;
    setColumns(presets[preset] || presets.full);
    Object.values(filters).forEach((field) => { if (field.type === "checkbox") field.checked = false; else field.value = ""; });
    if (preset === "critical") filters.gateState.value = "blocked";
    if (preset === "mine") { filters.pending.checked = true; filters.myWork.checked = true; }
    if (preset === "exceptions") hydrateColumns(terminalColumns);
    applyFilters();
    savePreferences();
  });
  shell.querySelector("[data-kanban-clear]")?.addEventListener("click", () => {
    Object.values(filters).forEach((field) => { if (field.type === "checkbox") field.checked = false; else field.value = ""; });
    shell.querySelectorAll("[data-kanban-quick]").forEach((button) => button.classList.remove("is-active"));
    applyFilters();
  });

  try {
    const saved = JSON.parse(window.localStorage.getItem(preferenceKey) || "null");
    if (saved?.columns?.length) setColumns(saved.columns); else setColumns(presets.full);
    if (groupField && saved?.group !== undefined) groupField.value = saved.group;
    if (sortField && saved?.sort) sortField.value = saved.sort;
    if (densityField && saved?.density) densityField.value = saved.density;
    if (presetField && saved?.preset && [...presetField.options].some((option) => option.value === saved.preset)) presetField.value = saved.preset;
    setDensity(densityField?.value || "comfortable");
    setFocus(Boolean(saved?.focus), false);
  } catch (_error) { setColumns(presets.full); }

  columns.forEach((column) => {
    const targetState = column.dataset.kanbanColumn;
    const targetLabel = column.dataset.columnLabel;
    const permittedBySnapshot = () => (dragged?.dataset.allowedTargets || "").split(",").filter(Boolean).includes(targetState);
    column.addEventListener("dragover", (event) => {
      if (checkingTransition || !dragged || dragged.dataset.column === targetState) return;
      event.preventDefault();
      const permitted = permittedBySnapshot();
      event.dataTransfer.dropEffect = permitted ? "move" : "none";
      column.classList.toggle("is-drop-target", permitted);
      column.classList.toggle("is-drop-forbidden", !permitted);
    });
    column.addEventListener("dragleave", (event) => { if (!column.contains(event.relatedTarget)) column.classList.remove("is-drop-target", "is-drop-forbidden"); });
    column.addEventListener("drop", async (event) => {
      event.preventDefault();
      clearTargets();
      if (checkingTransition || !dragged || dragged.dataset.column === targetState) return;
      const card = dragged;
      if (!permittedBySnapshot()) {
        card.classList.add("is-rejected");
        window.setTimeout(() => card.classList.remove("is-rejected"), 450);
        announce(`A transição para ${targetLabel} não está disponível para o status, papel ou responsabilidade atual.`, true);
        return;
      }
      checkingTransition = true;
      announce(`Confirmando status, permissão e gate da demanda #${card.dataset.issueId}…`);
      try {
        const query = new URLSearchParams({ target: targetState, from_status: card.dataset.status, from_updated_on: card.dataset.updated });
        const response = await fetch(`/api/demands/${card.dataset.issueId}/kanban-transition?${query}`, { headers: { Accept: "application/json" } });
        const payload = await response.json();
        if (!response.ok || !payload.ok) {
          const details = Array.isArray(payload.details) ? ` ${payload.details.join(" ")}` : "";
          throw new Error(`${payload.message || payload.detail || "Movimentação rejeitada."}${details}`);
        }
        announce(payload.message);
        window.location.assign(payload.url);
      } catch (error) {
        card.classList.add("is-rejected");
        window.setTimeout(() => card.classList.remove("is-rejected"), 450);
        announce(error instanceof Error ? error.message : "Não foi possível validar a movimentação no Redmine.", true);
      } finally {
        checkingTransition = false;
      }
    });
  });

  formatDates(shell);
  cards.forEach(initializeCard);
  refreshCatalogs();
  applyFilters();
  hydrateColumns(mainColumns).then(hydrateTransverse);
  if (presetField?.value === "exceptions") hydrateColumns(terminalColumns);
})();
