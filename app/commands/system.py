"""Comandos técnicos que não dependem de integrações externas."""

import typer
from rich.console import Console
from rich.table import Table

from app.application.dto.runtime import CheckResult
from app.bootstrap.runtime import Runtime
from app.commands.banner import Banner


def _runtime(context: typer.Context) -> Runtime:
    """Obtém o Runtime construído pelo callback global da CLI."""

    if not isinstance(context.obj, Runtime):
        raise typer.Exit(code=2)
    return context.obj


def _render_checks(checks: list[CheckResult]) -> bool:
    """Exibe diagnósticos e retorna se todos passaram."""

    table = Table(title="Diagnóstico GovFlow")
    table.add_column("Verificação")
    table.add_column("Status")
    table.add_column("Detalhe")
    for check in checks:
        status = "[green]OK[/]" if check.passed else "[red]FALHOU[/]"
        table.add_row(check.name, status, check.detail)
    Console().print(table)
    return all(check.passed for check in checks)


def register_system_commands(cli: typer.Typer) -> None:
    """Registra comandos da fundação do framework."""

    @cli.command("version")
    def version(context: typer.Context) -> None:
        """Exibe a versão do framework."""

        runtime = _runtime(context)
        Console().print(f"[bold cyan]{runtime.settings.app_name}[/] {runtime.version()}")

    @cli.command("info")
    def info(context: typer.Context) -> None:
        """Exibe informações da execução e da configuração efetiva."""

        runtime_info = _runtime(context).info()
        Console().print(Banner().render(runtime_info))

    @cli.command("doctor")
    def doctor(context: typer.Context) -> None:
        """Verifica estrutura, configuração, YAML, Python, Docker e Git."""

        if not _render_checks(_runtime(context).doctor()):
            raise typer.Exit(code=1)

    @cli.command("validate")
    def validate(context: typer.Context) -> None:
        """Valida a configuração e os recursos YAML declarativos."""

        if not _render_checks(_runtime(context).validate()):
            raise typer.Exit(code=1)
