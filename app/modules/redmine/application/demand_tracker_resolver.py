"""Resolução segura do tracker institucional de demandas."""

from app.modules.redmine.application.models import Tracker


class DemandTrackerNotFoundError(ValueError):
    """O tracker institucional não está disponível no Redmine."""


class DemandTrackerResolver:
    """Prefere o tracker configurado apenas quando ele corresponde ao nome institucional."""

    def resolve(
        self,
        trackers: list[Tracker],
        *,
        tracker_name: str = "Demanda",
        configured_id: int | None = None,
    ) -> int:
        expected_name = tracker_name.casefold().strip()
        configured = next((item for item in trackers if item.id == configured_id), None)
        if configured is not None and configured.name.casefold() == expected_name:
            return configured.id

        discovered = next(
            (item for item in trackers if item.name.casefold() == expected_name),
            None,
        )
        if discovered is None:
            raise DemandTrackerNotFoundError(
                f"Tracker institucional '{tracker_name}' não está disponível no Redmine."
            )
        return discovered.id
