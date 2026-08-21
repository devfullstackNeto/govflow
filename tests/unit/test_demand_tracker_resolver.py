import pytest

from app.modules.redmine.application.demand_tracker_resolver import (
    DemandTrackerNotFoundError,
    DemandTrackerResolver,
)
from app.modules.redmine.application.models import Tracker


def test_resolver_uses_configured_demand_tracker() -> None:
    trackers = [Tracker(id=1, name="Tarefa"), Tracker(id=2, name="Demanda")]

    assert DemandTrackerResolver().resolve(trackers, configured_id=2) == 2


def test_resolver_discovers_demand_when_configuration_points_to_task() -> None:
    trackers = [Tracker(id=1, name="Tarefa"), Tracker(id=2, name="Demanda")]

    assert DemandTrackerResolver().resolve(trackers, configured_id=1) == 2


def test_resolver_rejects_missing_institutional_tracker() -> None:
    with pytest.raises(DemandTrackerNotFoundError):
        DemandTrackerResolver().resolve([Tracker(id=1, name="Tarefa")], configured_id=1)
