(() => {
  "use strict";

  const form = document.querySelector("#demand-wizard");
  if (!form) return;

  const AUTOSAVE_KEY = "govflow-demand-autosave-v1";
  const DRAFT_KEY = "govflow-demand-draft";
  const steps = [...form.querySelectorAll("fieldset[data-step]")];
  const stepperItems = [...document.querySelectorAll("[data-stepper-item]")];
  const previousButton = form.querySelector("[data-previous]");
  const nextButton = form.querySelector("[data-next]");
  const startButton = form.querySelector("[data-start]");
  const submitButton = form.querySelector("[data-submit]");
  const progress = document.querySelector("#wizard-progress");
  const status = document.querySelector("#wizard-step-status");
  const summary = document.querySelector("#wizard-summary");
  const lastStep = steps.length - 1;
  form.dataset.projectCompatible = String(
    Boolean(form.elements.project_id.value && form.elements.tracker_id.value),
  );
  let currentStep = initialStep(form.dataset.serverErrorStep);
  let dirty = false;
  let submitting = false;
  let autosaveTimer;
  let pendingNavigation = "";

  function clampStep(step) {
    return Math.min(lastStep, Math.max(0, step));
  }

  function initialStep(serverErrorStep) {
    const candidate = Number.parseInt(serverErrorStep, 10) - 1;
    return Number.isNaN(candidate) ? 0 : clampStep(candidate);
  }

  function setStep(step) {
    currentStep = clampStep(step);
    form.querySelector('[name="wizard_step"]').value = String(currentStep + 1);
    steps.forEach((fieldset, index) => {
      fieldset.hidden = index !== currentStep;
    });
    updateStepper();
    updateActions();
    updateProgress();
    renderCompleteness();
    renderQualityAlerts();
    if (currentStep === lastStep) renderSummary();
    document.dispatchEvent(
      new CustomEvent("govflow:wizard-step", { detail: currentStep + 1 }),
    );
  }

  function updateStepper() {
    stepperItems.forEach((item, index) => {
      const isCurrent = index === currentStep;
      item.classList.toggle("active", isCurrent);
      item.classList.toggle("completed", index < currentStep);
      item.classList.toggle("pending", index > currentStep);
      item.removeAttribute("aria-current");
      if (isCurrent) item.setAttribute("aria-current", "step");
    });
  }

  function updateActions() {
    const isFirst = currentStep === 0;
    const isLast = currentStep === lastStep;
    previousButton.hidden = isFirst;
    previousButton.disabled = isFirst;
    startButton.hidden = isFirst;
    startButton.disabled = isFirst;
    nextButton.hidden = isLast;
    nextButton.disabled = isLast;
    submitButton.hidden = !isLast;
    submitButton.disabled = !isLast || !allStepsValid();
  }

  function updateProgress() {
    const stepNumber = currentStep + 1;
    progress.value = stepNumber;
    progress.textContent = `Etapa ${stepNumber} de ${steps.length}`;
    status.textContent = `Etapa ${stepNumber} de ${steps.length}`;
  }

  function fieldValue(name) {
    return form.elements[name]?.value?.trim() || "Não informado";
  }

  function selectedLabel(name) {
    const field = form.elements[name];
    const option = field?.selectedOptions?.[0];
    return option?.value ? option.textContent.trim() : "Não informado";
  }

  function summaryCard(title, fields) {
    const section = document.createElement("section");
    section.className = "card";
    const heading = document.createElement("h3");
    heading.textContent = title;
    section.append(heading);
    fields.forEach(({
      name,
      label,
      select = false,
      multiline = false,
      value = null,
    }) => {
      const row = document.createElement("p");
      const key = document.createElement("strong");
      const content = document.createElement("span");
      key.textContent = `${label}: `;
      content.textContent = value || (select ? selectedLabel(name) : fieldValue(name));
      if (multiline) content.className = "preserve-lines";
      row.append(key, content);
      section.append(row);
    });
    return section;
  }

  function renderSummary() {
    summary.replaceChildren(
      summaryCard("Origem", [
        { name: "requester_area", label: "Área Solicitante" },
        { name: "sistema", label: "Sistema ou Produto" },
        { name: "requester", label: "Solicitante", select: true },
        { name: "project_id", label: "Projeto", select: true },
      ]),
      summaryCard("Problema", [
        { name: "title", label: "Título" },
        { name: "description", label: "Problema atual", multiline: true },
        { name: "current_situation", label: "Situação existente", multiline: true },
        { name: "affected_people", label: "Pessoas afetadas", multiline: true },
      ]),
      summaryCard("Resultado esperado", [
        { name: "objetivo", label: "Objetivo", multiline: true },
        { name: "beneficio_esperado", label: "Benefício esperado", multiline: true },
        { name: "urgencia", label: "Urgência", select: true },
        { name: "risk", label: "Risco", select: true },
      ]),
      summaryCard("Classificação", [
        { name: "tracker_id", label: "Tipo de registro", value: "Demanda" },
        { name: "priority_id", label: "Prioridade", select: true },
        { name: "assigned_to_id", label: "Responsável", select: true },
        { name: "due_date", label: "Data desejada para atendimento" },
      ]),
      summaryCard("Evidências", [
        { name: "evidence", label: "Referências", multiline: true },
      ]),
    );
    renderQualityAlerts(document.querySelector("#review-alerts"), true);
  }

  function setFieldError(field, message) {
    const label = field.closest("label") || field.parentElement;
    let output = label.querySelector("[data-client-error]");
    if (!output) {
      output = document.createElement("span");
      output.className = "field-error";
      output.dataset.clientError = "";
      output.id = `${field.name}-client-error`;
      label.append(output);
    }
    output.textContent = message;
    output.hidden = !message;
    field.toggleAttribute("aria-invalid", Boolean(message));
    if (message) field.setAttribute("aria-describedby", output.id);
  }

  function semanticError(field) {
    const value = field.value.trim();
    const generic = /^(teste|test|asdf|xxx+|n\/a|não informado|melhoria|sistema)$/i;
    if (generic.test(value)) return "Informe um conteúdo específico para esta demanda.";
    if (field.name === "title" && value.length < 12) {
      return "Use um título com pelo menos 12 caracteres.";
    }
    if (field.name === "description" && value.length < 40) {
      return "Descreva o problema com mais detalhes.";
    }
    if (field.name === "objetivo" && value.length < 25) {
      return "Explique o resultado esperado com mais detalhes.";
    }
    return "";
  }

  function validateField(field) {
    let message = "";
    if (!field.checkValidity()) message = field.validationMessage;
    if (!message && ["title", "description", "objetivo"].includes(field.name)) {
      message = semanticError(field);
    }
    setFieldError(field, message);
    return !message;
  }

  function validateCurrentStep() {
    const fields = [...steps[currentStep].querySelectorAll("input, select, textarea")];
    const invalid = fields.filter((field) => !validateField(field));
    const project = form.elements.project_id;
    if (
      currentStep === 0
      && project.value
      && form.dataset.projectCompatible === "false"
    ) {
      setFieldError(
        project,
        "Não foi possível confirmar o tracker Demanda para este projeto.",
      );
      invalid.push(project);
    }
    if (invalid.length) {
      document.querySelector("#action-missing").textContent =
        `Há ${invalid.length} campo(s) que precisam de revisão.`;
      invalid[0].focus();
      return false;
    }
    return true;
  }

  function fieldIsValid(field) {
    if (!field.checkValidity()) return false;
    if (["title", "description", "objetivo"].includes(field.name)) {
      return !semanticError(field);
    }
    return true;
  }

  function allStepsValid() {
    const fields = [...form.querySelectorAll("input, select, textarea")];
    return fields.every(fieldIsValid)
      && form.dataset.projectCompatible !== "false";
  }

  function validateAllSteps() {
    const fields = [...form.querySelectorAll("input, select, textarea")];
    const invalid = fields.filter((field) => !validateField(field));
    const project = form.elements.project_id;
    if (project.value && form.dataset.projectCompatible === "false") {
      setFieldError(
        project,
        "Não foi possível confirmar o tracker Demanda para este projeto.",
      );
      invalid.push(project);
    }
    if (!invalid.length) return true;
    const invalidStep = steps.findIndex((step) => step.contains(invalid[0]));
    if (invalidStep >= 0) setStep(invalidStep);
    document.querySelector("#action-missing").textContent =
      `Há ${invalid.length} campo(s) que precisam de revisão.`;
    invalid[0].focus();
    return false;
  }

  function nextStep() {
    if (currentStep >= lastStep || !validateCurrentStep()) return;
    setStep(currentStep + 1);
  }

  function previousStep() {
    if (currentStep <= 0) return;
    setStep(currentStep - 1);
  }

  function serializeForm() {
    const values = {};
    new FormData(form).forEach((value, key) => {
      if (typeof value === "string") values[key] = value;
    });
    return { values, currentStep, savedAt: new Date().toISOString() };
  }

  function restoreValues(record) {
    if (!record?.values) return;
    Object.entries(record.values).forEach(([name, value]) => {
      const field = form.elements[name];
      if (field && field.type !== "file" && name !== "tracker_id") {
        field.value = value;
      }
    });
    currentStep = clampStep(Number(record.currentStep) || 0);
  }

  function autosave() {
    sessionStorage.setItem(AUTOSAVE_KEY, JSON.stringify(serializeForm()));
  }

  function scheduleAutosave() {
    clearTimeout(autosaveTimer);
    autosaveTimer = window.setTimeout(autosave, 400);
  }

  async function saveDraft() {
    const draft = serializeForm();
    localStorage.setItem(DRAFT_KEY, JSON.stringify(draft));
    sessionStorage.setItem(AUTOSAVE_KEY, JSON.stringify(draft));
    try {
      const response = await fetch("/api/demand-drafts", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify({ ...draft, draftId: form.dataset.draftId || null }),
      });
      if (!response.ok || !response.headers.get("content-type")?.includes("application/json")) {
        throw new Error("draft-unavailable");
      }
      const result = await response.json();
      form.dataset.draftId = result.draft_id;
      form.querySelector('[name="draft_id"]').value = result.draft_id;
      dirty = false;
      document.querySelector("#action-missing").textContent =
        "Rascunho salvo no GovFlow. Arquivos devem ser selecionados novamente.";
      return true;
    } catch (_error) {
      document.querySelector("#action-missing").textContent =
        "Não foi possível salvar no GovFlow; a recuperação temporária foi mantida neste navegador.";
      return false;
    }
  }

  function restoreAutosave() {
    if (form.dataset.hasServerData === "true") return;
    try {
      restoreValues(JSON.parse(sessionStorage.getItem(AUTOSAVE_KEY)));
    } catch (_error) {
      sessionStorage.removeItem(AUTOSAVE_KEY);
    }
  }

  function handleFormInput(event) {
    dirty = true;
    validateField(event.target);
    scheduleAutosave();
    renderQualityAlerts();
    renderCompleteness();
    updateActions();
  }

  function updateCharacterCounter(field) {
    const output = field.closest("label")?.querySelector("[data-count-output]");
    if (output) output.textContent = `${field.value.length} caracteres`;
  }

  function qualityAlerts(step = currentStep, consolidated = false) {
    const alerts = [];
    if ((consolidated || step === 1) && form.elements.description.value.trim().length < 40) {
      alerts.push("Contexto insuficiente: descreva situação, pessoas afetadas e impacto.");
    }
    if ((consolidated || step === 2) && form.elements.objetivo.value.trim().length < 25) {
      alerts.push("Objetivo muito curto: informe um resultado verificável.");
    }
    const urgency = form.elements.urgencia.value;
    if ((consolidated || step === 2) && ["Alta", "Urgente"].includes(urgency)
      && form.elements.urgency_justification.value.trim().length < 20) {
      alerts.push("Urgência elevada sem justificativa suficiente.");
    }
    if ((consolidated || step === 4) && !form.elements.evidence.value.trim()) {
      alerts.push("Ausência de evidência ou referência.");
    }
    return alerts;
  }

  function renderQualityAlerts(
    target = document.querySelector("#quality-alerts"),
    consolidated = false,
  ) {
    if (!target) return;
    const alerts = qualityAlerts(currentStep, consolidated);
    target.replaceChildren();
    alerts.forEach((message) => {
      const item = document.createElement("li");
      item.className = "quality-warning";
      item.textContent = message;
      target.append(item);
    });
  }

  function renderCompleteness() {
    const target = document.querySelector("#wizard-completeness");
    if (!target) return;
    const checksByStep = [
      [
        [fieldValue("requester_area") !== "Não informado", "Área informada", "Informe a área solicitante"],
        [fieldValue("sistema") !== "Não informado", "Sistema informado", "Informe o sistema ou produto"],
        [fieldValue("requester") !== "Não informado", "Solicitante informado", "Selecione o solicitante"],
        [form.dataset.projectCompatible === "true", "Projeto habilitado", "Selecione um projeto habilitado"],
      ],
      [
        [fieldValue("title").length >= 12, "Título objetivo", "Informe um título mais específico"],
        [form.elements.description.value.trim().length >= 40, "Problema contextualizado", "Problema precisa de mais contexto"],
      ],
      [
        [form.elements.objetivo.value.trim().length >= 25, "Objetivo adequado", "Objetivo precisa explicar o resultado"],
        [Boolean(form.elements.benefit_type.value), "Benefício classificado", "Classifique o benefício"],
      ],
      [
        [Boolean(form.elements.priority_id.value), "Prioridade informada", "Prioridade padrão será aplicada"],
        [Boolean(form.elements.technical_context.value.trim()), "Contexto técnico informado", "Contexto técnico opcional não informado"],
      ],
      [
        [Boolean(form.elements.evidence.value.trim()), "Evidências informadas", "Evidências opcionais não informadas"],
      ],
    ];
    const checks = currentStep === lastStep
      ? checksByStep.flat()
      : checksByStep[currentStep] || [];
    target.replaceChildren(...checks.map(([ok, yes, no]) => {
      const item = document.createElement("li");
      item.className = ok ? "quality-ok" : "quality-warning";
      item.textContent = ok ? yes : no;
      return item;
    }));
    const complete = checks.filter(([ok]) => ok).length;
    document.querySelector("#completion-summary").textContent =
      `${complete} de ${checks.length} critérios desta etapa atendidos`;
  }

  function openLeaveDialog(url) {
    pendingNavigation = url;
    document.querySelector("#wizard-leave-dialog")?.showModal();
  }

  function configureNavigationGuard() {
    document.addEventListener("click", (event) => {
      const link = event.target.closest("a[href]");
      if (!link || !dirty || link.target === "_blank") return;
      event.preventDefault();
      openLeaveDialog(link.href);
    });
    window.addEventListener("beforeunload", (event) => {
      if (!dirty || submitting) return;
      event.preventDefault();
      event.returnValue = "";
    });
    document.querySelector("[data-stay]")?.addEventListener("click", () => {
      document.querySelector("#wizard-leave-dialog")?.close();
    });
    document.querySelector("[data-save-and-leave]")?.addEventListener("click", async () => {
      if (await saveDraft()) window.location.assign(pendingNavigation);
    });
    document.querySelector("[data-leave]")?.addEventListener("click", () => {
      dirty = false;
      window.location.assign(pendingNavigation);
    });
  }

  function configureDialogs() {
    const help = document.querySelector("#wizard-help-dialog");
    const examples = document.querySelector("#wizard-example-dialog");
    const openDialog = (dialog) => {
      if (typeof dialog?.showModal === "function") dialog.showModal();
      else dialog?.setAttribute("open", "");
    };
    const closeDialog = (dialog) => {
      if (typeof dialog?.close === "function") dialog.close();
      else dialog?.removeAttribute("open");
    };
    document.querySelectorAll("[data-wizard-help-open]").forEach((button) => {
      button.addEventListener("click", () => openDialog(help));
    });
    document.querySelector("[data-help-close]")?.addEventListener(
      "click",
      () => closeDialog(help),
    );
    document.querySelector("[data-example-open]")?.addEventListener(
      "click",
      () => openDialog(examples),
    );
    document.querySelector("[data-fill-example]")?.addEventListener(
      "click",
      () => openDialog(examples),
    );
    document.querySelector("[data-example-close]")?.addEventListener(
      "click",
      () => closeDialog(examples),
    );
  }

  function configureCoach() {
    const coach = document.querySelector(".wizard-coach");
    if (!coach) return;
    const content = [
      ["Origem", "Identifique a área, a pessoa e o produto relacionados à necessidade.", "Superintendência de Licenciamento · Ana Souza · SGLA."],
      ["Problema", "Descreva fatos, pessoas afetadas e impacto antes de sugerir tecnologia.", "A equipe consolida três planilhas diariamente, levando duas horas."],
      ["Resultado esperado", "Expresse o resultado verificável que a área deseja alcançar.", "Reduzir de duas horas para vinte minutos a identificação de pendências."],
      ["Impacto e contexto", "Informe apenas integrações, dados ou restrições conhecidos.", "O SGLA consome dados do módulo de fiscalização."],
      ["Evidências", "Inclua referências verificáveis, sem dados sensíveis.", "Relatório mensal, protocolo 2026/001 e print anonimizado."],
      ["Revisão", "Confira coerência, catálogos e alertas antes do registro.", "Problema factual, objetivo verificável e referência institucional."],
    ];
    function showCoach(stepNumber) {
      const [title, purpose, example] = content[stepNumber - 1];
      coach.querySelector("#coach-title").textContent = `Como preencher ${title}`;
      coach.querySelector("#coach-purpose").textContent = purpose;
      coach.querySelector("#coach-good").textContent = example;
      document.querySelector("#example-title").textContent = `Exemplo — ${title}`;
      const exampleContent = document.querySelector("#example-content");
      exampleContent.replaceChildren();
      const paragraph = document.createElement("p");
      paragraph.textContent = example;
      exampleContent.append(paragraph);
    }
    document.addEventListener("govflow:wizard-step", (event) => showCoach(event.detail));
    showCoach(currentStep + 1);
  }

  nextButton.addEventListener("click", nextStep);
  previousButton.addEventListener("click", previousStep);
  startButton.addEventListener("click", () => setStep(0));
  form.querySelector("[data-save-draft]")?.addEventListener("click", saveDraft);
  form.addEventListener("input", handleFormInput);
  form.addEventListener("change", handleFormInput);
  form.addEventListener("submit", (event) => {
    if (currentStep !== lastStep || !validateAllSteps()) {
      event.preventDefault();
      if (currentStep !== lastStep) nextStep();
      return;
    }
    submitting = true;
    dirty = false;
  });
  form.querySelectorAll("[data-count]").forEach((field) => {
    field.addEventListener("input", () => updateCharacterCounter(field));
    updateCharacterCounter(field);
  });

  restoreAutosave();
  configureDialogs();
  configureCoach();
  configureNavigationGuard();
  renderCompleteness();
  setStep(currentStep);
})();

