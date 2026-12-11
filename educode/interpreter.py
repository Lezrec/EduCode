"""Tree-walking interpreter for EduCode programs.

The interpreter executes the AST produced by the parser. Variables live in a
flat name-to-value table; values are either numbers (Python floats) or strings.
Type rules are enforced with clear error messages instead of failing silently,
which is what the original 2017 implementation did.
"""

import math

from . import ast_nodes as ast
from .errors import EduCodeError


def format_number(value):
    """Format a numeric value for printing: 3.0 becomes '3', 2.5 stays '2.5'."""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return repr(value)


def type_name(value):
    """A friendly description of a value's type, used in error messages."""
    if isinstance(value, bool):
        return "a boolean"
    if isinstance(value, str):
        return "a string"
    return "a number"


class Interpreter:
    """Executes EduCode programs against the grammar table it was built with."""

    def __init__(self, grammar):
        self.grammar = grammar
        self.variables = {}  # name -> float or str

    # ------------------------------------------------------------------ running

    def run(self, program):
        for statement in program.statements:
            self.execute(statement)

    def execute(self, node):
        handlers = {
            ast.DeclareStatement: self._execute_declare,
            ast.AssignStatement: self._execute_assign,
            ast.PrintStatement: self._execute_print,
            ast.BuiltinStatement: self._execute_builtin,
            ast.IfStatement: self._execute_if,
            ast.LoopStatement: self._execute_loop,
        }
        handler = handlers.get(type(node))
        if handler is None:
            raise EduCodeError(f"Cannot execute {type(node).__name__}", node.line, node.column)
        handler(node)

    # -------------------------------------------------------------- statements

    def _execute_declare(self, node):
        if node.name in self.variables:
            raise EduCodeError(
                f"Variable '{node.name}' is already defined",
                node.line,
                node.column,
                hint=f"Use '{node.name} = ...' to change its value instead.",
            )
        self.variables[node.name] = self._evaluate(node.value)

    def _execute_assign(self, node):
        if node.name not in self.variables:
            raise EduCodeError(
                f"Unknown variable '{node.name}'",
                node.line,
                node.column,
                hint=f"Declare it first with 'variable {node.name} = ...'.",
            )
        value = self._evaluate(node.value)
        existing = self.variables[node.name]
        if isinstance(existing, str) != isinstance(value, str):
            raise EduCodeError(
                f"Cannot assign {type_name(value)} to '{node.name}' because it holds {type_name(existing)}",
                node.line,
                node.column,
            )
        self.variables[node.name] = value

    def _execute_print(self, node):
        value = self._evaluate(node.expression)
        if isinstance(value, float):
            value = format_number(value)
        print(value, flush=True)

    def _execute_builtin(self, node):
        spec = self.grammar.builtins[node.builtin]
        if node.target not in self.variables:
            raise EduCodeError(
                f"Unknown variable '{node.target}'",
                node.line,
                node.column,
                hint=f"Declare it first with 'variable {node.target} = ...'.",
            )
        value = self.variables[node.target]
        if isinstance(value, str):
            raise EduCodeError(
                f"Built-in '{node.builtin}' needs a number but '{node.target}' holds a string",
                node.line,
                node.column,
            )

        kind = spec["kind"]
        try:
            if kind == "power":
                result = value ** spec["argument"]
            elif kind == "log":
                if value <= 0:
                    raise ValueError("not a positive number")
                base = spec.get("base")
                result = math.log(value, base) if base else math.log(value)
            elif kind == "sqrt":
                if value < 0:
                    raise ValueError("negative number has no real square root")
                result = math.sqrt(value)
            elif kind == "abs":
                result = abs(value)
        except ValueError:
            description = spec.get("description", f"built-in '{node.builtin}'")
            raise EduCodeError(
                f"Cannot apply '{node.builtin}' to {value} ({description})",
                node.line,
                node.column,
            ) from None

        if isinstance(result, complex):
            raise EduCodeError(
                f"'{node.builtin}' produced a value that is not a real number",
                node.line,
                node.column,
            )
        self.variables[node.target] = float(result)

    def _execute_if(self, node):
        condition = self._evaluate(node.condition)
        if not isinstance(condition, bool):
            raise EduCodeError(
                "An 'if' condition must be true or false",
                node.line,
                node.column,
            )
        body = node.body if condition else node.else_body
        if body:
            for statement in body:
                self.execute(statement)

    def _execute_loop(self, node):
        count_value = self._evaluate(node.count)
        if isinstance(count_value, str) or not float(count_value).is_integer() or count_value < 0:
            raise EduCodeError(
                f"'loop' needs a whole number of times but got {format_number(count_value)}",
                node.line,
                node.column,
            )
        iterations = int(count_value)

        for _ in range(iterations):
            names_before = set(self.variables)
            try:
                for statement in node.body:
                    self.execute(statement)
            finally:
                # Variables declared inside the loop body only live for one
                # iteration; assignments to variables from outside persist.
                for name in set(self.variables) - names_before:
                    del self.variables[name]

    # -------------------------------------------------------------- expressions

    def _evaluate(self, node):
        if isinstance(node, ast.Number):
            return node.value

        if isinstance(node, ast.StringLiteral):
            return node.value

        if isinstance(node, ast.VariableRef):
            if node.name in self.variables:
                return self.variables[node.name]
            if node.name in self.grammar.constants:
                return self.grammar.constants[node.name]
            raise EduCodeError(
                f"Unknown variable '{node.name}'",
                node.line,
                node.column,
                hint="Variables must be declared with 'variable name = value' before they are used.",
            )

        if isinstance(node, ast.ConstantRef):
            return self.grammar.constants[node.name]

        if isinstance(node, ast.UnaryExpression):
            value = self._require_number(self._evaluate(node.operand), "the operand of '-'", node)
            return -value

        if isinstance(node, ast.BinaryExpression):
            left = self._evaluate(node.left)
            right = self._evaluate(node.right)
            operator = node.operator

            if operator == "+":
                if isinstance(left, str) and isinstance(right, str):
                    return left + right
                if isinstance(left, str) or isinstance(right, str):
                    raise EduCodeError(
                        f"Cannot add {type_name(left)} to {type_name(right)}",
                        node.line,
                        node.column,
                        hint="Only numbers can be added together (strings are joined with '+').",
                    )
                self._require_number(left, "the left side of '+'", node)
                self._require_number(right, "the right side of '+'", node)
                return left + right

            if operator == "-":
                left = self._require_number(left, "the left side of '-'", node)
                right = self._require_number(right, "the right side of '-'", node)
                return left - right

            if operator == "*":
                left = self._require_number(left, "the left side of '*'", node)
                right = self._require_number(right, "the right side of '*'", node)
                return left * right

            if operator == "/":
                left = self._require_number(left, "the left side of '/'", node)
                right = self._require_number(right, "the right side of '/'", node)
                if right == 0:
                    raise EduCodeError("Division by zero", node.line, node.column)
                return left / right

            if operator == "%":
                left = self._require_number(left, "the left side of '%'", node)
                right = self._require_number(right, "the right side of '%'", node)
                if right == 0:
                    raise EduCodeError("Modulo by zero", node.line, node.column)
                return math.fmod(left, right)

            if operator == "^":
                left = self._require_number(left, "the base of '^'", node)
                right = self._require_number(right, "the exponent of '^'", node)
                try:
                    return math.pow(left, right)
                except ValueError:
                    raise EduCodeError(
                        f"Cannot raise {left} to the power {right}",
                        node.line,
                        node.column,
                    ) from None

            raise EduCodeError(
                f"Unknown operator '{operator}'",
                node.line,
                node.column,
            )

        if isinstance(node, ast.Comparison):
            left = self._evaluate(node.left)
            right = self._evaluate(node.right)
            if isinstance(left, str) != isinstance(right, str):
                raise EduCodeError(
                    f"Cannot compare {type_name(left)} to {type_name(right)}",
                    node.line,
                    node.column,
                )
            symbol = node.operator
            if symbol == "==":
                return left == right
            if symbol == "!=":
                return left != right
            if symbol == ">":
                return left > right
            if symbol == "<":
                return left < right
            if symbol == ">=":
                return left >= right
            if symbol == "<=":
                return left <= right
            raise EduCodeError(
                f"Unknown comparison '{symbol}'",
                node.line,
                node.column,
            )

        raise EduCodeError(f"Cannot evaluate {type(node).__name__}", node.line, node.column)

    def _require_number(self, value, description, node):
        if isinstance(value, str):
            raise EduCodeError(
                f"{description} must be a number but was {type_name(value)} '{value}'",
                node.line,
                node.column,
            )
        return float(value)
