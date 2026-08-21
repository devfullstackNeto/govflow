from app.web.services.institutional_catalog_service import InstitutionalCatalogService


def test_catalogs_have_stable_areas_system_relations_and_classifications() -> None:
    catalogs = InstitutionalCatalogService().load()

    area_ids = {item["id"] for item in catalogs.areas}
    assert "licenciamento" in area_ids
    assert all(item["area"] in area_ids for item in catalogs.systems)
    assert "Evolução" in catalogs.demand_types
    assert "Eficiência operacional" in catalogs.benefits
    assert "Crítico" in catalogs.risks
