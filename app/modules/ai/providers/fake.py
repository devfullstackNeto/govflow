"""Provider local, determinístico e estruturado para engenharia de software."""

from app.modules.ai.domain.models import AiRequest, AiResponse
from app.modules.ai.providers.base import AiProvider


class FakeProvider(AiProvider):
    def _data(self, request: AiRequest) -> tuple[str, str, str, str]:
        summary = request.demand_summary
        if summary is None:
            return "Solicitante", "necessidade registrada", "benefício esperado", "Sistema"
        return (
            summary.origin.solicitante,
            summary.need.descricao,
            summary.need.beneficio_esperado or summary.need.objetivo,
            summary.origin.sistema,
        )

    def _response(self, content: str) -> AiResponse:
        return AiResponse(content=content)

    def generate_user_story(self, request: AiRequest) -> AiResponse:
        actor, need, benefit, _ = self._data(request)
        return self._response(f"Como {actor}\nQuero {need}\nPara {benefit}")

    def generate_requirements(self, request: AiRequest) -> AiResponse:
        _, need, _, system = self._data(request)
        return self._response(
            f"RF01. O sistema {system} deve registrar {need}.\n"
            "RF02. O sistema deve validar os dados informados.\n"
            "RF03. O sistema deve apresentar o resultado do registro.\n\n"
            "RNF01. Segurança: proteger dados sensíveis.\n"
            "RNF02. Desempenho: responder em tempo adequado.\n"
            "RNF03. Disponibilidade: registrar falhas de integração."
        )

    def generate_acceptance_criteria(self, request: AiRequest) -> AiResponse:
        _, need, _, _ = self._data(request)
        return self._response(
            f"- A necessidade '{need}' é registrada.\n"
            "- Campos obrigatórios são validados."
        )

    def generate_test_cases(self, request: AiRequest) -> AiResponse:
        return self._response(
            "CT01. Validar registro com dados válidos.\n"
            "CT02. Validar mensagem para dados inválidos."
        )

    def generate_tasks(self, request: AiRequest) -> AiResponse:
        return self._response(
            "- Análise\n- Desenvolvimento\n- Testes\n- Homologação\n- Implantação"
        )

    def generate_risks(self, request: AiRequest) -> AiResponse:
        return self._response(
            "- Indisponibilidade de integração.\n- Dados incompletos da demanda."
        )

    def summarize(self, request: AiRequest) -> AiResponse:
        _, need, benefit, system = self._data(request)
        return self._response(f"Resumo Executivo: {system} — {need}. Benefício: {benefit}.")

    def health(self) -> bool:
        return True
