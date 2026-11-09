import pytest
from fastapi.testclient import TestClient

from app.web.main import app


@pytest.mark.usefixtures("demo_portal")
def test_engineering_central_and_traceability_are_available() -> None:
    client = TestClient(app)
    central = client.get("/engineering")
    detail = client.get("/engineering/demands/18")
    assert central.status_code == 200
    assert "Engenharia de Software" in central.text
    assert "POC / Dados de demonstração" in central.text
    assert detail.status_code == 200
    assert "DEM-18" in detail.text
    assert "REQ-DEM18-001" in detail.text
