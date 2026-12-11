"""The editable grammar table that defines the EduCode language.

Nothing in the lexer, parser or interpreter hard-codes a language rule: they
all ask an instance of :class:`Grammar` what keywords, operators,
built-in functions, constants and delimiters exist. The table is normally read
from ``grammar.json``, which users may edit at any time.
"""

import json
import re

from .errors import EduCodeError

# The operations a built-in function may perform on a variable's value.
BUILTIN_KINDS = ("power", "log", "sqrt", "abs")

# Comparison symbols that may appear in the grammar table.
COMPARISON_SYMBOLS = ("==", "!=", ">", "<", ">=", "<=")

IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

# The fallback grammar used when no grammar.json file can be found. It is kept
# identical to the grammar.json shipped at the repository root.
DEFAULT_GRAMMAR = {
    "version": 2,
    "description": "The EduCode grammar table. Edit this file to change the language.",
    "keywords": {
        "declare": ["variable"],
        "print": ["print"],
        "if": ["if"],
        "then": ["then"],
        "do": ["do"],
        "else": ["else"],
        "loop": ["loop"],
    },
    "comparisons": {
        "equals": "==",
        "is not": "!=",
        "greater than": ">",
        "less than": "<",
        "at least": ">=",
        "at most": "<=",
    },
    "operators": {
        "+": {"precedence": 1, "associativity": "left"},
        "-": {"precedence": 1, "associativity": "left"},
        "*": {"precedence": 2, "associativity": "left"},
        "/": {"precedence": 2, "associativity": "left"},
        "%": {"precedence": 2, "associativity": "left"},
        "^": {"precedence": 3, "associativity": "right"},
    },
    "builtins": {
        "square": {"description": "Replaces the variable's value with its square.", "kind": "power", "argument": 2},
        "cube": {"description": "Replaces the variable's value with its cube.", "kind": "power", "argument": 3},
        "ln": {"description": "Replaces the variable's value with its natural logarithm.", "kind": "log"},
        "log": {"description": "Replaces the variable's value with its base-10 logarithm.", "kind": "log", "base": 10},
        "sqrt": {"description": "Replaces the variable's value with its square root.", "kind": "sqrt"},
        "abs": {"description": "Replaces the variable's value with its absolute value.", "kind": "abs"},
    },
    "constants": {
        "e": 2.718281828459045,
        "pi": 3.141592653589793,
    },
    "string_delimiter": "\"",
    "block_delimiter": ":",
    "line_comment": "#",
}


