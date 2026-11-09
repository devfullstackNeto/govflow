(() => {
  const missingValues = new Set([
    "",
    "não informado",
    "não informada",
    "não informados",
    "não informadas",
    "indisponível",
  ]);
  const normalize = (value) =>
    String(value || "")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .trim()
      .toLowerCase();
  const available = (value) => !missingValues.has(normalize(value));

  const formatDate = (element) => {
    const raw = element.getAttribute("datetime") || element.textContent.trim();
    if (!raw || raw === "Indisponível") return;
    if (/^\d{4}-\d{2}-\d{2}$/.test(raw)) {
      const [year, month, day] = raw.split("-");
      element.textContent = `${day}/${month}/${year}`;
      return;
    }
    const date = new Date(raw);
    if (Number.isNaN(date.getTime())) return;
    const formatter = new Intl.DateTimeFormat("pt-BR", {
      timeZone: "America/Cuiaba",
      day: "2-digit",
      month: "2-digit",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
      hour12: false,
    });
    const parts = Object.fromEntries(
      formatter.formatToParts(date).map((part) => [part.type, part.value]),
    );
    element.textContent = `${parts.day}/${parts.month}/${parts.year} às ${parts.hour}:${parts.minute}`;
  };
  document.querySelectorAll("[data-local-date]").forEach(formatDate);

  document.querySelectorAll("[data-file-size]").forEach((element) => {
    const bytes = Number(element.dataset.fileSize || 0);
    if (!Number.isFinite(bytes) || bytes < 0) return;
    if (bytes < 1024) {
      element.textContent = `${bytes} B`;
      return;
    }
    const units = ["KB", "MB", "GB"];
    let value = bytes / 1024;
    let unit = units[0];
    for (let index = 1; value >= 1024 && index < units.length; index += 1) {
      value /= 1024;
      unit = units[index];
    }
    element.textContent = `${value.toLocaleString("pt-BR", { maximumFractionDigits: 1 })} ${unit}`;
  });

  const root = document.querySelector("[data-demand-context]");
  if (!root) return;
  const values = new Map();
  root.querySelectorAll("[data-context-fields] [data-name]").forEach((field) => {
    if (available(field.dataset.value)) {
      values.set(normalize(field.dataset.name), field.dataset.value.trim());
    }
  });
  const labels = [
    "Área solicitante",
    "Solicitante",
    "Sistema",
    "Objetivo",
    "Objetivo da demanda",
    "Benefício esperado",
    "Benefício",
    "Problema atual",
    "Situação existente",
    "Frequência do problema",
    "Pessoas afetadas",
    "Público beneficiado",
    "Impacto percebido",
    "Urgência declarada",
    "Urgência",
    "Justificativa da urgência",
    "Data desejada para atendimento",
    "Data prevista",
    "Risco percebido",
    "Risco",
    "Contexto técnico",
    "Integrações",
    "Dependências",
    "Dados",
    "Segurança",
    "Legislação/normas",
    "Evidências",
    "Tipo",
    "Categoria Redmine",
    "Versão Redmine",
    "Tracker",
    "Prioridade",
    "Responsável",
  ];
  const source = root.querySelector("[data-context-description]")?.textContent || "";
  const escapedLabels = [...labels]
    .sort((left, right) => right.length - left.length)
    .map((label) => label.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  const marker = new RegExp(`(?:^|\\s)(${escapedLabels.join("|")}):\\s*`, "giu");
  const matches = [...source.matchAll(marker)];
  matches.forEach((match, index) => {
    const label = match[1];
    const start = (match.index || 0) + match[0].length;
    const end = matches[index + 1]?.index ?? source.length;
    const value = source.slice(start, end).replace(/\s*##.*$/s, "").trim();
    if (available(value) && !values.has(normalize(label))) {
      values.set(normalize(label), value);
    }
  });
  const get = (...names) =>
    names.map((name) => values.get(normalize(name))).find(available) || "";
  const displayDate = (value) => {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return value;
    const [year, month, day] = value.split("-");
    return `${day}/${month}/${year}`;
  };
  const groups = {
    need_problem: [
      ["Problema", get("Problema atual")],
      ["Situação existente", get("Situação existente")],
      ["Frequência", get("Frequência do problema")],
    ],
    objective: [["Objetivo", get("Objetivo", "Objetivo da demanda")]],
    benefit: [["Benefício", get("Benefício esperado", "Benefício")]],
    audience: [
      ["Público beneficiado", get("Público beneficiado")],
      ["Pessoas afetadas", get("Pessoas afetadas")],
    ],
    impact: [["Impacto percebido", get("Impacto percebido")]],
    urgency: [
      ["Urgência", get("Urgência declarada", "Urgência")],
      ["Justificativa", get("Justificativa da urgência")],
      ["Prazo", displayDate(get("Data desejada para atendimento", "Data prevista"))],
    ],
    risk: [["Risco", get("Risco percebido", "Risco")]],
    technical: [["Contexto técnico", get("Contexto técnico")]],
    integrations: [["Integrações", get("Integrações")]],
    dependencies: [["Dependências", get("Dependências")]],
    data_security: [
      ["Dados", get("Dados")],
      ["Segurança", get("Segurança")],
    ],
    regulations: [["Legislação / normas", get("Legislação/normas")]],
    evidence: [["Evidências", get("Evidências")]],
    classification: [
      ["Tipo", get("Tipo")],
      ["Categoria", get("Categoria Redmine")],
    ],
  };
  Object.entries(groups).forEach(([key, entries]) => {
    const target = root.querySelector(`[data-context-card="${key}"]`);
    const present = entries.filter(([, value]) => available(value));
    if (!target || !present.length) return;
    target.textContent = "";
    present.forEach(([label, value]) => {
      const row = document.createElement("span");
      const heading = document.createElement("strong");
      heading.textContent = label;
      row.append(heading, document.createTextNode(value));
      target.append(row);
    });
  });
  const risk = get("Risco percebido", "Risco");
  const dueDate = get("Data desejada para atendimento", "Data prevista");
  document.querySelectorAll('[data-context-value="risk"]').forEach((item) => {
    if (available(risk)) item.textContent = risk;
  });
  document.querySelectorAll('[data-context-value="due_date"]').forEach((item) => {
    if (available(dueDate)) item.textContent = displayDate(dueDate);
  });
})();
