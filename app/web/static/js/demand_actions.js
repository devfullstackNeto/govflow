(() => {
  "use strict";

  const dialogFor = (action) => document.getElementById(`action-${action}`);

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
        if (!response.ok) {
          const payload = await response.json();
          throw new Error(payload.detail || "Não foi possível concluir a ação.");
        }
        feedback.textContent = "Ação registrada. Atualizando a demanda…";
        window.location.reload();
      } catch (error) {
        feedback.textContent =
          error instanceof Error
            ? error.message
            : "Não foi possível concluir a ação.";
        submit.disabled = false;
      }
    });
  });
})();
