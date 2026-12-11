"""Error types for EduCode."""


class EduCodeError(Exception):
    """An error detected while reading, parsing or running an EduCode program.

    ``line`` and ``column`` are 1-based positions in the source file. When both
    are known, :meth:`format` renders the offending source line with a caret
    underneath the token that caused the error.
    """

    def __init__(self, message, line=None, column=None, hint=None):
        self.message = message
        self.line = line
        self.column = column
        self.hint = hint
        super().__init__(message)

    def format(self, source_lines=None):
        """Render this error as a human-readable block with a caret marker."""
        if self.line is None or self.column is None:
            lines = ["EduCode error: " + self.message]
            if self.hint:
                lines.append("Hint: " + self.hint)
            return "\n".join(lines)

        lines = [f"EduCode error on line {self.line}, column {self.column}:", ""]
        line_text = ""
        if source_lines and 1 <= self.line <= len(source_lines):
            line_text = source_lines[self.line - 1].rstrip("\r\n")
        if line_text:
            lines.append(f"    {line_text}")
            caret_column = min(self.column, len(line_text) + 1)
            lines.append(" " * (4 + caret_column - 1) + "^")
        lines.append("")
        lines.append(self.message)
        if self.hint:
            lines.append("Hint: " + self.hint)
        return "\n".join(lines)
