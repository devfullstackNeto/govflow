"""Catálogo local de templates institucionais."""

from app.modules.ai.prompts.templates import PromptTemplate


class PromptRegistry:
    def __init__(self) -> None:
        self._templates: dict[str, PromptTemplate] = {}

    def register(self, template: PromptTemplate) -> None:
        self._templates[template.id] = template

    def get(self, template_id: str) -> PromptTemplate:
        return self._templates[template_id]

    def list(self) -> list[PromptTemplate]:
        return list(self._templates.values())

    @classmethod
    def default(cls) -> "PromptRegistry":
        registry = cls()
        identifiers = (
            "user_story",
            "requirements",
            "acceptance",
            "tasks",
            "tests",
            "risks",
            "summary",
        )
        for identifier in identifiers:
            registry.register(
                PromptTemplate(
                    id=identifier,
                    name=identifier.replace("_", " ").title(),
                    version="1.0",
                    description="Template institucional.",
                    system_prompt="Você é {{perfil}} e responde em {{idioma}} com tom {{tom}}.",
                    user_prompt=(
                        "Título: {{titulo}}\nDescrição: {{descricao}}\n"
                        "Objetivo: {{objetivo}}\nBenefício: {{beneficio}}"
                    ),
                    variables=(
                        "titulo",
                        "descricao",
                        "objetivo",
                        "beneficio",
                        "perfil",
                        "idioma",
                        "tom",
                    ),
                )
            )
        return registry
