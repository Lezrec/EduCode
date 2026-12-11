# EduCode

**An educational programming language made easy for students to learn.**

EduCode is a small scripting language designed for beginners. Its syntax avoids the
conventions that trip up new programmers: no type declarations, no mandatory
semicolons, and English-flavored keywords (`variable x = 2`, `print "hi"`). The whole
language is defined by a single editable file — [`grammar.json`](grammar.json) — so
teachers (and students!) can reshape the language itself without touching any code.

> Originally created in 2017 as a C# project. This version (v2) is a complete rewrite:
> a proper lexer, parser and interpreter in Python with an editable grammar table.
> The original implementation is preserved under [`legacy/`](legacy/).

---

## Quick start

```bash
python educode.py examples/hello.edc        # run a program
python educode.py my_program.edc            # run your own code
python educode.py --grammar mine.json my_program.edc   # use a custom grammar table
```

No dependencies, no build step — just Python 3.8+.

---

## The language at a glance

```educode
# Comments start with '#' and run to the end of the line.

variable name = "World"        # declare (numbers and strings)
variable x = 2.5 + 1.5         # expressions are allowed
x = 4                          # reassign (type must match)
print x                        # print a variable, number or string
print "a" + "b"                # strings concatenate with '+'

square x                       # built-ins modify a variable in place
print x

if x at least 3 then do :       # conditionals
    print "big enough"
:
else :
    print "too small"
:

loop 3 :                        # repeat a block (no indentation needed)
    x = x - 1                   # ':' delimiters open and close blocks
    print x
:
```

### Statements

| Statement | Example | Meaning |
|---|---|---|
| Declare | `variable x = 5` | Create a variable holding a number or string |
| Assign | `x = 6` | Change an existing variable (type must match) |
| Print | `print x` / `print "hi"` / `print 2 + 3 * 4` | Write a value to the console |
| Built-in | `square x`, `cube x`, `ln x`, `log x`, `sqrt x`, `abs x` | Apply a math function to a variable in place |
| If | `if x equals 5 then do : ... : [else :] ... :` | Run a block only when the condition is true |
| Loop | `loop 10 : ... :` | Repeat a block a fixed number of times |

### Rules that matter

- **Statements end at a line break** (a trailing `;` also works). No indentation —
  blocks are opened and closed with `:` delimiters.
- **Operator precedence** is standard: `2 + 3 * 4` is `14`, not `20`. Parentheses
  `( ... )` group sub-expressions, and unary minus (`-x`) works too.
- **Variables are either numbers or strings**, and a variable's type never changes.
  Assigning the wrong type produces a clear error instead of silent nonsense.
- **Comparisons** are words: `equals`, `is not`, `greater than`, `less than`,
  `at least` (`>=`), `at most` (`<=`). They work on numbers and strings alike.
- **Constants** `e` and `pi` come from the grammar table and can be used anywhere
  a number is expected.
- **Loop scoping**: variables *declared* inside a loop body only live for one
  iteration; assignments to variables from outside persist across iterations.
- Duplicate variable names, unknown variables, division by zero, unterminated strings
  and friends all produce errors that point at the exact line and column:

```
EduCode error on line 3, column 8:

    variable x = "hello" + 2
                          ^

Cannot add a number to a string
Hint: Only numbers can be added together (strings are joined with '+').
```

---

## The grammar table (`grammar.json`)

Everything that defines the language lives in one JSON file. The interpreter reads it
at startup — **edit it and the language changes immediately**, no Python edits needed.

| Section | What it controls |
|---|---|
| `keywords` | Statement keywords (`variable`, `print`, `if`, `then`, `do`, `else`, `loop`). Multi-word keywords are lists, e.g. `["is not"]`. |
| `comparisons` | Comparison phrases and the symbol each maps to (`equals` → `==`, `at least` → `>=`, …) |
| `operators` | Which arithmetic operators exist, their **precedence** (higher binds tighter) and **associativity** (`left`/`right`) |
| `builtins` | In-place math functions: `kind` is one of `power` (with `argument`), `log` (optional `base`), `sqrt`, `abs` |
| `constants` | Named numeric constants usable in expressions (`e`, `pi`) |
| `string_delimiter` | The quote character for strings |
| `block_delimiter` | The character that opens/closes `if`, `else` and `loop` blocks (default `:`) |
| `line_comment` | The comment character (default `#`) |

