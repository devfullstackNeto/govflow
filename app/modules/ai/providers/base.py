"""Porta para fornecedores de IA."""

from abc import ABC, abstractmethod

from app.modules.ai.domain.models import AiRequest, AiResponse


class AiProvider(ABC):
    @abstractmethod
    def generate_user_story(self, request: AiRequest) -> AiResponse: ...

    @abstractmethod
    def generate_requirements(self, request: AiRequest) -> AiResponse: ...

    @abstractmethod
    def generate_acceptance_criteria(self, request: AiRequest) -> AiResponse: ...

    def generate_acceptance(self, request: AiRequest) -> AiResponse:
        return self.generate_acceptance_criteria(request)

    @abstractmethod
    def generate_test_cases(self, request: AiRequest) -> AiResponse: ...

    @abstractmethod
    def generate_tasks(self, request: AiRequest) -> AiResponse: ...

    @abstractmethod
    def generate_risks(self, request: AiRequest) -> AiResponse: ...

    @abstractmethod
    def summarize(self, request: AiRequest) -> AiResponse: ...

    def generate_summary(self, request: AiRequest) -> AiResponse:
        return self.summarize(request)

    @abstractmethod
    def health(self) -> bool: ...
