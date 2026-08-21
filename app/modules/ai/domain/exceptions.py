"""Exceções sem dependência de provider ou transporte."""


class AiException(Exception):
    pass


class ProviderUnavailable(AiException):
    pass


class PromptException(AiException):
    pass


class GenerationException(AiException):
    pass
