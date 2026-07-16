"""Composição da interface de linha de comando do GovFlow."""

from pathlib import Path

import typer
from rich.console import Console

from app.bootstrap.runtime import Runtime
from app.commands.system import register_system_commands

app = typer.Typer(
    name="govflow",
    help="Framework empresarial para automação do PDS.",
    no_args_is_help=True,
)
admin_app = typer.Typer(help="Diagnósticos read-only da infraestrutura Redmine.")
app.add_typer(admin_app, name="admin")


@app.callback()
def configure_runtime(
    context: typer.Context,
    config: Path | None = typer.Option(
        None, "--config", help="Arquivo YAML de configuração."
    ),
    log_level: str | None = typer.Option(
        None, "--log-level", help="Nível de log para esta execução."
    ),
) -> None:
    """Inicializa o Runtime e aplica as opções globais da linha de comando."""

    context.obj = Runtime(config_file=config, log_level=log_level)


register_system_commands(app)


@app.command("bootstrap")
def bootstrap(
    directory: Path,
    plan: bool = typer.Option(False, "--plan"),
    apply: bool = typer.Option(False, "--apply"),
) -> None:
    """Planeja ou aplica o bootstrap declarativo de um diretório YAML."""

    from app.bootstrap.sema_bootstrap import SemaBootstrap
    from app.infrastructure.configuration import ConfigManager

    settings = ConfigManager().load()
    if not settings.redmine_url:
        raise typer.BadParameter("GOVFLOW_REDMINE_URL é obrigatório.")
    if plan and apply:
        raise typer.BadParameter("Use apenas --plan ou --apply.")
    bootstrapper = SemaBootstrap(
        settings.redmine_url,
        settings.redmine_api_key,
        directory,
    )
    actions = bootstrapper.plan()
    if apply:
        actions = bootstrapper.apply(actions)
    lines = [f"{item.action}: {item.resource} {item.name} — {item.detail}" for item in actions]
    Console().print(*lines, sep="\n")


@app.command("web")
def web() -> None:
    """Inicia o MVP web local em http://localhost:8000."""

    import uvicorn

    uvicorn.run("app.web.main:app", host="127.0.0.1", port=8000)


@admin_app.command("doctor")
def admin_doctor(container: str | None = typer.Option(None, "--container")) -> None:
    """Exibe o diagnóstico read-only do container Redmine."""
    from app.modules.redmine.admin import AdminDoctor
    status = AdminDoctor().run(container)
    Console().print_json(data=status.__dict__)


@admin_app.command("validate-container")
def validate_container(container: str | None = typer.Option(None, "--container")) -> None:
    """Retorna OK somente quando Docker e um container Redmine ativo existem."""
    from app.modules.redmine.admin import AdminDoctor
    status = AdminDoctor().run(container)
    if status.docker and status.container and status.running:
        Console().print("OK")
        return
    Console().print(status.detail or "Container Redmine não está ativo.")
    raise typer.Exit(code=1)


def main() -> None:
    """Entry point instalado pelo Hatchling e usado por ``python -m app.cli``."""

    app()


if __name__ == "__main__":
    main()
