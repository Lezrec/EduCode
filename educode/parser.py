"""Recursive-descent parser for EduCode.

The parser builds an AST from the token stream. Which statements exist, which
operators are legal and how tightly they bind all come from the grammar table,
not from this file - edit ``grammar.json`` to change the language.
"""

from . import ast_nodes as ast
from .errors import EduCodeError
from .lexer import TokenKind


class Parser:
    """Turns a token list into a :class:`~educode.ast_nodes.Program` AST."""

    def __init__(self, tokens, grammar):
        self.tokens = tokens
        self.grammar = grammar
        self.position = 0

    # ------------------------------------------------------------ token helpers

    def peek(self, offset=0):
        index = self.position + offset
        if index < len(self.tokens):
            return self.tokens[index]
        return self.tokens[-1]  # the EOF token

    def next_token(self):
        token = self.peek()
        self.position += 1
        return token

    def expect(self, kind, description):
        token = self.peek()
        if token.kind != kind:
            raise EduCodeError(
                f"Expected {description} but found {token.describe()}",
                token.line,
                token.column,
            )
        return self.next_token()

    def skip_separators(self):
        """Skip line breaks and semicolons (they only separate statements)."""
        while self.peek().kind in (TokenKind.NEWLINE, TokenKind.SEMICOLON):
            self.next_token()

    # ------------------------------------------------------------------ program

    def parse_program(self):
        statements = []
        self.skip_separators()
        while self.peek().kind != TokenKind.EOF:
            statements.append(self.parse_statement())
            self._expect_statement_end(allow_colon=False)
            self.skip_separators()
        return ast.Program(statements)

    def _expect_statement_end(self, allow_colon):
        token = self.peek()
        allowed = (TokenKind.NEWLINE, TokenKind.SEMICOLON, TokenKind.EOF)
        if allow_colon:
            allowed += (TokenKind.COLON,)
        if token.kind not in allowed:
            hint = "End each statement with a line break or a ';'."
            raise EduCodeError(
                f"Unexpected {token.describe()} after this statement", token.line, token.column, hint=hint
            )

    # ---------------------------------------------------------------- statements

    def parse_statement(self):
        token = self.peek()

        if token.kind == TokenKind.KEYWORD:
            keyword_name = self.grammar.keyword_lookup.get(token.value.lower())
            if keyword_name is None:
                raise EduCodeError(
                    f"'{token.value}' is not a statement keyword",
                    token.line,
                    token.column,
                    hint="Statements start with 'variable', 'print', 'if' or 'loop'.",
                )
            self.next_token()
            if keyword_name == "declare":
                return self._parse_declare(token)
            if keyword_name == "print":
                return self._parse_print(token)
            if keyword_name == "if":
                return self._parse_if(token)
            if keyword_name == "loop":
                return self._parse_loop(token)
            raise EduCodeError(
                f"Keyword '{token.value}' cannot start a statement",
                token.line,
                token.column,
            )

        if token.kind == TokenKind.WORD:
            self.next_token()
            if token.value in self.grammar.builtins:
                return self._parse_builtin_statement(token)
            return self._parse_assign_statement(token)

        raise EduCodeError(
            f"Unexpected {token.describe()} at the start of a statement",
            token.line,
            token.column,
            hint="Statements look like 'variable x = 1', 'print x' or 'square x'.",
        )

    def _parse_declare(self, keyword_token):
        name_token = self.expect(TokenKind.WORD, "a variable name after '" + keyword_token.value + "'")
        if self.grammar.is_reserved(name_token.value):
            raise EduCodeError(
                f"'{name_token.value}' is a reserved word (used by the language itself)",
                name_token.line,
                name_token.column,
            )
        self.expect(TokenKind.ASSIGN, "'=' after the variable name")
        value = self.parse_expression()
        return ast.DeclareStatement(name_token.value, value, keyword_token.line, keyword_token.column)

    def _parse_assign_statement(self, name_token):
        if self.grammar.is_reserved(name_token.value):
            raise EduCodeError(
                f"'{name_token.value}' is a reserved word and cannot be assigned to",
                name_token.line,
                name_token.column,
            )
        self.expect(TokenKind.ASSIGN, "'=' after the variable name")
        value = self.parse_expression()
        return ast.AssignStatement(name_token.value, value, name_token.line, name_token.column)

    def _parse_print(self, keyword_token):
        expression = self.parse_expression()
        return ast.PrintStatement(expression, keyword_token.line, keyword_token.column)

    def _parse_builtin_statement(self, builtin_token):
        target_token = self.expect(TokenKind.WORD, "a variable name after '" + builtin_token.value + "'")
        if self.grammar.is_reserved(target_token.value):
            raise EduCodeError(
                f"'{target_token.value}' is a reserved word and cannot be used here",
                target_token.line,
                target_token.column,
            )
        return ast.BuiltinStatement(builtin_token.value, target_token.value, builtin_token.line, builtin_token.column)

    def _parse_if(self, keyword_token):
        condition = self.parse_expression()
        if not isinstance(condition, ast.Comparison):
            raise EduCodeError(
                "The 'if' condition must be a comparison such as 'x equals 5'",
                condition.line,
                condition.column,
                hint="Example: if score at least 80 then do :",
            )
        self._expect_keyword("then", "'then' after the condition")
        self._expect_keyword("do", "'do' after 'then'")
        self.expect(TokenKind.COLON, "':' to open the 'if' block")
        body = self.parse_block()
        self.skip_separators()  # a line break may sit between ':' and 'else'

        else_body = None
        if self.peek().kind == TokenKind.KEYWORD and \
                self.grammar.keyword_lookup.get(self.peek().value.lower()) == "else":
            self.next_token()
            self.expect(TokenKind.COLON, "':' to open the 'else' block")
            else_body = self.parse_block()

        return ast.IfStatement(condition, body, else_body, keyword_token.line, keyword_token.column)

    def _parse_loop(self, keyword_token):
        count = self.parse_expression()
        self.expect(TokenKind.COLON, "':' to open the 'loop' block")
        body = self.parse_block()
        return ast.LoopStatement(count, body, keyword_token.line, keyword_token.column)

    def _expect_keyword(self, name, description):
        token = self.peek()
        if token.kind == TokenKind.KEYWORD and self.grammar.keyword_lookup.get(token.value.lower()) == name:
            return self.next_token()
        raise EduCodeError(
            f"Expected {description} but found {token.describe()}",
            token.line,
            token.column,
        )

    def parse_block(self):
        """Parse statements until the matching closing block delimiter.

        Nested blocks (an ``if`` inside a ``loop``, for example) consume their
        own delimiters recursively, so this loop only ever sees the one that
        closes *this* block.
        """
        statements = []
        while True:
            self.skip_separators()
            if self.peek().kind == TokenKind.COLON:
                break
            if self.peek().kind == TokenKind.EOF:
                raise EduCodeError(
                    "Unclosed block - it needs a closing '" + self.grammar.block_delimiter + "'",
                    self.peek().line,
                    1,
                    hint="Every 'if', 'loop' and 'else' block is opened and closed with '" + self.grammar.block_delimiter + "'.",
                )
            statements.append(self.parse_statement())
            self._expect_statement_end(allow_colon=True)
            self.skip_separators()
        self.expect(TokenKind.COLON, "the closing '" + self.grammar.block_delimiter + "' for this block")
        return statements

    # -------------------------------------------------------------- expressions

    def parse_expression(self, min_precedence=0):
        """Parse an expression using precedence climbing.

        Operators with a higher precedence bind tighter; comparisons always
        sit below every arithmetic operator (they get precedence 0).
        """
        left = self.parse_unary()
        while True:
            operator_info = self._peek_binary_operator(min_precedence)
            if operator_info is None:
                break
            symbol, precedence, associativity = operator_info
            self.next_token()
            right_minimum = precedence + 1 if associativity == "left" else precedence
            right = self.parse_expression(right_minimum)
            if symbol in self.grammar.comparison_symbols_set:
                left = ast.Comparison(symbol, left, right)
            else:
                left = ast.BinaryExpression(symbol, left, right)
        return left

    def _peek_binary_operator(self, min_precedence):
        """Return (symbol, precedence, associativity) for the next binary operator."""
        token = self.peek()

        if token.kind == TokenKind.KEYWORD:
            symbol = self.grammar.comparison_lookup.get(token.value.lower())
            if symbol is not None:
                return (symbol, 0, "left")  # comparisons bind looser than arithmetic
            return None

        if token.kind == TokenKind.OPERATOR and token.value in self.grammar.operators:
            spec = self.grammar.operators[token.value]
            if spec["precedence"] >= min_precedence:
                return (token.value, spec["precedence"], spec["associativity"])
            return None

        return None

    def parse_unary(self):
        token = self.peek()
        if token.kind == TokenKind.OPERATOR and token.value == "-":
            self.next_token()
            operand = self.parse_atom()
            return ast.UnaryExpression("-", operand)
        return self.parse_atom()

    def parse_atom(self):
        token = self.peek()

        if token.kind == TokenKind.NUMBER:
            self.next_token()
            return ast.Number(float(token.value), token.line, token.column)

        if token.kind == TokenKind.STRING:
            self.next_token()
            return ast.StringLiteral(token.value, token.line, token.column)

        if token.kind == TokenKind.WORD:
            if token.value in self.grammar.constants:
                self.next_token()
                return ast.ConstantRef(token.value, token.line, token.column)
            if self.grammar.is_reserved(token.value):
                raise EduCodeError(
                    f"'{token.value}' is a reserved word (used by the language itself)",
                    token.line,
                    token.column,
                )
            self.next_token()
            return ast.VariableRef(token.value, token.line, token.column)

        if token.kind == TokenKind.LPAREN:
            self.next_token()
            expression = self.parse_expression()
            self.expect(TokenKind.RPAREN, "')' to close the parentheses")
            return expression

        raise EduCodeError(
            f"Expected a value but found {token.describe()}",
            token.line,
            token.column,
            hint="Values are numbers, strings, variable names or ( ... ) groups.",
        )
