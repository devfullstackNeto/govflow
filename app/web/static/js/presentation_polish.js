(() => {
  "use strict";

  const openDialog = (dialog, trigger) => {
    if (!dialog) return;
    dialog.dataset.returnFocus = trigger?.id || "";
    if (typeof dialog.showModal === "function") dialog.showModal();
    else dialog.setAttribute("open", "");
  };

  const closeDialog = (dialog) => {
    if (!dialog) return;
    if (typeof dialog.close === "function") dialog.close();
    else dialog.removeAttribute("open");
    const trigger = document.getElementById(dialog.dataset.returnFocus);
    trigger?.focus();
  };

  const initializeDialogs = () => {
    document.querySelectorAll("[data-dialog-open]").forEach((trigger, index) => {
      if (!trigger.id) trigger.id = `dialog-trigger-${index + 1}`;
      trigger.addEventListener("click", (event) => {
        event.preventDefault();
        const hash = trigger.getAttribute("href");
        if (hash?.startsWith("#")) {
          history.replaceState(null, "", hash);
          updateSidebarActiveState();
        }
        openDialog(document.getElementById(trigger.dataset.dialogOpen), trigger);
      });
    });
    document.querySelectorAll("[data-dialog-close]").forEach((button) => {
      button.addEventListener("click", () => closeDialog(button.closest("dialog")));
    });
  };

  const tabStorageKey = () => `govflow:detail-tab:${window.location.pathname}`;

  const setActiveTab = (tabs, selected) => {
    tabs.forEach((tab) => {
      if (tab === selected) tab.setAttribute("aria-current", "page");
      else tab.removeAttribute("aria-current");
    });
  };

  const initializeDetailTabs = () => {
    const tabs = [...document.querySelectorAll(".detail-tabs a[href^='#']")];
    if (!tabs.length) return;
    const storedHash = localStorage.getItem(tabStorageKey());
    const selected =
      tabs.find((tab) => tab.hash === window.location.hash) ||
      tabs.find((tab) => tab.hash === storedHash) ||
      tabs[0];
    setActiveTab(tabs, selected);
    localStorage.setItem(tabStorageKey(), selected.hash);
    if (!window.location.hash && selected !== tabs[0]) {
      history.replaceState(null, "", selected.hash);
      requestAnimationFrame(() => document.querySelector(selected.hash)?.scrollIntoView());
    }
    tabs.forEach((tab) => {
      tab.addEventListener("click", () => {
        setActiveTab(tabs, tab);
        localStorage.setItem(tabStorageKey(), tab.hash);
      });
    });
  };

  const updateSidebarActiveState = () => {
    if (!window.location.hash) return;
    const links = [...document.querySelectorAll(".sidebar-nav a")];
    const current = links.find((link) => {
      const target = new URL(link.href, window.location.origin);
      return target.pathname === window.location.pathname && target.hash === window.location.hash;
    });
    if (!current) return;
    links.forEach((link) => link.removeAttribute("aria-current"));
    current.setAttribute("aria-current", "page");
  };

  const initializeWorkflowFilters = () => {
    const table = document.querySelector("[data-workflow-table]");
    const form = document.querySelector("[data-workflow-filters]");
    if (!table || !form) return;
    const rows = [...table.querySelectorAll("tbody tr")];
    const apply = () => {
      const query = form.elements.query.value.trim().toLocaleLowerCase("pt-BR");
      const origin = form.elements.origin.value;
      const role = form.elements.role.value;
      const gate = form.elements.gate.value;
      rows.forEach((row) => {
        const searchable = row.textContent.toLocaleLowerCase("pt-BR");
        row.hidden = !(
          (!query || searchable.includes(query)) &&
          (!origin || row.dataset.origin === origin) &&
          (!role || row.dataset.role === role) &&
          (!gate || row.dataset.gate === gate)
        );
      });
    };
    form.addEventListener("input", apply);
    form.addEventListener("reset", () => requestAnimationFrame(apply));
  };

  document.querySelectorAll("form.management-filters").forEach((form) => {
    const status = document.createElement("p");
    status.className = "filter-loading-status";
    status.setAttribute("role", "status");
    status.setAttribute("aria-live", "polite");
    status.hidden = true;
    form.append(status);
    form.addEventListener("submit", () => {
      form.setAttribute("aria-busy", "true");
      status.textContent = "Consultando os registros do recorte…";
      status.hidden = false;
    });
    window.addEventListener("pageshow", () => {
      form.removeAttribute("aria-busy");
      status.hidden = true;
    });
  });

  initializeDialogs();
  initializeDetailTabs();
  initializeWorkflowFilters();
  updateSidebarActiveState();
  window.addEventListener("hashchange", updateSidebarActiveState);
})();
