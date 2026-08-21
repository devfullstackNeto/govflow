"""Apresentação visual padronizada do Runtime."""

from rich.panel import Panel

from app.application.dto.runtime import RuntimeInfo


class Banner:
    """Cria o banner do GovFlow para os adaptadores de apresentação."""

    def render(self, info: RuntimeInfo) -> Panel:
        """Retorna o painel de identificação da execução atual."""

        body = f"Versão: {info.version}\nConfiguração: {info.config_file}\nLog: {info.log_level}"
        return Panel(body, title=info.app_name, border_style="cyan")
