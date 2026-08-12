(() => {
  const form = document.querySelector("#demand-wizard");
  if (!form) {
    return;
  }

  const steps = [...form.querySelectorAll("fieldset[data-step]")];
  document.querySelectorAll("[data-step-companion]").forEach((field) => {
    form.querySelector(`[data-step="${field.dataset.stepCompanion}"]`)?.prepend(field);
  });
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
    document.dispatchEvent(new CustomEvent("govflow:wizard-step", { detail: currentStep + 1 }));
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
      summaryCard("Valor e impacto", [
        { name: "demand_type", label: "Tipo", select: true },
        { name: "benefit_type", label: "Benefício", select: true },
        { name: "risk", label: "Risco", select: true },
        { name: "urgencia", label: "Urgência", select: true },
      ]),
      summaryCard("Contexto técnico e responsáveis", [
        { name: "tracker_id", label: "Tracker", select: true },
        { name: "priority_id", label: "Prioridade", select: true },
        { name: "assigned_to_id", label: "Responsável", select: true },
        { name: "category_id", label: "Categoria", select: true },
        { name: "version_id", label: "Versão", select: true },
        { name: "due_date", label: "Data Prevista" },
      ]),
      summaryCard("Evidências", [
        { name: "evidence", label: "Referências", multiline: true },
      ]),
    );
    renderQualityAlerts(document.querySelector("#review-alerts"));
  }

  function qualityAlerts() {
    const alerts = [];
    const description = form.elements.description.value.trim();
    const objective = form.elements.objetivo.value.trim();
    const urgency = form.elements.urgencia.value;
    const urgencyReason = form.elements.urgency_justification.value.trim();
    if (description.length < 40) alerts.push("Contexto insuficiente: descreva situação, pessoas afetadas e impacto.");
    if (objective.length < 25) alerts.push("Objetivo muito curto: informe um resultado verificável.");
    if (["Alta", "Urgente"].includes(urgency) && urgencyReason.length < 20) alerts.push("Urgência elevada sem justificativa suficiente.");
    if (!form.elements.evidence.value.trim()) alerts.push("Ausência de evidência ou referência.");
    if (!form.elements.assigned_to_id.value) alerts.push("Responsável inicial não definido.");
    const technicalTerms = /\b(api|java|python|banco de dados|microservi[cç]o|framework)\b/i;
    if (technicalTerms.test(description)) alerts.push("O campo problema parece antecipar uma solução técnica; descreva primeiro a necessidade.");
    return alerts;
  }

  function renderQualityAlerts(target = document.querySelector("#quality-alerts")) {
    if (!target) return;
    const alerts = qualityAlerts();
    target.replaceChildren();
    if (!alerts.length) {
      const item = document.createElement("li");
      item.className = "quality-ok";
      item.textContent = "Registro consistente para revisão humana.";
      target.append(item);
      return;
    }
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
    const checks = [
      [fieldValue("requester_area") !== "Não informado" && fieldValue("requester") !== "Não informado", "Origem completa", "Origem precisa de área e solicitante"],
      [form.elements.description.value.trim().length >= 40, "Problema contextualizado", "Problema precisa de mais contexto"],
      [form.elements.objetivo.value.trim().length >= 25, "Objetivo adequado", "Objetivo precisa explicar o resultado"],
      [Boolean(form.elements.evidence.value.trim()), "Evidências informadas", "Evidências opcionais não informadas"],
    ];
    target.replaceChildren(...checks.map(([ok, yes, no]) => { const li=document.createElement("li"); li.className=ok?"quality-ok":"quality-warning"; li.textContent=ok?yes:no; return li; }));
    const complete = checks.filter(([ok]) => ok).length;
    const summary = document.querySelector("#completion-summary");
    if (summary) summary.textContent = `${complete} de ${checks.length} critérios atendidos`;
    const missing = document.querySelector("#action-missing");
    if (missing) missing.textContent = complete === checks.length ? "Etapa consistente para avançar" : `${checks.length - complete} ponto(s) merecem atenção`;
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
  form.addEventListener("input", () => { renderQualityAlerts(); renderCompleteness(); });
  form.addEventListener("change", () => { renderQualityAlerts(); renderCompleteness(); });

  renderCompleteness();
  setStep(currentStep);
})();

