(() => {
  const drawer = document.querySelector("#page-help-drawer");
  const openers = [...document.querySelectorAll("[data-help-open]")];
  const closers = [...document.querySelectorAll("[data-help-close]")];
  if (!drawer || !openers.length) return;
  const nonblocking = drawer.dataset.helpMode === "nonblocking";
  let previousFocus;
  const focusables = () => [...drawer.querySelectorAll("a,button")];
  function show() {
    previousFocus = document.activeElement;
    drawer.hidden = false;
    closers.forEach((item) => {
      item.hidden = nonblocking && item.classList.contains("help-backdrop");
    });
    document.body.classList.add("help-open");
    if (!nonblocking) drawer.querySelector("button")?.focus();
  }
  function hide() {
    drawer.hidden = true;
    closers.forEach((item) => { if (item.classList.contains("help-backdrop")) item.hidden = true; });
    document.body.classList.remove("help-open");
    previousFocus?.focus();
  }
  openers.forEach((item) => item.addEventListener("click", show));
  closers.forEach((item) => item.addEventListener("click", hide));
  document.addEventListener("keydown", (event) => {
    if (drawer.hidden) return;
    if (event.key === "Escape") hide();
    if (!nonblocking && event.key === "Tab") {
      const items = focusables();
      const first = items[0]; const last = items.at(-1);
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
    }
  });
})();