### Recipes

**Rename a keyword** — make declarations start with `var` instead of `variable`:

```json
"keywords": { "declare": ["var"], ... }
```

**Add a built-in function** — give students `triple` alongside `square` and `cube`:

```json
"builtins": {
  "...": ..., 
  "triple": { "description": "cubes nothing, triples something", "kind": "power", "argument": 3 }
}
```

**Change operator precedence** — make subtraction bind tighter than addition:

```json
"operators": {
  "+": { "precedence": 1, "associativity": "left" },
  "-": { "precedence": 2, "associativity": "left" }
}
```

**Add a constant**:

```json
"constants": { "e": 2.718..., "pi": 3.141..., "golden": 1.618 }
```

**Use single quotes for strings**:

```json
"string_delimiter": "'"
```

Broken edits fail fast with a clear message (e.g. an operator without a `precedence`,
a built-in with an unknown `kind`), so mistakes are easy to find.

The interpreter looks for the grammar table in this order: the `--grammar` path, then
`grammar.json` next to the program being run, then `grammar.json` in the current
directory. If none exists it falls back to the built-in default (identical to the
shipped `grammar.json`).

---

## How it works

```
source (.edc) ──► tokenize() ──► Parser ──► AST ──► Interpreter.run()
     │                │              │                  │
     │         grammar.json   grammar.json        grammar.json
```

1. **Lexer** (`educode/lexer.py`) — characters become tokens with line/column info;
   runs of words are merged into keyword tokens when they match a grammar phrase.
2. **Parser** (`educode/parser.py`) — recursive descent builds an AST. Statement forms,
   operator legality and precedence all come from the grammar table.
3. **Interpreter** (`educode/interpreter.py`) — walks the AST, enforcing type rules
   and raising positioned errors. Variables live in a flat name→value table; loop
   iterations get their own declaration scope.

### What changed vs. the 2017 original

The original (see `legacy/`) split source on whitespace and interpreted tokens with a
hand-written switch statement. This rewrite fixes concrete problems:

- **Real tokenization** — strings with spaces, escapes and multi-word keywords work;
  no more `Substring` surgery or in-place mutation of the token list.
- **Operator precedence** — the original evaluated `2 + 3 * 4` as `(2 + 3) * 4 = 20`.
- **No silent failures** — error branches that used to do nothing (or silently produce
  wrong results, e.g. string comparisons in `if`) now raise clear errors.
- **Type safety** — reassigning a string variable a number is an error, not a crash later.
- **Proper error reporting** — line, column and a caret under the offending token,
  instead of one generic "Error compiling" message.
- **No more `IOException` for language errors**, and the debug log no longer rewrites
  itself on every event.

The half-finished C# code generator from the original was dropped in favor of direct
interpretation; a compile-to-C# backend could be added later as an alternative target
for the same AST.

---

## Running the tests

```bash
python -m unittest discover -s tests -v
```

The suite covers the lexer, parser, interpreter, grammar-table editing (renamed
keywords, new built-ins, changed precedence), error formatting and every example
program.

## Project layout

```
EduCode/
├── educode.py          # command-line entry point
├── grammar.json        # ★ the editable grammar table
├── educode/            # the interpreter package
│   ├── grammar.py      #   loads & validates grammar.json
│   ├── lexer.py        #   tokenizes source text
│   ├── parser.py       #   builds the AST (grammar-driven)
│   ├── interpreter.py  #   executes the AST
│   ├── ast_nodes.py    #   AST node types
│   └── errors.py       #   positioned error type
├── examples/           # runnable .edc programs (hello, math, loops, conditionals)
├── tests/              # unittest suite
├── legacy/             # the original 2017 C# implementation
└── Documentation/      # original design docs, cheat sheet and work log
```

## Ideas for the future

- `while` loops with conditions (today's `loop` is fixed-count only)
- Lists/arrays (`[1, 2, 3]` — stubbed out in the original but never finished)
- Functions and a compile-to-Python/C# backend reusing the same AST
- A syntax highlighter for editors, driven by the same grammar table
