(() => {
  const form = document.querySelector("#demand-wizard");
  if (!form) {
    return;
  }

  const steps = [...form.querySelectorAll("fieldset[data-step]")];
  const stepperItems = [...document.querySelectorAll("[data-stepper-item]")];
  const previousButton = form.querySelector("[data-previous]");
  const nextButton = form.querySelector("[data-next]");
  const submitButton = form.querySelector("[data-submit]");
  const progress = document.querySelector("#wizard-progress");
  const status = document.querySelector("#wizard-step-status");
  const summary = document.querySelector("#wizard-summary");
  const lastStep = steps.length - 1;
  let currentStep = initialStep(form.dataset.serverErrorStep, lastStep);

  function initialStep(serverErrorStep, lastIndex) {
    const candidate = Number.parseInt(serverErrorStep, 10) - 1;
    return Number.isNaN(candidate) ? 0 : clampStep(candidate, lastIndex);
  }

  function clampStep(step, lastIndex) {
    return Math.min(lastIndex, Math.max(0, step));
  }

  function setStep(step) {
    currentStep = clampStep(step, lastStep);
    steps.forEach((fieldset, index) => {
      fieldset.hidden = index !== currentStep;
    });
    updateStepper();
    updateActions();
    updateProgress();

    if (currentStep === lastStep) {
      renderSummary();
    }
  }

  function updateStepper() {
    stepperItems.forEach((item, index) => {
      const isCurrent = index === currentStep;
      item.classList.toggle("active", isCurrent);
      item.classList.toggle("completed", index < currentStep);
      item.toggleAttribute("aria-current", isCurrent);
      if (isCurrent) {
        item.setAttribute("aria-current", "step");
      }
    });
  }

  function updateActions() {
    previousButton.hidden = currentStep === 0;
    previousButton.disabled = currentStep === 0;
    nextButton.hidden = currentStep === lastStep;
    nextButton.disabled = currentStep === lastStep;
    submitButton.hidden = currentStep !== lastStep;
  }

  function updateProgress() {
    const stepNumber = currentStep + 1;
    progress.value = stepNumber;
    status.textContent = `Etapa ${stepNumber} de ${steps.length}`;
  }

  function fieldValue(name) {
    return form.elements[name]?.value?.trim() || "Não informado";
  }

  function selectedLabel(name) {
    const field = form.elements[name];
    const option = field?.selectedOptions?.[0];
    return option?.textContent?.trim() || fieldValue(name);
  }

  function summaryCard(title, fields) {
    const section = document.createElement("section");
    section.className = "card";
    const heading = document.createElement("h3");
    heading.textContent = title;
    section.append(heading);

    fields.forEach(({ name, label, select = false, multiline = false }) => {
      const row = document.createElement("p");
      const key = document.createElement("strong");
      const content = document.createElement("span");
      key.textContent = `${label}: `;
      content.textContent = select ? selectedLabel(name) : fieldValue(name);
      if (multiline) {
        content.style.whiteSpace = "pre-wrap";
      }
      row.append(key, content);
      section.append(row);
    });
    return section;
  }

  function renderSummary() {
    summary.replaceChildren(
      summaryCard("Origem", [
        { name: "requester_area", label: "Área Solicitante" },
        { name: "sistema", label: "Sistema" },
        { name: "requester", label: "Solicitante" },
        { name: "project_id", label: "Projeto", select: true },
      ]),
      summaryCard("Necessidade", [
        { name: "title", label: "Título" },
        { name: "description", label: "Descrição", multiline: true },
        { name: "objetivo", label: "Objetivo", multiline: true },
        { name: "beneficio_esperado", label: "Benefício Esperado", multiline: true },
      ]),
      summaryCard("Classificação", [
        { name: "tracker_id", label: "Tracker", select: true },
        { name: "priority_id", label: "Prioridade", select: true },
        { name: "assigned_to_id", label: "Responsável", select: true },
        { name: "urgencia", label: "Urgência", select: true },
        { name: "due_date", label: "Data Prevista" },
      ]),
    );
  }

  function validateCurrentStep() {
    const requiredFields = steps[currentStep].querySelectorAll("[required]");
    for (const field of requiredFields) {
      if (!field.checkValidity()) {
        field.focus();
        field.reportValidity();
        return false;
      }
    }
    return true;
  }

  function nextStep() {
    if (currentStep >= lastStep || !validateCurrentStep()) {
      return;
    }
    setStep(currentStep + 1);
  }

  function previousStep() {
    if (currentStep <= 0) {
      return;
    }
    setStep(currentStep - 1);
  }

  function updateCharacterCounter(event) {
    const output = event.target.parentElement.querySelector("[data-count-output]");
    if (output) {
      output.textContent = `${event.target.value.length} caracteres`;
    }
  }

  nextButton.addEventListener("click", nextStep);
  previousButton.addEventListener("click", previousStep);
  form.addEventListener("submit", (event) => {
    if (currentStep !== lastStep) {
      event.preventDefault();
      nextStep();
    }
  });
  form.querySelectorAll("[data-count]").forEach((field) => {
    field.addEventListener("input", updateCharacterCounter);
    updateCharacterCounter({ target: field });
  });

  setStep(currentStep);
})();

