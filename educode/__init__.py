"""EduCode - an educational programming language with an editable grammar table.

The package contains a small compiler pipeline:

    source text -> tokenize() -> Parser -> Program (AST) -> Interpreter.run()

Every language rule (keywords, operators, built-in functions, constants,
comparisons and block delimiters) is loaded from a JSON grammar table, so the
language itself can be changed by editing ``grammar.json`` - no Python code
changes required.
"""

from .errors import EduCodeError
from .grammar import DEFAULT_GRAMMAR, Grammar
from .lexer import Token, TokenKind, tokenize
from .parser import Parser
from .interpreter import Interpreter

__version__ = "2.0.0"

__all__ = [
    "EduCodeError",
    "DEFAULT_GRAMMAR",
    "Grammar",
    "Token",
    "TokenKind",
    "tokenize",
    "Parser",
    "Interpreter",
]
