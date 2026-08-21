"""Contratos tipados para gerações assistidas por IA."""

from pydantic import BaseModel, Field


class TokenUsage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0


class PromptMetadata(BaseModel):
    template: str
    version: str = "1.0"


class AiRequest(BaseModel):
    prompt: str
    metadata: PromptMetadata
    demand_summary: object | None = None
    language: str = "pt-BR"
    options: "GenerationOptions" = Field(default_factory=lambda: GenerationOptions())


class AiResponse(BaseModel):
    content: str
    usage: TokenUsage = Field(default_factory=TokenUsage)
    provider: str = "fake"
    model: str = "fake-local"
    elapsed_time: float = 0
    finish_reason: str = "complete"


class GenerationOptions(BaseModel):
    temperature: float = 0
    max_tokens: int | None = None


class AiSuggestion(BaseModel):
    kind: str
    content: str


class AiGenerationResult(BaseModel):
    suggestions: list[AiSuggestion]
    usage: TokenUsage = Field(default_factory=TokenUsage)
    user_story: str | None = None
    requirements: str | None = None
    acceptance: str | None = None
    tasks: str | None = None
    tests: str | None = None
    risks: str | None = None
    summary: str | None = None
    metadata: PromptMetadata | None = None
