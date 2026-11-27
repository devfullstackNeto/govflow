(() => {
  "use strict";

  const FALLBACK_MESSAGE =
    "Não foi possível confirmar a ação. Consulte o histórico oficial antes de reenviar.";
  const dialogFor = (action) => document.getElementById(`action-${action}`);
  const actionError = (message) => {
    const error = new Error(message || FALLBACK_MESSAGE);
    error.name = "DemandActionError";
    return error;
  };
  const readJson = async (response) => {
    const contentType = response.headers.get("content-type") || "";
    if (!contentType.includes("application/json")) return null;
    try {
      return await response.json();
    } catch {
      return null;
    }
  };

  document.querySelectorAll("[data-action-open]").forEach((button) => {
    button.addEventListener("click", () => dialogFor(button.dataset.actionOpen)?.showModal());
  });

  const requestedAction = new URLSearchParams(window.location.search).get("action");
  if (requestedAction) {
    const trigger = [...document.querySelectorAll("[data-action-open]")].find(
      (button) => button.dataset.actionOpen === requestedAction,
    );
    if (trigger) {
      dialogFor(requestedAction)?.showModal();
      const cleanUrl = new URL(window.location.href);
      cleanUrl.searchParams.delete("action");
      window.history.replaceState({}, "", `${cleanUrl.pathname}${cleanUrl.search}${cleanUrl.hash}`);
    }
  }

  document.querySelectorAll("[data-action-close]").forEach((button) => {
    button.addEventListener("click", () => button.closest("dialog")?.close());
  });

  document.querySelectorAll("[data-stage-open]").forEach((button) => {
    button.addEventListener("click", () => {
      document.getElementById(button.dataset.stageOpen)?.showModal();
    });
  });

  document.querySelectorAll("[data-complement-reason]").forEach((select) => {
    const wrapper = select.closest("form").querySelector("[data-complement-other]");
    const input = wrapper.querySelector("input");
    const sync = () => {
      const other = select.value === "Outro";
      wrapper.hidden = !other;
      input.required = other;
      if (!other) input.value = "";
    };
    select.addEventListener("change", sync);
    sync();
  });

  document.querySelectorAll("[data-wsjf]").forEach((section) => {
    const components = [...section.querySelectorAll("[data-wsjf-component]")];
    const result = section.querySelector("[data-wsjf-result]");
    const breakdown = section.querySelector("[data-wsjf-breakdown]");
    const scoreInput = section.querySelector("[data-wsjf-score]");
    const bandInput = section.querySelector("[data-wsjf-band]");
    const sync = async () => {
      const values = Object.fromEntries(
        components.map((field) => [field.dataset.wsjfComponent, Number(field.value)])
      );
      if (Object.values(values).some((value) => !value)) {
        result.textContent = "—";
        breakdown.textContent = "Selecione os quatro componentes para calcular.";
        scoreInput.value = "";
        bandInput.value = "";
        return;
      }
      const query = new URLSearchParams(values).toString();
      let response;
      let payload;
      try {
        response = await fetch(`/api/institutional-priority/wsjf?${query}`);
        payload = await readJson(response);
      } catch {
        response = null;
      }
      if (!response?.ok || !payload?.ok) {
        result.textContent = "—";
        breakdown.textContent = "Não foi possível calcular o indicador institucional.";
        scoreInput.value = "";
        bandInput.value = "";
        return;
      }
      result.textContent = `${payload.score} — ${payload.recommendation.toUpperCase()}`;
      breakdown.textContent =
        `Valor ${payload.components.business_value} · Urgência ${payload.components.urgency} · ` +
        `Risco/Oportunidade ${payload.components.risk_reduction} · ` +
        `Tamanho ${payload.components.size}`;
      scoreInput.value = payload.score;
      bandInput.value = payload.recommendation;
    };
    components.forEach((field) => field.addEventListener("change", sync));
    sync();
  });

  document.querySelectorAll("[data-acceptance-editor]").forEach((editor) => {
    const list = editor.querySelector("[data-acceptance-list]");
    const template = editor.querySelector("[data-acceptance-template]");
    const output = editor.querySelector("[data-acceptance-json]");
    const items = () => [...list.querySelectorAll("[data-acceptance-item]")];
    const sync = () => {
      output.value = JSON.stringify(
        items().map((item, index) => {
          item.querySelector("[data-acceptance-order]").textContent = String(index + 1);
          return {
            description: item.querySelector("[data-acceptance-description]").value.trim(),
            required: item.querySelector("[data-acceptance-required]").checked,
          };
        })
      );
    };
    editor.addEventListener("click", (event) => {
      const item = event.target.closest("[data-acceptance-item]");
      if (event.target.closest("[data-acceptance-add]")) {
        list.append(template.content.cloneNode(true));
      } else if (item && event.target.closest("[data-acceptance-remove]")) {
        if (items().length > 1) item.remove();
        else item.querySelector("[data-acceptance-description]").value = "";
      } else if (item && event.target.closest("[data-acceptance-up]")) {
        if (item.previousElementSibling) list.insertBefore(item, item.previousElementSibling);
      } else if (item && event.target.closest("[data-acceptance-down]")) {
        if (item.nextElementSibling) list.insertBefore(item.nextElementSibling, item);
      } else {
        return;
      }
      sync();
    });
    editor.addEventListener("input", sync);
    editor.addEventListener("change", sync);
    sync();
  });

  document.querySelectorAll("[data-evaluation-result]").forEach((select) => {
    const form = select.closest("form");
    const wrapper = form.querySelector("[data-evaluation-pending]");
    const pending = form.elements.evaluation_pending;
    const sync = () => {
      const needsPending =
        select.value === "Complementação parcialmente atendida" ||
        select.value === "Nova complementação necessária";
      wrapper.hidden = !needsPending;
      pending.required = needsPending;
      if (!needsPending) {
        pending.value = "";
        form.elements.evaluation_guidance.value = "";
      }
    };
    select.addEventListener("change", sync);
    sync();
  });

  const complementReason = (form) => {
    const reason = form.querySelector("[data-complement-reason]");
    if (!reason) return;
    const detail = form.elements.complement_request.value.trim();
    const other = form.elements.complement_other.value.trim();
    const guidance = form.elements.complement_guidance.value.trim();
    const dueDate = form.elements.complement_due_date.value;
    const lines = [
      `Motivo da complementação: ${reason.value}${other ? ` — ${other}` : ""}`,
      `O que precisa ser complementado: ${detail}`,
    ];
    if (guidance) lines.push(`Orientação ao Demandante: ${guidance}`);
    if (dueDate) lines.push(`Prazo sugerido para resposta: ${dueDate}`);
    form.elements.reason.value = lines.join("\n");
  };

  const uploadEvidence = async (form, files) => {
    if (!files.length) return true;
    const evidence = new FormData();
    files.forEach((file) => evidence.append("evidence", file));
    const response = await fetch(`/demands/${form.dataset.issueId}/evidence`, {
      method: "POST",
      body: evidence,
    });
    return response.ok && response.redirected;
  };

  const requiredFieldName = (field) => {
    const fieldsetLegend = field.closest("fieldset")?.querySelector("legend")?.textContent;
    const label = field.labels?.[0]?.textContent;
    return (fieldsetLegend || label || field.getAttribute("aria-label") || field.name || "Campo")
      .replace(/\s+/g, " ")
      .replace(/\s*\*\s*$/, "")
      .trim();
  };

  const showRequiredSummary = (form, feedback) => {
    const invalid = [...form.querySelectorAll(":invalid")];
    if (!invalid.length) {
      feedback.classList.remove("is-error");
      if (feedback.dataset.validationSummary === "true") feedback.textContent = "";
      feedback.dataset.validationSummary = "false";
      return true;
    }
    const names = [...new Set(invalid.map(requiredFieldName))];
    feedback.textContent =
      `Revise ${names.length} campo(s) obrigatório(s): ${names.join(", ")}.`;
    feedback.classList.add("is-error");
    feedback.dataset.validationSummary = "true";
    return false;
  };

  const clearServerFieldError = (field) => {
    const id = field?.dataset?.serverErrorId;
    if (!id) return;
    field.removeAttribute("aria-invalid");
    document.getElementById(id)?.remove();
    const descriptions = (field.getAttribute("aria-describedby") || "")
      .split(/\s+/).filter((value) => value && value !== id);
    if (descriptions.length) field.setAttribute("aria-describedby", descriptions.join(" "));
    else field.removeAttribute("aria-describedby");
    delete field.dataset.serverErrorId;
  };

  const showServerErrors = (form, feedback, payload) => {
    const fieldErrors = payload?.field_errors || {};
    const messages = [];
    Object.entries(fieldErrors).forEach(([key, message]) => {
      const field = form.elements[`record__${key}`] || form.elements[key];
      if (!field) return;
      clearServerFieldError(field);
      field.setAttribute("aria-invalid", "true");
      const hint = document.createElement("small");
      const label = field.closest("label");
      if (!label) return;
      hint.id = `${form.closest("dialog")?.id || "action"}-error-${key}`;
      hint.className = "field-error server-field-error";
      hint.textContent = message;
      label.append(hint);
      field.dataset.serverErrorId = hint.id;
      field.setAttribute("aria-describedby", [field.getAttribute("aria-describedby"), hint.id]
        .filter(Boolean).join(" "));
      messages.push(message);
    });
    const details = Array.isArray(payload?.details) ? payload.details : [];
    const detail = typeof payload?.detail === "string" ? payload.detail : null;
    const summary = [...new Set([payload?.message, detail, ...messages, ...details].filter(Boolean))];
    feedback.textContent = summary.join(" ") || FALLBACK_MESSAGE;
    feedback.classList.add("is-error");
    feedback.dataset.validationSummary = "server";
    const firstInvalid = form.querySelector('[aria-invalid="true"]');
    firstInvalid?.scrollIntoView({ block: "nearest" });
    firstInvalid?.focus();
  };

  document.querySelectorAll("[data-demand-action]").forEach((form) => {
    form.noValidate = true;
    const feedback = form.querySelector(".dialog-feedback");
    ["input", "change"].forEach((eventName) => {
      form.addEventListener(eventName, (event) => {
        clearServerFieldError(event.target);
        if (feedback.dataset.validationSummary === "server") {
          feedback.textContent = "";
          feedback.classList.remove("is-error");
          feedback.dataset.validationSummary = "false";
        }
        if (feedback.dataset.validationSummary === "true") {
          showRequiredSummary(form, feedback);
        }
      });
    });
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const submit = form.querySelector('[type="submit"]');
      if (submit.disabled) return;
      if (!showRequiredSummary(form, feedback)) {
        form.querySelector(":invalid")?.focus();
        return;
      }
      feedback.classList.remove("is-error");
      const evaluationResult = form.querySelector("[data-evaluation-result]");
      if (evaluationResult) {
        const checks = [...form.querySelectorAll("[data-evaluation-check]")];
        const accepted = evaluationResult.value === "Complementação aceita";
        if (accepted && checks.some((check) => !check.checked)) {
          feedback.textContent =
            "Confirme todos os itens do checklist para aceitar a complementação.";
          feedback.classList.add("is-error");
          return;
        }
        const checkLines = checks.map(
          (check) =>
            `${check.nextElementSibling.querySelector("strong").textContent}: ` +
            (check.checked ? "Atendido" : "Não atendido")
        );
        if (accepted) {
          form.elements.action.value = "analyze";
          form.elements.record__evidence.value = checks[1].checked
            ? "Conforme"
            : "Não conforme";
          form.elements.record__observations.value = [
            `Resultado da avaliação: ${evaluationResult.value}`,
            ...checkLines,
          ].join("\n");
        } else {
          const pending = form.elements.evaluation_pending.value.trim();
          const guidance = form.elements.evaluation_guidance.value.trim();
          form.elements.action.value = "request_complement";
          form.elements.reason.value = [
            `Resultado da avaliação: ${evaluationResult.value}`,
            `Pendências restantes: ${pending}`,
            guidance ? `Orientação ao Demandante: ${guidance}` : "",
            ...checkLines,
          ]
            .filter(Boolean)
            .join("\n");
        }
      }
      const needsComplement = form.querySelector(
        '[data-complement-check] input[value="Sim"]:checked'
      );
      if (needsComplement) {
        const warning = form.querySelector("[data-complement-warning]");
        warning.hidden = false;
        warning.scrollIntoView({ block: "nearest" });
        feedback.textContent = "A triagem não pode avançar enquanto houver complementação.";
        feedback.classList.add("is-error");
        return;
      }
      complementReason(form);
      submit.disabled = true;
      submit.setAttribute("aria-busy", "true");
      feedback.textContent = "Validando ação…";
      try {
        const formData = new FormData(form);
        const files = formData
          .getAll("evidence")
          .filter((item) => item instanceof File && item.size > 0);
        formData.delete("evidence");
        const response = await fetch(form.getAttribute("action"), {
          method: "POST",
          body: formData,
        });
        const payload = await readJson(response);
        if (!response.ok || !payload?.ok) {
          const denied = response.status === 401 || response.status === 403;
          const conflict = response.status === 409 && payload?.error !== "gate_blocked";
          const uncertain = response.status >= 500 || response.ok;
          const fallback = denied ? "A sessão ou a permissão atual não autoriza esta ação."
            : conflict ? "A demanda foi alterada. Confira o histórico e atualize a página."
              : uncertain ? FALLBACK_MESSAGE : "A ação foi rejeitada. Revise os dados.";
          showServerErrors(form, feedback, payload || {message: fallback});
          submit.disabled = denied || conflict || uncertain;
          return;
        }
        if (payload.document_warning) {
          feedback.textContent = payload.document_warning;
          feedback.classList.add("is-error");
          await new Promise((resolve) => window.setTimeout(resolve, 1400));
        }
        feedback.textContent = files.length
          ? "Ação registrada. Anexando evidência…"
          : "Ação registrada. Atualizando a demanda…";
        const evidenceAttached = await uploadEvidence(form, files);
        if (!evidenceAttached) {
          feedback.textContent =
            "A ação foi registrada, mas o anexo ficou pendente. A demanda será atualizada.";
          await new Promise((resolve) => window.setTimeout(resolve, 1200));
        }
        form.closest("dialog")?.close();
        window.location.reload();
      } catch (error) {
        feedback.textContent =
          error instanceof Error && error.name === "DemandActionError"
            ? error.message
            : FALLBACK_MESSAGE;
        feedback.classList.add("is-error");
      } finally {
        submit.removeAttribute("aria-busy");
      }
    });
  });
})();
