#!/usr/bin/env python3
"""Command-line entry point for EduCode.

Usage:
    python educode.py program.edc                 # run a program
    python educode.py --grammar my-grammar.json program.edc

The grammar table is found in this order: the path given by --grammar, then
``grammar.json`` next to the program being run, then ``grammar.json`` in the
current directory. If none of those exist the built-in default grammar is used.
"""

import argparse
import os
import sys

from educode import Grammar, Interpreter, Parser, tokenize
from educode.errors import EduCodeError


def find_grammar_path(cli_grammar, program_path):
    """Locate the grammar table: --grammar, then next to the program, then cwd."""
    if cli_grammar:
        return cli_grammar
    candidates = [
        os.path.join(os.path.dirname(os.path.abspath(program_path)), "grammar.json"),
        os.path.join(os.getcwd(), "grammar.json"),
    ]
    for candidate in candidates:
        if os.path.isfile(candidate):
            return candidate
    return None


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="educode",
        description="Run an EduCode program.",
    )
    parser.add_argument("program", help="Path to the .edc source file to run")
    parser.add_argument(
        "--grammar",
        help="Path to a grammar table JSON file (default: grammar.json next to the program or in the current directory)",
    )
    args = parser.parse_args(argv)

    try:
        with open(args.program, "r", encoding="utf-8-sig") as handle:
            source = handle.read()
    except OSError as exc:
        print(f"EduCode error: cannot read '{args.program}': {exc.strerror}", file=sys.stderr)
        return 1

    grammar_path = find_grammar_path(args.grammar, args.program)
    try:
        if grammar_path:
            grammar = Grammar.load(grammar_path)
        else:
            grammar = Grammar.default()
        tokens = tokenize(source, grammar)
        program = Parser(tokens, grammar).parse_program()
        Interpreter(grammar).run(program)
    except EduCodeError as exc:
        print(exc.format(source_lines=source.splitlines()), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
