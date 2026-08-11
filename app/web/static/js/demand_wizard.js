(() => {
  const form = document.querySelector("#demand-wizard");
  if (!form) return;
  const steps = [...form.querySelectorAll("fieldset")];
  const previous = form.querySelector("[data-previous]");
  const next = form.querySelector("[data-next]");
  const submit = form.querySelector('[type="submit"]');
  const bar = document.querySelector("#wizard-progress");
  let current = Math.min(steps.length - 1, Math.max(0, Number(form.dataset.serverErrorStep || 1) - 1));
  const value = (name) => form.elements[name]?.value || "Não informado";
  const label = (name) => form.elements[name]?.selectedOptions?.[0]?.textContent || value(name);
  const card = (title, fields) => {
    const section = document.createElement("section"); section.className = "card";
    const heading = document.createElement("h3"); heading.textContent = title; section.append(heading);
    fields.forEach(([name, text, selected]) => { const row = document.createElement("p"); const key = document.createElement("strong"); key.textContent = `${text}: `; row.append(key, selected ? label(name) : value(name)); section.append(row); });
    return section;
  };
  const summary = () => document.querySelector("#wizard-summary").replaceChildren(
    card("Origem", [["requester_area", "Área Solicitante"], ["sistema", "Sistema"], ["requester", "Solicitante"], ["project_id", "Projeto", true]]),
    card("Necessidade", [["title", "Título"], ["description", "Descrição"], ["objetivo", "Objetivo"], ["beneficio_esperado", "Benefício Esperado"]]),
    card("Classificação", [["tracker_id", "Tracker", true], ["priority_id", "Prioridade", true], ["assigned_to_id", "Responsável", true], ["urgencia", "Urgência", true], ["due_date", "Data Prevista"]]),
  );
  const show = () => { current = Math.min(steps.length - 1, Math.max(0, current)); steps.forEach((step, index) => { step.hidden = index !== current; }); bar.value = current + 1; previous.hidden = current === 0; next.hidden = current === steps.length - 1; submit.hidden = current !== steps.length - 1; if (current === steps.length - 1) summary(); };
  next.onclick = () => { if (current >= steps.length - 1) return; const invalid = [...steps[current].querySelectorAll(":required")].find((field) => !field.checkValidity()); if (invalid) { invalid.focus(); invalid.reportValidity(); return; } current += 1; show(); };
  previous.onclick = () => { if (current > 0) { current -= 1; show(); } };
  show();
})();
