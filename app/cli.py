"""Composição da interface de linha de comando do GovFlow."""

from pathlib import Path

import typer
from rich.console import Console

from app import __version__
from app.bootstrap.runtime import Runtime
from app.commands.system import register_system_commands

app = typer.Typer(
    name="govflow",
    help="Framework empresarial para automação do PDS.",
    no_args_is_help=True,
)
admin_app = typer.Typer(help="Diagnósticos read-only da infraestrutura Redmine.")
ai_app = typer.Typer(help="Arquitetura de IA local usando somente o provider falso.")
app.add_typer(admin_app, name="admin")
app.add_typer(ai_app, name="ai")


@app.callback()
def configure_runtime(
    context: typer.Context,
    config: Path | None = typer.Option(None, "--config", help="Arquivo YAML de configuração."),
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

    uvicorn.run(
        "app.web.main:app", host="127.0.0.1", port=8000,
        proxy_headers=False, access_log=False,
    )


@admin_app.command("doctor")
def admin_doctor(container: str | None = typer.Option(None, "--container")) -> None:
    """Exibe o diagnóstico read-only do container Redmine."""
    from app.modules.redmine.admin import AdminDoctor

    status = AdminDoctor().run(container)
    Console().print_json(data=status.__dict__)


@app.command("monitor")
def monitor(
    once: bool = typer.Option(False, "--once", help="Executa um ciclo e encerra."),
    poll_seconds: int = typer.Option(15, min=1, max=300),
) -> None:
    """Executa o monitor e a fila fora do servidor web."""
    import logging
    import signal
    import sqlite3
    from threading import Event

    from app.infrastructure.configuration import ConfigManager
    from app.modules.monitoring.worker import Monitor

    try:
        worker = Monitor.configured(ConfigManager().load())
    except (ValueError, OSError, sqlite3.Error):
        Console().print("Configuração do monitor inválida. Consulte o manual da Etapa 04.")
        raise typer.Exit(1) from None
    log = logging.getLogger("govflow.monitor")
    stopping = Event()
    signals = (signal.SIGINT, signal.SIGTERM)
    previous = {item: signal.getsignal(item) for item in signals}
    for item in signals:
        signal.signal(item, lambda *_: stopping.set())
    log.info("event=worker_started version=%s", __version__)
    failures = 0
    try:
        while not stopping.is_set():
            try:
                worker.tick(stopping)
                failures = 0
            except (sqlite3.Error, OSError) as error:
                failures += 1
                log.error("event=worker_persistence_failure type=%s", type(error).__name__)
                if once or failures >= 3:
                    raise typer.Exit(1) from None
            if once or stopping.wait(poll_seconds):
                break
    finally:
        for item, handler in previous.items():
            signal.signal(item, handler)
        log.info("event=worker_stopped")


@app.command("smtp-probe")
def smtp_probe(recipient: str = typer.Option(..., help="Caixa de teste autorizada.")) -> None:
    """Envia uma única mensagem sintética quando explicitamente solicitado."""
    from uuid import uuid4

    from app.infrastructure.configuration import ConfigManager
    from app.modules.monitoring.mail import InstitutionalSmtp

    settings = ConfigManager().load()
    if settings.demo_mode or settings.environment != "homologation":
        Console().print("A sondagem só é permitida em homologação.")
        raise typer.Exit(1)
    result = InstitutionalSmtp(settings).send({"key": f"probe:{uuid4().hex}", "issue": None},
                                             recipient)
    Console().print(f"SMTP: {result.status}")
    if result.status != "accepted":
        raise typer.Exit(1)


@app.command("backup-local")
def backup_local_state(
    context: typer.Context, destination: Path,
    writers_stopped: bool = typer.Option(False, "--writers-stopped"),
) -> None:
    """Gera backup dos bancos e rascunhos com os escritores interrompidos."""
    import sqlite3

    from app.infrastructure.configuration import ConfigManager
    from app.infrastructure.local_recovery import backup_local

    if not writers_stopped:
        raise typer.BadParameter("Pare web e worker antes de confirmar --writers-stopped.")
    try:
        settings = ConfigManager().load(config_file=context.obj.settings.config_file)
        count = backup_local(settings, destination)
    except (ValueError, OSError, sqlite3.Error) as error:
        Console().print(f"Falha no backup local ({type(error).__name__}).")
        raise typer.Exit(1) from None
    Console().print(f"Backup local verificado. Arquivos: {count}.")


@app.command("restore-local")
def restore_local_state(bundle: Path, destination: Path) -> None:
    """Valida um backup e restaura somente em diretório novo."""
    import sqlite3

    from app.infrastructure.local_recovery import restore_local

    try:
        count = restore_local(bundle, destination)
    except (ValueError, OSError, sqlite3.Error) as error:
        Console().print(f"Falha na restauração local ({type(error).__name__}).")
        raise typer.Exit(1) from None
    Console().print(f"Restauração isolada verificada. Arquivos: {count}.")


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


@ai_app.command("doctor")
def ai_doctor() -> None:
    """Verifica o provider simulado, sem realizar chamadas externas."""
    from app.modules.ai.providers import FakeProvider

    Console().print("OK" if FakeProvider().health() else "Indisponível")


@ai_app.command("providers")
def ai_providers() -> None:
    """Lista providers disponíveis nesta Sprint."""
    Console().print("fake (local, sem API externa)")


@ai_app.command("demo")
def ai_demo() -> None:
    """Exibe uma sugestão determinística do provider falso."""
    from app.modules.ai.domain.models import AiRequest, PromptMetadata
    from app.modules.ai.providers import FakeProvider

    response = FakeProvider().generate_user_story(
        AiRequest(prompt="Demonstração", metadata=PromptMetadata(template="user_story"))
    )
    Console().print(response.content)


def main() -> None:
    """Entry point instalado pelo Hatchling e usado por ``python -m app.cli``."""

    app()


if __name__ == "__main__":
    main()