(() => {
  const project = document.querySelector("#project-id");
  const tracker = document.querySelector("#tracker-id");
  const priority = document.querySelector("#priority-id");
  const assignee = document.querySelector("#assigned-to-id");
  const loading = document.querySelector("#project-options-loading");
  const warnings = document.querySelector("#project-options-warnings");

  if (!project || !tracker || !priority || !assignee) {
    return;
  }

  function setLoading(isLoading) {
    loading.hidden = !isLoading;
    [tracker, priority, assignee].forEach((field) => {
      field.disabled = isLoading;
    });
  }

  function showWarnings(messages, isError = false) {
    warnings.replaceChildren();
    if (!messages.length) {
      return;
    }
    const list = document.createElement("ul");
    list.className = isError ? "error" : "alert";
    messages.forEach((message) => {
      const item = document.createElement("li");
      item.textContent = message;
      list.append(item);
    });
    warnings.append(list);
  }

  function replaceOptions(select, options, selectedValue, placeholder, preferredId) {
    const validIds = new Set(options.map((option) => String(option.id)));
    const nextValue = validIds.has(selectedValue) ? selectedValue : String(preferredId || "");
    select.replaceChildren();
    if (placeholder) {
      const empty = new Option(placeholder, "");
      empty.selected = !nextValue;
      select.add(empty);
    }
    options.forEach((option) => {
      const element = new Option(option.name, String(option.id));
      element.selected = String(option.id) === nextValue;
      select.add(element);
    });
  }

  function updateProjectOptions(options) {
    const selectedTracker = tracker.value;
    const selectedPriority = priority.value;
    const selectedAssignee = assignee.value;
    const demandTracker = options.trackers.find((item) => item.name === "Demanda");
    const defaultPriority = options.priorities.find((item) => item.is_default);
    replaceOptions(
      tracker,
      options.trackers,
      selectedTracker,
      "Nenhum tracker disponível",
      demandTracker?.id || options.trackers[0]?.id,
    );
    replaceOptions(priority, options.priorities, selectedPriority, "Padrão", defaultPriority?.id);
    replaceOptions(assignee, options.assignees, selectedAssignee, "Não atribuído");
    showWarnings(options.warnings || []);
  }

  async function loadProjectOptions() {
    const projectId = project.value;
    if (!projectId) {
      return;
    }
    setLoading(true);
    try {
      const response = await fetch(`/api/projects/${encodeURIComponent(projectId)}/demand-options`, {
        headers: { Accept: "application/json" },
      });
      if (!response.ok) {
        throw new Error("project-options-unavailable");
      }
      updateProjectOptions(await response.json());
    } catch (_error) {
      showWarnings(
        ["Não foi possível atualizar as opções do projeto. As opções atuais foram mantidas."],
        true,
      );
    } finally {
      setLoading(false);
    }
  }

  project.addEventListener("change", loadProjectOptions);
})();
