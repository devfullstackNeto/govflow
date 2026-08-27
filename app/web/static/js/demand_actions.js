(() => {
  "use strict";

  const FALLBACK_MESSAGE =
    "Não foi possível concluir a ação. Consulte o diagnóstico ou tente novamente.";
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

  document.querySelectorAll("[data-action-close]").forEach((button) => {
    button.addEventListener("click", () => button.closest("dialog")?.close());
  });

  document.querySelectorAll("[data-stage-open]").forEach((button) => {
    button.addEventListener("click", () => {
      document.getElementById(button.dataset.stageOpen)?.showModal();
    });
  });

  document.querySelectorAll("[data-demand-action]").forEach((form) => {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const feedback = form.querySelector(".dialog-feedback");
      const submit = form.querySelector('[type="submit"]');
      submit.disabled = true;
      feedback.textContent = "Validando ação…";
      try {
        const response = await fetch(form.action, {
          method: "POST",
          body: new FormData(form),
        });
        const payload = await readJson(response);
        if (!response.ok || !payload?.ok) {
          const details = Array.isArray(payload?.details) ? payload.details.join(" ") : "";
          throw actionError([payload?.message, details].filter(Boolean).join(" "));
        }
        feedback.textContent = "Ação registrada. Atualizando a demanda…";
        form.closest("dialog")?.close();
        window.location.reload();
      } catch (error) {
        feedback.textContent =
          error instanceof Error && error.name === "DemandActionError"
            ? error.message
            : FALLBACK_MESSAGE;
        submit.disabled = false;
      }
    });
  });
})();
