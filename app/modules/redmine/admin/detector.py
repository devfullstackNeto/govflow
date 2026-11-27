"""Detecção somente-leitura de containers Redmine via Docker inspect."""

import json
import shutil
import subprocess
from dataclasses import dataclass


@dataclass(frozen=True)
class ContainerStatus:
    docker: bool
    container: str | None
    image: str | None
    running: bool
    rails: str
    bundle: str
    directory: str
    detail: str = ""


class ContainerDetector:
    """Localiza um único container Redmine sem executar comandos nele."""

    def __init__(self, container: str | None = None) -> None:
        self._container = container

    def detect(self) -> ContainerStatus:
        if not shutil.which("docker"):
            return ContainerStatus(
                False, None, None, False, "unknown", "unknown", "unknown", "Docker ausente."
            )
        names = [self._container] if self._container else self._candidates()
        if len(names) != 1:
            detail = (
                "Nenhum container Redmine encontrado."
                if not names
                else "Container Redmine ambíguo."
            )
            return ContainerStatus(True, None, None, False, "unknown", "unknown", "unknown", detail)
        return self._inspect(names[0])

    def _candidates(self) -> list[str]:
        output = subprocess.run(
            ["docker", "ps", "--format", "{{.Names}}|{{.Image}}"],
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        )
        candidates: list[str] = []
        for line in output.stdout.splitlines():
            name, _, image = line.partition("|")
            repository = image.rsplit("/", 1)[-1].split(":", 1)[0].lower()
            if repository == "redmine" or repository.endswith("-redmine"):
                candidates.append(name)
        return candidates

    def _inspect(self, name: str) -> ContainerStatus:
        output = subprocess.run(
            ["docker", "inspect", name],
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        )
        data = json.loads(output.stdout)[0]
        image = data.get("Config", {}).get("Image")
        running = bool(data.get("State", {}).get("Running"))
        labels = data.get("Config", {}).get("Labels", {}) or {}
        directory = labels.get("org.govflow.redmine.directory", "/usr/src/redmine")
        rails = "assumed" if "redmine" in (image or "").lower() else "unknown"
        return ContainerStatus(True, name, image, running, rails, rails, directory)


class AdminDoctor:
    """Formata o estado da infraestrutura administrativa sem efeitos colaterais."""

    def run(self, container: str | None = None) -> ContainerStatus:
        try:
            return ContainerDetector(container).detect()
        except (
            OSError, subprocess.SubprocessError, ValueError, KeyError, IndexError, TypeError,
        ):
            return ContainerStatus(
                bool(shutil.which("docker")), None, None, False,
                "unknown", "unknown", "unknown",
                "Não foi possível consultar a infraestrutura local.",
            )
