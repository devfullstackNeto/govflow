"""Modelos de templates versionados."""

from dataclasses import dataclass


@dataclass(frozen=True)
class PromptTemplate:
    id: str
    name: str
    version: str
    description: str
    system_prompt: str
    user_prompt: str
    variables: tuple[str, ...]
