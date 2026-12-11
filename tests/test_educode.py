"""Tests for the EduCode interpreter.

Run from the repository root with:

    python -m unittest discover -s tests -v
"""

import contextlib
import copy
import io
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from educode import DEFAULT_GRAMMAR, Grammar, Interpreter, Parser, tokenize
from educode.errors import EduCodeError


def run_source(source, grammar=None):
    """Run an EduCode program and return its printed output as a list of lines."""
    if grammar is None:
        grammar = Grammar.default()
    tokens = tokenize(source, grammar)
    program = Parser(tokens, grammar).parse_program()
    captured = io.StringIO()
    with contextlib.redirect_stdout(captured):
        Interpreter(grammar).run(program)
    return [line for line in captured.getvalue().splitlines() if line != ""]


def assert_fails(testcase, source, grammar=None, message_part=None):
    """Assert that running ``source`` raises an EduCodeError."""
    with testcase.assertRaises(EduCodeError) as raised:
        run_source(source, grammar)
    if message_part is not None:
        testcase.assertIn(message_part, str(raised.exception))
    return raised.exception


class LexerTests(unittest.TestCase):
    def test_tokens_carry_line_and_column(self):
        tokens = tokenize("variable x = 5", Grammar.default())
        self.assertEqual(tokens[0].kind, "KEYWORD")
        self.assertEqual(tokens[0].line, 1)
        self.assertEqual(tokens[0].column, 1)
        self.assertEqual(tokens[-1].kind, "EOF")

    def test_string_escapes(self):
        self.assertEqual(run_source('print "a\\nb"'), ["a", "b"])
        self.assertEqual(run_source('print "say \\"hi\\""'), ['say "hi"'])

    def test_comments_and_semicolons(self):
        self.assertEqual(
            run_source("variable x = 5 ; print x # done"),
            ["5"],
        )

    def test_unterminated_string(self):
        assert_fails(self, 'print "oops', message_part="Unterminated string")

    def test_multi_word_keyword_phrase(self):
        self.assertEqual(
            run_source('variable x = 5\nif x is not 3 then do :\nprint "not three"\n:'),
            ["not three"],
        )

    def test_keywords_are_case_insensitive(self):
        self.assertEqual(run_source("Variable x = 1\nPrint x"), ["1"])


class StatementTests(unittest.TestCase):
    def test_declare_and_print(self):
        self.assertEqual(run_source("variable x = 5\nprint x"), ["5"])

    def test_string_variable(self):
        self.assertEqual(run_source('variable name = "Ada"\nprint name'), ["Ada"])

    def test_reassignment(self):
        self.assertEqual(
            run_source("variable x = 1\nx = 2\nprint x"),
            ["2"],
        )

    def test_duplicate_declaration_fails(self):
        assert_fails(self, "variable x = 1\nvariable x = 2", message_part="already defined")

    def test_unknown_variable_fails(self):
        assert_fails(self, "print missing", message_part="Unknown variable 'missing'")

    def test_assign_to_unknown_variable_fails(self):
        assert_fails(self, "missing = 1", message_part="Unknown variable")

    def test_type_mismatch_on_reassignment_fails(self):
        assert_fails(
            self,
            'variable x = 1\nx = "hi"',
            message_part="Cannot assign a string to 'x'",
        )

    def test_reserved_word_cannot_be_a_variable(self):
        assert_fails(self, "variable square = 1", message_part="reserved")
        assert_fails(self, "variable pi = 3", message_part="reserved")

    def test_semicolons_may_end_statements(self):
        self.assertEqual(run_source("variable x = 5; print x"), ["5"])

    def test_missing_statement_separator_fails(self):
        assert_fails(self, "print 1 print 2", message_part="after this statement")


class ExpressionTests(unittest.TestCase):
    def test_multiplication_binds_tighter_than_addition(self):
        self.assertEqual(run_source("print 2 + 3 * 4"), ["14"])

    def test_parentheses_group_expressions(self):
        self.assertEqual(run_source("print (2 + 3) * 4"), ["20"])

    def test_unary_minus(self):
        self.assertEqual(run_source("variable n = 5\nprint -n"), ["-5"])

    def test_exponentiation_is_right_associative(self):
        self.assertEqual(run_source("print 2 ^ 3"), ["8"])
        self.assertEqual(run_source("print 2 ^ 3 ^ 2"), ["512"])  # 2^(3^2), not (2^3)^2

    def test_modulo(self):
        self.assertEqual(run_source("print 7 % 4"), ["3"])

    def test_string_concatenation(self):
        self.assertEqual(
            run_source('variable a = "Hello"\nprint a + ", world!"'),
            ["Hello, world!"],
        )

    def test_cannot_add_string_to_number(self):
        assert_fails(self, 'print "a" + 1', message_part="Cannot add")

    def test_division_by_zero_fails(self):
        assert_fails(self, "print 1 / 0", message_part="Division by zero")

    def test_modulo_by_zero_fails(self):
        assert_fails(self, "print 1 % 0", message_part="Modulo by zero")

    def test_constants_from_grammar_table(self):
        self.assertEqual(run_source("print pi"), [repr(Grammar.default().constants["pi"])])
        self.assertEqual(
            run_source("variable area = pi * 3 * 3\nprint area"),
            [repr(3.141592653589793 * 9)],
        )

    def test_whole_floats_print_without_decimal(self):
        self.assertEqual(run_source("variable x = 6 / 2\nprint x"), ["3"])