class Grammar:
    """A parsed and validated grammar table.

    Create one with :meth:`load` (from a JSON file) or :meth:`default` (the
    built-in fallback). Validation happens eagerly so that a broken edit to
    ``grammar.json`` produces a clear message instead of a confusing crash
    later on.
    """

    def __init__(self, data):
        if not isinstance(data, dict):
            raise EduCodeError("The grammar table must be a JSON object.")
        self.raw = data

        self.keywords = self._load_keywords(data.get("keywords", {}))
        self.comparisons = self._load_comparisons(data.get("comparisons", {}))
        self.operators = self._load_operators(data.get("operators", {}))
        self.builtins = self._load_builtins(data.get("builtins", {}))
        self.constants = self._load_constants(data.get("constants", {}))

        self.string_delimiter = self._load_single_char(data, "string_delimiter", '"')
        self.block_delimiter = self._load_single_char(data, "block_delimiter", ":")
        self.line_comment = self._load_single_char(data, "line_comment", "#")

        self._build_lookup_tables()

    # ------------------------------------------------------------------ loading

    @classmethod
    def load(cls, path):
        """Read and validate a grammar table from a JSON file."""
        try:
            with open(path, "r", encoding="utf-8-sig") as handle:
                data = json.load(handle)
        except OSError as exc:
            raise EduCodeError(f"Cannot read grammar table '{path}': {exc.strerror}") from exc
        except json.JSONDecodeError as exc:
            raise EduCodeError(
                f"'{path}' is not valid JSON: {exc.msg} (line {exc.lineno}, column {exc.colno})"
            ) from exc
        return cls(data)

    @classmethod
    def default(cls):
        """The built-in fallback grammar (used when no grammar.json is found)."""
        return cls(DEFAULT_GRAMMAR)

    # ----------------------------------------------------------------- validation

    @staticmethod
    def _check_identifier(name, what):
        if not IDENTIFIER_RE.match(name):
            raise EduCodeError(
                f"{what} '{name}' must be a word: letters, digits and underscores, "
                "not starting with a digit."
            )

    def _load_keywords(self, raw):
        if not isinstance(raw, dict):
            raise EduCodeError("'keywords' must be an object mapping keyword names to words.")
        result = {}
        for name, phrases in raw.items():
            self._check_identifier(name, "keyword name")
            if isinstance(phrases, str):
                phrases = [phrases]
            if not isinstance(phrases, list) or not phrases:
                raise EduCodeError(f"Keyword '{name}' must be a word or a list of words.")
            normalized = []
            for phrase in phrases:
                if not isinstance(phrase, str) or not IDENTIFIER_RE.match(" ".join(phrase.split())):
                    raise EduCodeError(
                        f"Keyword '{name}' contains invalid word(s): {phrase!r}. "
                        "Multi-word keywords are written as lists, e.g. [\"is not\"]."
                    )
                normalized.append(tuple(phrase.lower().split()))
            result[name] = normalized
        return result

    def _load_comparisons(self, raw):
        if not isinstance(raw, dict):
            raise EduCodeError("'comparisons' must be an object mapping phrases to symbols.")
        result = {}
        for phrase, symbol in raw.items():
            if symbol not in COMPARISON_SYMBOLS:
                raise EduCodeError(
                    f"Comparison '{phrase}' maps to invalid symbol {symbol!r}. "
                    f"Allowed symbols: {', '.join(COMPARISON_SYMBOLS)}"
                )
            words = tuple(phrase.lower().split())
            if not all(IDENTIFIER_RE.match(word) for word in words):
                raise EduCodeError(f"Comparison phrase '{phrase}' contains invalid words.")
            result[words] = symbol
        return result

    def _load_operators(self, raw):
        if not isinstance(raw, dict):
            raise EduCodeError("'operators' must be an object mapping symbols to settings.")
        result = {}
        for symbol, spec in raw.items():
            if len(symbol) != 1:
                raise EduCodeError(
                    f"Operator '{symbol}' must be a single character "
                    "(e.g. '+', '*', '%', '^')."
                )
            if not isinstance(spec, dict):
                raise EduCodeError(f"Operator '{symbol}' must be an object with 'precedence' and 'associativity'.")
            precedence = spec.get("precedence")
            associativity = spec.get("associativity", "left")
            if not isinstance(precedence, int) or precedence < 1:
                raise EduCodeError(f"Operator '{symbol}' needs a positive integer 'precedence'.")
            if associativity not in ("left", "right"):
                raise EduCodeError(
                    f"Operator '{symbol}' has invalid 'associativity' {associativity!r} "
                    "(use 'left' or 'right')."
                )
            result[symbol] = {"precedence": precedence, "associativity": associativity}
        return result

    def _load_builtins(self, raw):
        if not isinstance(raw, dict):
            raise EduCodeError("'builtins' must be an object mapping function names to settings.")
        result = {}
        for name, spec in raw.items():
            self._check_identifier(name, "built-in function name")
            if not isinstance(spec, dict):
                raise EduCodeError(f"Built-in '{name}' must be an object with a 'kind'.")
            kind = spec.get("kind")
            if kind not in BUILTIN_KINDS:
                raise EduCodeError(
                    f"Built-in '{name}' has invalid kind {kind!r}. "
                    f"Allowed kinds: {', '.join(BUILTIN_KINDS)}"
                )
            validated = {"kind": kind}
            if "description" in spec:
                validated["description"] = str(spec["description"])
            if kind == "power":
                argument = spec.get("argument")
                if not isinstance(argument, (int, float)) or isinstance(argument, bool):
                    raise EduCodeError(f"Built-in '{name}' (kind 'power') needs a numeric 'argument'.")
                validated["argument"] = argument
            if kind == "log":
                base = spec.get("base")
                if base is not None and (not isinstance(base, (int, float)) or base <= 0):
                    raise EduCodeError(f"Built-in '{name}' (kind 'log') needs a positive numeric 'base'.")
                validated["base"] = base
            result[name] = validated
        return result

    def _load_constants(self, raw):
        if not isinstance(raw, dict):
            raise EduCodeError("'constants' must be an object mapping names to numbers.")
        result = {}
        for name, value in raw.items():
            self._check_identifier(name, "constant name")
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise EduCodeError(f"Constant '{name}' must be a number.")
            result[name] = float(value)
        return result

    def _load_single_char(self, data, field, fallback):
        value = data.get(field, fallback)
        if not isinstance(value, str) or len(value) != 1:
            raise EduCodeError(f"'{field}' must be a single character (got {value!r}).")
        return value

    # ------------------------------------------------------------ derived tables

    def _build_lookup_tables(self):
        """Precompute case-insensitive lookup structures used by the lexer/parser."""
        # phrase -> keyword name, longest phrases first so multi-word keywords win.
        self.phrase_map = []
        for name, phrases in self.keywords.items():
            for words in phrases:
                self.phrase_map.append((words, ("keyword", name)))
        for words, symbol in self.comparisons.items():
            self.phrase_map.append((words, ("comparison", symbol)))
        self.phrase_map.sort(key=lambda entry: len(entry[0]), reverse=True)

        # keyword phrase -> keyword name (single-word lookups only).
        self.keyword_lookup = {}
        for name, phrases in self.keywords.items():
            for words in phrases:
                self.keyword_lookup[" ".join(words)] = name

        # comparison phrase -> symbol.
        self.comparison_lookup = {" ".join(words): symbol for words, symbol in self.comparisons.items()}

        # The set of comparison symbols used by the parser to tell comparisons
        # apart from arithmetic operators when building AST nodes.
        self.comparison_symbols_set = set(self.comparisons.values())

        # Names that may never be used as variables: keywords, comparisons,
        # built-ins and constants. Compared case-insensitively.
        reserved = set()
        for phrases in self.keywords.values():
            for words in phrases:
                reserved.update(words)
        for words in self.comparisons:
            reserved.update(words)
        reserved.update(self.builtins)
        reserved.update(self.constants)
        self.reserved_names = {name.lower() for name in reserved}

    # ------------------------------------------------------------------ helpers

    def is_reserved(self, name):
        """True if ``name`` may not be used as a variable (keywords, built-ins, constants...)."""
        return name.lower() in self.reserved_names

    def describe(self):
        """A short human summary of the grammar, useful for debugging."""
        return (
            f"keywords: {', '.join(sorted(self.keywords))}, "
            f"comparisons: {', '.join(sorted(' '.join(w) for w in self.comparisons))}, "
            f"operators: {', '.join(sorted(self.operators))}, "
            f"builtins: {', '.join(sorted(self.builtins))}, "
            f"constants: {', '.join(sorted(self.constants))}"
        )
