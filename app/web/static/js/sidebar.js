(() => {
  "use strict";

  const sidebar = document.querySelector("[data-sidebar]");
  const toggle = sidebar?.querySelector("[data-sidebar-toggle]");
  if (!sidebar || !toggle) return;

  const userKey = sidebar.dataset.preferenceKey || "anonymous";
  const storageKey = `govflow:sidebar:${userKey}`;

  const setCollapsed = (collapsed) => {
    document.body.classList.toggle("sidebar-collapsed", collapsed);
    toggle.setAttribute("aria-expanded", String(!collapsed));
    const label = collapsed ? "Expandir menu lateral" : "Recolher menu lateral";
    toggle.setAttribute("aria-label", label);
    toggle.setAttribute("title", label);
    const arrow = toggle.querySelector("span");
    if (arrow) arrow.textContent = collapsed ? "›" : "‹";
  };

  try {
    setCollapsed(window.localStorage.getItem(storageKey) === "collapsed");
  } catch (_error) {
    setCollapsed(false);
  }

  const activateToggle = (event) => {
    event.preventDefault();
    event.stopPropagation();
    const collapsed = !document.body.classList.contains("sidebar-collapsed");
    setCollapsed(collapsed);
    try {
      window.localStorage.setItem(storageKey, collapsed ? "collapsed" : "expanded");
    } catch (_error) {
      // A preferência é apenas uma conveniência visual; a navegação segue funcional.
    }
  };

  let pointerHandled = false;
  toggle.onpointerdown = (event) => {
    pointerHandled = true;
    activateToggle(event);
    window.setTimeout(() => {
      pointerHandled = false;
    }, 0);
  };
  toggle.onclick = (event) => {
    if (pointerHandled) {
      pointerHandled = false;
      event.preventDefault();
      event.stopPropagation();
      return;
    }
    activateToggle(event);
  };
})();