class ControlFlowTests(unittest.TestCase):
    def test_if_true_branch(self):
        self.assertEqual(
            run_source('if 5 equals 5 then do :\nprint "yes"\n:'),
            ["yes"],
        )

    def test_if_false_skips_body(self):
        self.assertEqual(run_source('if 5 equals 6 then do :\nprint "no"\n:'), [])

    def test_if_else(self):
        source = 'variable score = 85\nif score at least 80 then do :\nprint "pass"\n:\nelse :\nprint "fail"\n:'
        self.assertEqual(run_source(source), ["pass"])

    def test_if_condition_must_be_a_comparison(self):
        assert_fails(self, 'if 5 then do :\nprint 1\n:', message_part="must be a comparison")

    def test_loop_runs_body_that_many_times(self):
        self.assertEqual(
            run_source("variable n = 0\nloop 3 :\nn = n + 1\nprint n\n:"),
            ["1", "2", "3"],
        )

    def test_loop_declarations_vanish_each_iteration(self):
        source = 'variable n = 0\nloop 3 :\nvariable y = 1\nn = n + 1\nprint n\n:'
        self.assertEqual(run_source(source), ["1", "2", "3"])
        assert_fails(self, source + "\nprint y", message_part="Unknown variable 'y'")

    def test_loop_with_expression_count(self):
        self.assertEqual(
            run_source("variable n = 0\nloop 1 + 2 :\nn = n + 1\nprint n\n:"),
            ["1", "2", "3"],
        )

    def test_loop_needs_a_whole_number(self):
        assert_fails(self, 'loop "3" :\nprint 1\n:', message_part="whole number")

    def test_unclosed_block_fails(self):
        assert_fails(self, "loop 2 :\nprint 1", message_part="Unclosed block")

    def test_nested_blocks_work(self):
        source = 'variable i = 0\nloop 2 :\ni = i + 1\nif i equals 2 then do :\nprint "second"\n:\n:'
        self.assertEqual(run_source(source), ["second"])


class BuiltinTests(unittest.TestCase):
    def test_square_and_cube(self):
        self.assertEqual(
            run_source("variable n = 2\nsquare n\nprint n\ncube n\nprint n"),
            ["4", "64"],  # square(2)=4, then cube(4)=64
        )

    def test_ln_and_log(self):
        self.assertEqual(
            run_source("variable n = 1\nln n\nprint n"),
            ["0"],
        )
        self.assertEqual(
            run_source("variable n = 100\nlog n\nprint n"),
            ["2"],
        )

    def test_sqrt_and_abs(self):
        self.assertEqual(
            run_source("variable n = 16\nsqrt n\nprint n"),
            ["4"],
        )
        self.assertEqual(
            run_source("variable n = -3\nabs n\nprint n"),
            ["3"],
        )

    def test_builtin_on_string_fails(self):
        assert_fails(self, 'variable s = "hi"\nsquare s', message_part="needs a number")

    def test_ln_of_negative_number_fails(self):
        assert_fails(self, "variable n = -1\nln n", message_part="Cannot apply 'ln'")

    def test_sqrt_of_negative_number_fails(self):
        assert_fails(self, "variable n = -1\nsqrt n", message_part="Cannot apply 'sqrt'")

    def test_builtin_on_unknown_variable_fails(self):
        assert_fails(self, "square nope", message_part="Unknown variable")


