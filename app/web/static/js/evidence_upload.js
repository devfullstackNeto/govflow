(() => {
  "use strict";

  const dangerous = /\.(exe|msi|bat|cmd|com|scr|ps1|sh|dll|jar)(\.|$)/i;

  const formatSize = (bytes) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1048576) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / 1048576).toFixed(1)} MB`;
  };

  const setupUploader = (root) => {
    const input = root.querySelector("[data-evidence-input]");
    const zone = root.querySelector("[data-evidence-drop-zone]");
    const list = root.querySelector("[data-evidence-list]");
    const count = root.querySelector("[data-evidence-count]");
    const clear = root.querySelector("[data-evidence-clear]");
    const error = root.querySelector("[data-evidence-error]");
    const maxFiles = Number(root.dataset.maxFiles);
    const maxFileSize = Number(root.dataset.maxFileSize);
    const maxTotalSize = Number(root.dataset.maxTotalSize);
    let files = [];

    const updateInput = () => {
      const transfer = new DataTransfer();
      files.forEach((file) => transfer.items.add(file));
      input.files = transfer.files;
    };

    const validate = (candidates) => {
      if (candidates.length > maxFiles) return `Selecione no máximo ${maxFiles} arquivos.`;
      if (candidates.some((file) => file.size > maxFileSize)) {
        return `Cada arquivo deve ter no máximo ${formatSize(maxFileSize)}.`;
      }
      if (candidates.reduce((total, file) => total + file.size, 0) > maxTotalSize) {
        return `O conjunto deve ter no máximo ${formatSize(maxTotalSize)}.`;
      }
      if (candidates.some((file) => dangerous.test(file.name))) {
        return "Arquivos executáveis ou com extensões perigosas não são permitidos.";
      }
      return "";
    };

    const render = () => {
      list.replaceChildren();
      files.forEach((file, index) => {
        const item = document.createElement("li");
        item.className = "evidence-file-row";
        const label = document.createElement("span");
        label.textContent = `${file.name} · ${formatSize(file.size)}`;
        const remove = document.createElement("button");
        remove.type = "button";
        remove.className = "text-button";
        remove.textContent = "Remover";
        remove.addEventListener("click", () => {
          files.splice(index, 1);
          updateInput();
          render();
        });
        item.append(label, remove);
        list.append(item);
      });
      count.textContent = files.length
        ? `${files.length} arquivo(s) selecionado(s)`
        : "Nenhum arquivo selecionado";
      clear.hidden = files.length === 0;
    };

    const select = (selected) => {
      const candidates = Array.from(selected);
      const message = validate(candidates);
      error.hidden = !message;
      error.textContent = message;
      if (message) return;
      files = candidates;
      updateInput();
      render();
    };

    input.addEventListener("change", () => select(input.files));
    clear.addEventListener("click", () => select([]));
    ["dragenter", "dragover"].forEach((eventName) => {
      zone.addEventListener(eventName, (event) => {
        event.preventDefault();
        zone.classList.add("is-dragging");
      });
    });
    ["dragleave", "drop"].forEach((eventName) => {
      zone.addEventListener(eventName, (event) => {
        event.preventDefault();
        zone.classList.remove("is-dragging");
      });
    });
    zone.addEventListener("drop", (event) => select(event.dataTransfer.files));
  };

  document.querySelectorAll("[data-evidence-uploader]").forEach(setupUploader);
})();
