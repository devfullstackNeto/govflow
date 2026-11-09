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