class GrammarTableTests(unittest.TestCase):
    def modified_grammar(self, **changes):
        data = copy.deepcopy(DEFAULT_GRAMMAR)
        for key, value in changes.items():
            data[key] = value
        return Grammar(data)

    def test_renaming_a_keyword_changes_the_language(self):
        grammar = self.modified_grammar(keywords={"declare": ["var"], "print": ["print"], "if": ["if"], "then": ["then"], "do": ["do"], "else": ["else"], "loop": ["loop"]})
        self.assertEqual(run_source("var x = 5\nprint x", grammar), ["5"])
        assert_fails(self, "variable x = 5", grammar)  # old keyword no longer works

    def test_adding_a_builtin_function(self):
        builtins = copy.deepcopy(DEFAULT_GRAMMAR["builtins"])
        builtins["triple"] = {"kind": "power", "argument": 3}
        grammar = self.modified_grammar(builtins=builtins)
        self.assertEqual(
            run_source("variable n = 2\ntriple n\nprint n", grammar),
            ["8"],
        )

    def test_changing_operator_precedence(self):
        operators = {
            "+": {"precedence": 3, "associativity": "left"},
            "-": {"precedence": 1, "associativity": "left"},
            "*": {"precedence": 2, "associativity": "left"},
        }
        grammar = self.modified_grammar(operators=operators)
        # '+' now binds tighter than '*': 2 * 3 + 4 == 2 * (3 + 4) == 14
        self.assertEqual(run_source("print 2 * 3 + 4", grammar), ["14"])

    def test_removing_an_operator_makes_it_invalid(self):
        operators = {"+": {"precedence": 1, "associativity": "left"}}
        grammar = self.modified_grammar(operators=operators)
        assert_fails(self, "print 2 * 3", grammar, message_part="'*'")

    def test_adding_a_constant(self):
        constants = dict(DEFAULT_GRAMMAR["constants"])
        constants["golden"] = 1.618
        grammar = self.modified_grammar(constants=constants)
        self.assertEqual(run_source("print golden", grammar), ["1.618"])

    def test_changing_the_string_delimiter(self):
        grammar = self.modified_grammar(string_delimiter="'")
        self.assertEqual(run_source("variable s = 'hi'\nprint s", grammar), ["hi"])

    def test_invalid_grammar_is_rejected_clearly(self):
        with self.assertRaises(EduCodeError):
            Grammar({"operators": {"+": {"precedence": 0}}})
        with self.assertRaises(EduCodeError):
            Grammar({"builtins": {"boom": {"kind": "explode"}}})
        with self.assertRaises(EduCodeError):
            Grammar("not an object")

    def test_default_grammar_matches_shipped_file(self):
        shipped = Grammar.load(os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "grammar.json"
        ))
        self.assertEqual(shipped.describe(), Grammar.default().describe())

    def test_constants_dict_is_copied_not_shared(self):
        grammar = self.modified_grammar(constants={"e": 2.718})
        self.assertNotIn("pi", grammar.constants)


class ErrorFormattingTests(unittest.TestCase):
    def test_format_includes_line_caret_and_message(self):
        error = EduCodeError("Something went wrong", line=2, column=3)
        formatted = error.format(source_lines=["first line", "  bad token here"])
        self.assertIn("line 2, column 3", formatted)
        self.assertIn("bad token here", formatted)
        self.assertIn("^", formatted)
        self.assertIn("Something went wrong", formatted)

    def test_format_without_position(self):
        error = EduCodeError("No position here")
        self.assertEqual(error.format(), "EduCode error: No position here")


class ExampleTests(unittest.TestCase):
    examples_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "examples")

    def test_all_examples_run_without_errors(self):
        for name in sorted(os.listdir(self.examples_dir)):
            if not name.endswith(".edc"):
                continue
            path = os.path.join(self.examples_dir, name)
            with self.subTest(example=name):
                source = open(path, encoding="utf-8-sig").read()
                run_source(source)  # must not raise

    def test_hello_example_output(self):
        source = open(os.path.join(self.examples_dir, "hello.edc"), encoding="utf-8-sig").read()
        self.assertEqual(run_source(source), ["Hello, World!", "World"])

    def test_math_example_precedence(self):
        source = open(os.path.join(self.examples_dir, "math.edc"), encoding="utf-8-sig").read()
        output = run_source(source)
        self.assertIn("14", output)  # 2 + 3 * 4
        self.assertIn("20", output)  # (2 + 3) * 4

    def test_loops_example_output(self):
        source = open(os.path.join(self.examples_dir, "loops.edc"), encoding="utf-8-sig").read()
        self.assertEqual(run_source(source), ["4", "3", "2", "1", "1", "1"])

    def test_conditionals_example_output(self):
        source = open(os.path.join(self.examples_dir, "conditionals.edc"), encoding="utf-8-sig").read()
        self.assertEqual(run_source(source), ["Good job!"])


if __name__ == "__main__":
    unittest.main()
