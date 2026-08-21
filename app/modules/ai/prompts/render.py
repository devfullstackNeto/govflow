"""Renderização mínima de placeholders {{variavel}}, sem Jinja."""

import re


class PromptRender:
    _placeholder = re.compile(r"{{\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*}}")

    def render(self, text: str, values: dict[str, str]) -> str:
        missing = [name for name in self._placeholder.findall(text) if name not in values]
        if missing:
            missing_names = ", ".join(sorted(set(missing)))
            raise ValueError(f"Variáveis obrigatórias ausentes: {missing_names}")
        return self._placeholder.sub(lambda match: values[match.group(1)], text)
