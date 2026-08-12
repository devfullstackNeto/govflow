from app.modules.governance import GovernanceService
from app.web.main import _demo_spec
from app.web.services.product_experience_service import ProductExperienceService


def test_product_experience_derives_work_search_and_notifications():
    spec = _demo_spec()
    snapshots = GovernanceService(spec).snapshots()
    service = ProductExperienceService()

    assert service.search("Fernanda", spec, snapshots)[0].kind == "Pessoa"
    assert service.my_work(snapshots, "Fernanda Costa")["assigned"]
    assert service.activities(snapshots)
    assert service.notifications(snapshots)