(() => {
  const areaInput = document.querySelector("[data-area-input]");
  const systemCatalog = document.querySelector("#system-catalog");
  const areaCatalog = document.querySelector("#area-catalog");
  if (!areaInput || !systemCatalog || !areaCatalog) return;
  const systems = [...systemCatalog.options].map((option) => ({
    value: option.value,
    area: option.dataset.area,
  }));
  function filterSystems() {
    const selectedArea = [...areaCatalog.options].find(
      (option) => option.value === areaInput.value,
    )?.dataset.id;
    const related = selectedArea
      ? systems.filter((item) => item.area === selectedArea)
      : [];
    const remaining = selectedArea
      ? systems.filter((item) => item.area !== selectedArea)
      : systems;
    const visible = [...related, ...remaining];
    systemCatalog.replaceChildren(...visible.map((item) => {
      const option = document.createElement("option");
      option.value = item.value;
      option.dataset.area = item.area;
      return option;
    }));
  }
  areaInput.addEventListener("change", filterSystems);
})();

(() => {
  const search = document.querySelector("#project-search");
  const project = document.querySelector("#project-id");
  if (!search || !project) return;
  const options = [...project.options].slice(1).map((option) => ({
    value: option.value,
    label: option.textContent,
  }));
  search.addEventListener("input", () => {
    const query = search.value.trim().toLocaleLowerCase("pt-BR");
    const selected = project.value;
    const matches = options.filter(
      (option) => option.label.toLocaleLowerCase("pt-BR").includes(query),
    );
    project.replaceChildren(new Option("Selecione um projeto", ""));
    matches.forEach((option) => {
      project.add(new Option(option.label, option.value, false, option.value === selected));
    });
    if (selected && !matches.some((option) => option.value === selected)) {
      const current = options.find((option) => option.value === selected);
      if (current) project.add(new Option(current.label, current.value, false, true));
    }
  });
})();

