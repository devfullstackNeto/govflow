import subprocess
import sys

import pytest

from app.web.services.demand_draft_service import DemandDraftService


def test_draft_crud_is_scoped_by_owner(tmp_path) -> None:
    service = DemandDraftService(tmp_path / "drafts.json")
    created = service.save(
        owner="Ana",
        values={"title": "Demanda em elaboração", "evidence_files": "ignorado"},
        current_step=2,
    )

    assert created.title == "Demanda em elaboração"
    assert created.values == {"title": "Demanda em elaboração"}
    assert service.get(created.id, "Ana") == created
    assert service.get(created.id, "Outro usuário") is None
    assert service.list_for("Ana") == (created,)
    assert service.delete(created.id, "Outro usuário") is False
    assert service.delete(created.id, "Ana") is True
    assert service.list_for("Ana") == ()


def test_draft_update_preserves_identity_and_creation_time(tmp_path) -> None:
    service = DemandDraftService(tmp_path / "drafts.json")
    created = service.save(
        owner="Ana",
        values={"title": "Primeiro título"},
        current_step=0,
    )
    updated = service.save(
        owner="Ana",
        values={"title": "Título revisado"},
        current_step=4,
        draft_id=created.id,
    )

    assert updated.id == created.id
    assert updated.created_at == created.created_at
    assert updated.title == "Título revisado"
    assert updated.current_step == 4


def test_draft_mutations_are_serialized_between_processes(tmp_path):
    path = tmp_path / "drafts.json"
    program = """
import sys
from pathlib import Path
from app.web.services.demand_draft_service import DemandDraftService
drafts = DemandDraftService(Path(sys.argv[1]))
for number in range(12):
    drafts.save(owner=sys.argv[2], values={"title": str(number)}, current_step=1)
"""
    workers = [
        subprocess.Popen([sys.executable, "-c", program, str(path), owner])
        for owner in ("a", "b")
    ]
    assert [worker.wait(timeout=10) for worker in workers] == [0, 0]
    drafts = DemandDraftService(path)
    assert len(drafts.list_for("a")) == len(drafts.list_for("b")) == 12


def test_draft_save_does_not_overwrite_invalid_storage(tmp_path):
    path = tmp_path / "drafts.json"
    path.write_text("{", encoding="utf-8")
    with pytest.raises(ValueError):
        DemandDraftService(path).save(owner="a", values={}, current_step=1)
    assert path.read_text(encoding="utf-8") == "{"
