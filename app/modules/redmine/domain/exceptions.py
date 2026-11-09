"""Exceções de domínio para operações de issue no Redmine."""


class RedmineIssueCreationError(Exception):
    """Falha sanitizada durante a criação de uma issue no Redmine."""

    def __init__(
        self,
        *,
        category: str,
        user_message: str,
        status_code: int | None = None,
        error_count: int = 0,
    ) -> None:
        super().__init__(category)
        self.category = category
        self.user_message = user_message
        self.status_code = status_code
        self.error_count = error_count


class RedmineIssueUpdateError(Exception):
    """Falha sanitizada durante alteração de uma issue no Redmine."""

    def __init__(
        self, user_message: str, status_code: int | None = None, *, uncertain: bool = False,
    ) -> None:
        super().__init__(user_message)
        self.user_message = user_message
        self.status_code = status_code
        self.uncertain = uncertain

    @classmethod
    def unconfirmed(cls, status_code: int = 503):
        return cls(
            "Resultado incerto no Redmine. Confira o histórico oficial antes de reenviar.",
            status_code, uncertain=True,
        )
