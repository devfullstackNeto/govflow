from app.web.services.demand_quality_service import DemandQualityService


def test_quality_rules_report_progressive_non_ai_alerts() -> None:
    alerts = DemandQualityService().evaluate(
        description="Curto",
        objective="Melhorar",
        urgency="Urgente",
        urgency_justification="Agora",
        evidence="",
        assigned_to_id=None,
    )

    assert {item.code for item in alerts} == {
        "context",
        "objective",
        "urgency",
        "evidence",
        "owner",
    }


def test_quality_rules_accept_well_contextualized_demand() -> None:
    alerts = DemandQualityService().evaluate(
        description="O acompanhamento atual exige consolidação manual por cinco unidades.",
        objective="Reduzir a consolidação manual e tornar o resultado verificável.",
        urgency="Normal",
        urgency_justification="",
        evidence="Relatório demonstrativo de tempo de consolidação.",
        assigned_to_id=4,
    )

    assert alerts == []
