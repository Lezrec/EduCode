"""Tokenizer for EduCode source text.

The lexer turns characters into tokens and then merges runs of words into
keyword tokens whenever they match a phrase from the grammar table (this is
what makes multi-word keywords like ``is not`` work). Every token remembers
its line and column so later errors can point at the exact spot in the source.
"""

import re

from .errors import EduCodeError


class TokenKind:
    NUMBER = "NUMBER"
    STRING = "STRING"
    WORD = "WORD"
    KEYWORD = "KEYWORD"
    OPERATOR = "OPERATOR"
    ASSIGN = "ASSIGN"
    LPAREN = "LPAREN"
    RPAREN = "RPAREN"
    COLON = "COLON"          # block delimiter (open or close)
    SEMICOLON = "SEMICOLON"
    NEWLINE = "NEWLINE"
    EOF = "EOF"


class Token:
    __slots__ = ("kind", "value", "line", "column")

    def __init__(self, kind, value, line, column):
        self.kind = kind
        self.value = value
        self.line = line
        self.column = column

    def describe(self):
        if self.kind == TokenKind.EOF:
            return "end of file"
        if self.kind in (TokenKind.NEWLINE,):
            return "line break"
        if self.kind in (TokenKind.SEMICOLON, TokenKind.COLON):
            return f"'{self.value}'"
        return f"{self.kind.lower()} '{self.value}'"

    def __repr__(self):
        return f"Token({self.kind}, {self.value!r}, line {self.line})"


_IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")
_STRING_ESCAPES = {"n": "\n", "t": "\t", "r": "\r"}


def tokenize(source, grammar):
    """Turn EduCode source text into a list of tokens ending with an EOF token."""
    tokens = []
    delimiter = grammar.string_delimiter
    comment_char = grammar.line_comment
    block_char = grammar.block_delimiter

    pos = 0
    line = 1
    column = 1
    length = len(source)

    def advance(count=1):
        nonlocal pos, line, column
        for _ in range(count):
            if source[pos] == "\n":
                line += 1
                column = 1
            else:
                column += 1
            pos += 1

    while pos < length:
        char = source[pos]

        # Line breaks are tokens: statements end at a line break.
        if char == "\n":
            tokens.append(Token(TokenKind.NEWLINE, "\n", line, column))
            advance()
            continue

        # Spaces and tabs are skipped (carriage returns included).
        if char in " \t\r":
            advance()
            continue

        # Comments run to the end of the line.
        if char == comment_char:
            while pos < length and source[pos] != "\n":
                advance()
            continue

        # String literals (delimiter configurable, escapes like \n and \t allowed).
        if char == delimiter:
            start_line, start_column = line, column
            advance()  # opening delimiter
            contents = []
            closed = False
            while pos < length:
                current = source[pos]
                if current == "\\":
                    if pos + 1 >= length:
                        break
                    escaped = source[pos + 1]
                    contents.append(_STRING_ESCAPES.get(escaped, escaped))
                    advance(2)
                elif current == delimiter:
                    closed = True
                    advance()
                    break
                elif current == "\n":
                    break
                else:
                    contents.append(current)
                    advance()
            if not closed:
                raise EduCodeError(
                    "Unterminated string literal - it needs a closing '" + delimiter + "'",
                    start_line,
                    start_column,
                )
            tokens.append(Token(TokenKind.STRING, "".join(contents), start_line, start_column))
            continue

        # Block delimiters (':') and optional statement separators (';').
        if char == block_char:
            tokens.append(Token(TokenKind.COLON, char, line, column))
            advance()
            continue
        if char == ";":
            tokens.append(Token(TokenKind.SEMICOLON, char, line, column))
            advance()
            continue

        # Parentheses are structural grouping, not operators.
        if char == "(":
            tokens.append(Token(TokenKind.LPAREN, char, line, column))
            advance()
            continue
        if char == ")":
            tokens.append(Token(TokenKind.RPAREN, char, line, column))
            advance()
            continue

        # '=' is the assignment sign.
        if char == "=":
            tokens.append(Token(TokenKind.ASSIGN, char, line, column))
            advance()
            continue

        # Numbers.
        match = _NUMBER_RE.match(source, pos)
        if match and not (char.isalpha() or char == "_"):
            text = match.group(0)
            tokens.append(Token(TokenKind.NUMBER, text, line, column))
            advance(len(text))
            continue

        # Words (identifiers) and keywords are merged afterwards.
        if char.isalpha() or char == "_":
            match = _IDENT_RE.match(source, pos)
            text = match.group(0)
            tokens.append(Token(TokenKind.WORD, text, line, column))
            advance(len(text))
            continue

        # Anything else that is not alphanumeric is treated as an operator
        # character; the grammar table decides which ones are legal.
        tokens.append(Token(TokenKind.OPERATOR, char, line, column))
        advance()

    tokens.append(Token(TokenKind.EOF, "", line, column))
    return _merge_keywords(tokens, grammar)


def _merge_keywords(tokens, grammar):
    """Merge runs of WORD tokens into KEYWORD tokens when they match a grammar phrase.

    Phrases are matched greedily, longest first, so a three-word keyword would
    win over a two-word one starting at the same position.
    """
    merged = []
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token.kind != TokenKind.WORD:
            merged.append(token)
            index += 1
            continue

        match_info = None
        for words, info in grammar.phrase_map:
            phrase_length = len(words)
            if index + phrase_length > len(tokens):
                continue
            following = tokens[index:index + phrase_length]
            if all(word.kind == TokenKind.WORD for word in following) and \
                    [word.value.lower() for word in following] == list(words):
                match_info = (info, " ".join(word.value for word in following), phrase_length)
                break

        if match_info is None:
            merged.append(token)
            index += 1
            continue

        info, text, phrase_length = match_info
        merged.append(Token(TokenKind.KEYWORD, text, token.line, token.column))
        index += phrase_length

    return merged
