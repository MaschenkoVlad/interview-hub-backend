"""Build diagnostics intentionally omit source text and underlying exception values."""


class ContentValidationError(ValueError):
    def __init__(self, code: str, source: str, line: int | None = None) -> None:
        self.code = code
        self.source = source
        self.line = line
        location = f"{source}:{line}" if line is not None else source
        super().__init__(f"{location}: {code}")