(() => {
  const project = document.querySelector("#project-id");
  const tracker = document.querySelector("#tracker-id");
  const priority = document.querySelector("#priority-id");
  const assignee = document.querySelector("#assigned-to-id");
  const category = document.querySelector("#category-id");
  const version = document.querySelector("#version-id");
  const loading = document.querySelector("#project-options-loading");
  const warnings = document.querySelector("#project-options-warnings");
  const compatibility = document.querySelector("#project-compatibility");
  const form = document.querySelector("#demand-wizard");
  if (!project || !tracker || !priority || !assignee) return;

  function setLoading(active) {
    loading.hidden = !active;
    [priority, assignee].forEach((field) => { field.disabled = active; });
  }

  function showBlocker(message = "") {
    warnings.replaceChildren();
    if (!message) return;
    const output = document.createElement("p");
    output.className = "error";
    output.textContent = message;
    warnings.append(output);
  }

  function replaceOptions(select, options, selectedValue, placeholder, preferredId) {
    const validIds = new Set(options.map((option) => String(option.id)));
    const nextValue = validIds.has(selectedValue) ? selectedValue : String(preferredId || "");
    select.replaceChildren();
    if (placeholder) select.add(new Option(placeholder, "", false, !nextValue));
    options.forEach((option) => {
      const selected = String(option.id) === nextValue;
      select.add(new Option(option.name, String(option.id), false, selected));
    });
  }

  function updateProjectOptions(options) {
    const trackers = Array.isArray(options.trackers) ? options.trackers : [];
    const demandTracker = trackers.find(
      (item) => String(item?.name || "")
        .normalize("NFKC")
        .trim()
        .toLocaleLowerCase("pt-BR") === "demanda",
    );
    const trackersConfirmed =
      options.compatibility?.trackers_confirmed === true
      || options.compatibility?.trackers_confirmed === "true";
    const defaultPriority = options.priorities.find((item) => item.is_default);
    replaceOptions(priority, options.priorities, priority.value, "Padrão", defaultPriority?.id);
    replaceOptions(assignee, options.assignees, assignee.value, "Não atribuído");
    replaceOptions(category, options.categories || [], category.value, "Não informada");
    replaceOptions(version, options.versions || [], version.value, "Não informada");
    if (!demandTracker) {
      tracker.value = "";
      form.dataset.projectCompatible = "false";
      compatibility.textContent =
        "Este projeto não está habilitado para receber novas demandas PDS 2.0.";
      showBlocker(
        "O projeto não disponibiliza o tipo “Demanda”. Selecione outro projeto para continuar.",
      );
      tracker.dispatchEvent(new Event("input", { bubbles: true }));
      return;
    }
    if (demandTracker) tracker.value = String(demandTracker.id);
    form.dataset.projectCompatible = trackersConfirmed
      ? "true"
      : "indeterminate";
    compatibility.textContent = trackersConfirmed
      ? "Este projeto está habilitado para demandas PDS 2.0."
      : "A compatibilidade será confirmada pelo Redmine ao registrar a demanda.";
    showBlocker();
    tracker.dispatchEvent(new Event("input", { bubbles: true }));
  }

  async function loadProjectOptions() {
    const projectId = project.value;
    form.dataset.projectCompatible = "false";
    if (!projectId) {
      tracker.value = "";
      compatibility.textContent = "Selecione um projeto para confirmar as opções aplicáveis.";
      showBlocker();
      return;
    }
    setLoading(true);
    try {
      const response = await fetch(
        `/api/projects/${encodeURIComponent(projectId)}/demand-options`,
        { headers: { Accept: "application/json" } },
      );
      if (!response.ok) throw new Error("project-options-unavailable");
      updateProjectOptions(await response.json());
    } catch (_error) {
      tracker.value = "";
      compatibility.textContent = "Não foi possível confirmar a compatibilidade deste projeto.";
      showBlocker(
        "Não foi possível validar o projeto no Redmine. Tente novamente antes de continuar.",
      );
      tracker.dispatchEvent(new Event("input", { bubbles: true }));
    } finally {
      setLoading(false);
    }
  }

  project.addEventListener("change", loadProjectOptions);
  if (project.value) loadProjectOptions();
})();
