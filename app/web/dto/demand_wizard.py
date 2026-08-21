"""Contratos tipados do futuro Centro Inteligente de Registro de Demandas."""

from datetime import date

from pydantic import BaseModel, Field, field_validator


class DemandOrigin(BaseModel):
    area: str = Field(min_length=2, max_length=120)
    sistema: str = Field(min_length=2, max_length=120)
    solicitante: str = Field(min_length=2, max_length=120)
    project_id: int = Field(gt=0)


class DemandNeed(BaseModel):
    titulo: str = Field(min_length=3, max_length=255)
    descricao: str = Field(min_length=3, max_length=10_000)
    objetivo: str = Field(min_length=3, max_length=10_000)
    beneficio_esperado: str | None = Field(default=None, max_length=10_000)

    @field_validator("titulo", "descricao", "objetivo", "beneficio_esperado")
    @classmethod
    def normalize(cls, value: str | None) -> str | None:
        return " ".join(value.replace("\x00", "").split()) if value else None


class DemandClassification(BaseModel):
    tracker_id: int | None = Field(default=None, gt=0)
    priority_id: int | None = Field(default=None, gt=0)
    assigned_to_id: int | None = Field(default=None, gt=0)
    urgencia: str = "Normal"
    due_date: date | None = None


class DemandSummary(BaseModel):
    origin: DemandOrigin
    need: DemandNeed
    classification: DemandClassification
    summary_text: str


class AiSuggestion(BaseModel):
    """Ponto de extensão futuro, propositalmente sem geração automática."""


class RequirementSuggestion(BaseModel):
    """Ponto de extensão futuro, propositalmente vazio."""


class AcceptanceCriteriaSuggestion(BaseModel):
    """Ponto de extensão futuro, propositalmente vazio."""


class TaskSuggestion(BaseModel):
    """Ponto de extensão futuro, propositalmente vazio."""