(() => {
  const areaInput = document.querySelector("[data-area-input]");
  const systemInput = document.querySelector("[data-system-input]");
  const areaCatalog = document.querySelector("#area-catalog");
  const systemCatalog = document.querySelector("#system-catalog");
  if (!areaInput || !systemInput || !areaCatalog || !systemCatalog) return;
  const systems = [...systemCatalog.querySelectorAll("option")].map((option) => ({
    value: option.value,
    area: option.dataset.area,
  }));
  function filterSystems() {
    const selectedArea = [...areaCatalog.querySelectorAll("option")].find(
      (option) => option.value === areaInput.value,
    )?.dataset.id;
    const visible = selectedArea ? systems.filter((item) => item.area === selectedArea) : systems;
    systemCatalog.replaceChildren(
      ...visible.map((item) => {
        const option = document.createElement("option");
        option.value = item.value;
        option.dataset.area = item.area;
        return option;
      }),
    );
    if (selectedArea && !visible.some((item) => item.value === systemInput.value)) {
      systemInput.value = "";
    }
  }
  areaInput.addEventListener("input", filterSystems);
  areaInput.addEventListener("change", filterSystems);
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
    replaceOptions(category, options.categories || [], category.value, "Não informada");
    replaceOptions(version, options.versions || [], version.value, "Não informada");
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

(() => {
  const form = document.querySelector("#demand-wizard");
  const coach = document.querySelector(".wizard-coach");
  if (!form || !coach) return;
  const steps = [
    { title:"Origem", summary:"Identifique quem solicita e o contexto institucional.", purpose:"Identifique a área, a pessoa e o produto relacionados à necessidade.", fill:["Área responsável pela solicitação","Pessoa disponível para esclarecimentos","Sistema e projeto relacionados"], good:"Superintendência de Licenciamento · Ana Souza · SGLA.", bad:"Siglas sem contexto, login técnico ou produto genérico.", impact:"A origem define interlocutores e direciona a triagem institucional." },
    { title:"Problema", summary:"Explique fatos, impacto e situação existente.", purpose:"Descreva o que acontece hoje antes de sugerir qualquer tecnologia.", fill:["Fato observado e contexto","Pessoas afetadas","Consequência e frequência"], good:"A equipe consolida três planilhas diariamente, levando duas horas e gerando divergências.", bad:"Fazer sistema novo com API Java.", impact:"Uma boa descrição reduz retrabalho na análise e evita solução prematura." },
    { title:"Objetivo e valor", summary:"Defina o resultado esperado e seu benefício.", purpose:"Expresse o resultado verificável que a área deseja alcançar.", fill:["Resultado esperado","Público beneficiado","Benefício, risco e urgência"], good:"Reduzir de duas horas para vinte minutos a identificação de pendências.", bad:"Modernizar tudo rapidamente.", impact:"Objetivo e valor sustentam priorização e futura avaliação do resultado." },
    { title:"Contexto técnico", summary:"Registre restrições e catálogos do Redmine.", purpose:"Informe apenas integrações, dados ou restrições realmente conhecidos.", fill:["Contexto técnico existente","Responsável e prioridade","Categoria e versão"], good:"O SGLA consome dados do módulo de fiscalização e possui informação restrita.", bad:"Definir arquitetura sem análise técnica.", impact:"O contexto prepara triagem e planejamento sem substituir decisões de Engenharia." },
    { title:"Evidências", summary:"Inclua referências que sustentem a necessidade.", purpose:"Aponte registros que ajudem a compreender ou verificar o problema.", fill:["Links ou protocolos","Relatórios ou prints","Referência normativa"], good:"Relatório mensal, protocolo 2026/001 e print sem dados pessoais.", bad:"Senha, dado sensível ou documento não oficial.", impact:"Evidências aumentam clareza e reduzem ciclos de esclarecimento." },
    { title:"Revisão", summary:"Confira a narrativa antes de enviar ao Redmine.", purpose:"Verifique coerência entre origem, problema, objetivo, contexto e evidências.", fill:["Campos obrigatórios","Alertas de qualidade","Responsáveis e catálogos"], good:"Problema factual, objetivo mensurável e referência verificável.", bad:"Enviar com alertas críticos sem revisar.", impact:"A revisão evita registros incompletos; a decisão continua humana." },
  ];
  const fieldHelp = {
    title:["Título da demanda","Sintetize a necessidade em linguagem de negócio.","Dificuldade para acompanhar licenças pendentes.","Fazer sistema novo."],
    problem:["Problema atual","Descreva fatos, contexto, impacto, consequência e restrição.","A consolidação manual gera atraso e divergências.","Criar uma API em Java."],
    affected:["Quem é afetado","Nomeie áreas, perfis ou públicos diretamente impactados.","Analistas de licenciamento e gestores regionais.","Todos."],
    situation:["Situação existente","Explique como o trabalho acontece hoje.","Dados são copiados de três planilhas diariamente.","Processo ruim."],
    objective:["Objetivo da demanda","Descreva o resultado, não a implementação.","Reduzir o tempo para localizar pendências.","Desenvolver microsserviço."],
    evidence:["Evidências","Informe referências existentes e verificáveis.","Relatório mensal e protocolo institucional.","Documento sem origem."],
  };
  function showStep(number) {
    const item=steps[number-1]; if(!item)return;
    document.querySelector("#journey-current-title").textContent=item.title;
    document.querySelector("#journey-current-summary").textContent=item.summary;
    coach.querySelector("#coach-title").textContent=`Como preencher ${item.title}`;
    coach.querySelector("#coach-purpose").textContent=item.purpose;
    coach.querySelector("#coach-checklist").replaceChildren(...item.fill.map(text=>{const li=document.createElement("li");li.textContent=text;return li}));
    coach.querySelector("#coach-good").textContent=item.good;
    coach.querySelector("#coach-bad").textContent=item.bad;
    coach.querySelector("#coach-impact").textContent=item.impact;
  }
  document.addEventListener("govflow:wizard-step", event => showStep(event.detail));
  form.querySelectorAll("[data-help-key]").forEach(field => field.addEventListener("focusin", () => {
    const item=fieldHelp[field.dataset.helpKey]; if(!item)return;
    coach.querySelector("#coach-title").textContent=item[0];
    coach.querySelector("#coach-purpose").textContent=item[1];
    coach.querySelector("#coach-good").textContent=item[2];
    coach.querySelector("#coach-bad").textContent=item[3];
  }));
  document.querySelector("[data-detailed-help]")?.addEventListener("click",()=>document.querySelector("[data-help-open]")?.click());
  document.querySelector("[data-review-step]")?.addEventListener("click",()=>coach.scrollIntoView({behavior:"smooth",block:"start"}));
  document.querySelector("[data-fill-example]")?.addEventListener("click",()=>{
    form.elements.title.value="Dificuldade para acompanhar licenças pendentes";
    form.elements.description.value="A equipe consolida manualmente três planilhas para identificar processos de licenciamento pendentes. A atividade ocorre diariamente, consome cerca de duas horas e pode gerar divergências no acompanhamento gerencial.";
    form.elements.affected_people.value="Analistas de licenciamento e gestores regionais";
    form.elements.current_situation.value="Os dados são copiados de fontes diferentes e conferidos manualmente.";
    form.dispatchEvent(new Event("input",{bubbles:true}));
  });
  document.querySelector("[data-save-draft]")?.addEventListener("click",()=>{
    const draft={};new FormData(form).forEach((value,key)=>{draft[key]=value});
    localStorage.setItem("govflow-demand-draft",JSON.stringify(draft));
    document.querySelector("#action-missing").textContent="Rascunho salvo neste navegador";
  });
})();
