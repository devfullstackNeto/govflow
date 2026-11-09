from app.web.services.institutional_catalog_service import InstitutionalCatalogService


def test_catalogs_have_stable_areas_system_relations_and_classifications() -> None:
    catalogs = InstitutionalCatalogService().load()

    area_ids = {item["id"] for item in catalogs.areas}
    assert "licenciamento" in area_ids
    assert all(item["area"] in area_ids for item in catalogs.systems)
    assert all(item["active"] is True for item in catalogs.areas)
    assert all(item["active"] is True for item in catalogs.systems)
    technology = next(item for item in catalogs.areas if item["id"] == "tecnologia")
    assert technology["aliases"] == ["CSTI", "CSTI / SEMA"]
    assert "Evolução" in catalogs.demand_types
    assert "Eficiência operacional" in catalogs.benefits
    assert "Crítico" in catalogs.risks


def test_catalog_service_omits_inactive_values(tmp_path) -> None:
    catalog = tmp_path / "catalogs.yaml"
    catalog.write_text(
        """apiVersion: govflow/v1
kind: GovFlowCatalogs
spec:
  areas:
    - {id: active, name: Ativa, active: true}
    - {id: legacy, name: Legada, active: false}
  systems:
    - {id: current, name: Atual, area: active, active: true}
    - {id: old, name: Antigo, area: legacy, active: false}
  demand_types: [Evolução]
  benefits: [Transparência]
  risks: [Baixo]
""",
        encoding="utf-8",
    )

    catalogs = InstitutionalCatalogService().load(catalog)

    assert [item["name"] for item in catalogs.areas] == ["Ativa"]
    assert [item["name"] for item in catalogs.systems] == ["Atual"]
