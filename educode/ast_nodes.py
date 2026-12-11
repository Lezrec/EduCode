"""The abstract syntax tree (AST) node types produced by the parser.

Every node carries the line and column it came from so the interpreter can
report errors at the right place in the source file.
"""


class Number:
    """A numeric literal, e.g. ``42`` or ``2.5``."""

    def __init__(self, value, line, column):
        self.value = float(value)
        self.line = line
        self.column = column

    def __repr__(self):
        return f"Number({self.value})"


class StringLiteral:
    """A string literal, e.g. ``\"hello\"``."""

    def __init__(self, value, line, column):
        self.value = str(value)
        self.line = line
        self.column = column

    def __repr__(self):
        return f"StringLiteral({self.value!r})"


class VariableRef:
    """A reference to a variable by name, resolved when the program runs."""

    def __init__(self, name, line, column):
        self.name = name
        self.line = line
        self.column = column

    def __repr__(self):
        return f"VariableRef({self.name!r})"


class ConstantRef:
    """A reference to a constant from the grammar table, e.g. ``pi``."""

    def __init__(self, name, line, column):
        self.name = name
        self.line = line
        self.column = column

    def __repr__(self):
        return f"ConstantRef({self.name!r})"


class UnaryExpression:
    """A prefix operation such as unary minus: ``-x``."""

    def __init__(self, operator, operand):
        self.operator = operator
        self.operand = operand

    @property
    def line(self):
        return self.operand.line

    @property
    def column(self):
        return self.operand.column


class BinaryExpression:
    """An arithmetic operation: ``a + b``, ``a * b`` and so on."""

    def __init__(self, operator, left, right):
        self.operator = operator
        self.left = left
        self.right = right

    @property
    def line(self):
        return self.left.line

    @property
    def column(self):
        return self.left.column


class Comparison:
    """A comparison between two values: ``x equals 5``."""

    def __init__(self, operator, left, right):
        self.operator = operator
        self.left = left
        self.right = right

    @property
    def line(self):
        return self.left.line

    @property
    def column(self):
        return self.left.column


class DeclareStatement:
    """``variable x = 2`` - introduces a new variable."""

    def __init__(self, name, value, line, column):
        self.name = name
        self.value = value
        self.line = line
        self.column = column


class AssignStatement:
    """``x = 3`` - changes the value of an existing variable."""

    def __init__(self, name, value, line, column):
        self.name = name
        self.value = value
        self.line = line
        self.column = column


class PrintStatement:
    """``print x`` - writes a value to the console."""

    def __init__(self, expression, line, column):
        self.expression = expression
        self.line = line
        self.column = column


class BuiltinStatement:
    """``square x`` - applies a built-in function to a variable in place."""

    def __init__(self, builtin, target, line, column):
        self.builtin = builtin
        self.target = target
        self.line = line
        self.column = column


class IfStatement:
    """``if x equals 5 then do : ... : [else :] ... :``."""

    def __init__(self, condition, body, else_body, line, column):
        self.condition = condition
        self.body = body
        self.else_body = else_body
        self.line = line
        self.column = column


class LoopStatement:
    """``loop 10 : ... :`` - repeats a block a fixed number of times."""

    def __init__(self, count, body, line, column):
        self.count = count
        self.body = body
        self.line = line
        self.column = column


class Program:
    """The root node: a whole EduCode program."""

    def __init__(self, statements):
        self.statements = statements
