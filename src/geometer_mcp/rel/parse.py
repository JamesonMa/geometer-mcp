"""A small, safe expression language for geometric relations.

The grammar (recursive descent, no eval):

    expr    := cmp
    cmp     := bool ( ("=="|"<="|">=") bool )?
    bool    := not_ ( ("and"|"or") not_ )*
    not_    := "not" not_ | term
    term    := factor ( ("+"|"-") factor )*
    factor  := unary ( ("*"|"/") unary )*
    unary   := "-" unary | power
    power   := primary ( "^" unary )?
    primary := NUMBER | REF | FUNC "(" args ")" | "(" expr ")"

Two references next to each other (``PA``) are a parse error, not a product:
writing a distance is always ``dist(P, A)``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..errors import ParseError

# measurement functions: name -> arity
FUNCTIONS = {
    "dist": 2,
    "ang": 3,
    "ratio": 4,
    "area": 1,
    "x": 1,
    "y": 1,
}

# predicates: name -> arity
PREDICATES = {
    "collinear": 3,
    "concyclic": 4,
    "parallel": 2,
    "perp": 2,
    "equal_dist": 4,
    "midpoint": 3,
    "on": 2,
    "similar": 6,
    "congruent": 6,
}

ALL_FUNCTIONS = {**FUNCTIONS, **PREDICATES}

TOKEN_RE = re.compile(
    r"""
    \s*(?:
        (?P<number>(?:\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?)
      | (?P<name>[A-Za-z_][A-Za-z0-9_]*)
      | (?P<op>==|<=|>=|!=|[+\-*/^()<>,])
    )
    """,
    re.VERBOSE,
)

# An identifier made only of capital letters (with optional trailing digits) is
# almost always a mis-typed juxtaposition: 'PA' means the segment PA, which
# must be written dist(P, A). Object ids are lowercase (p0, l1) and labels are
# conventionally single capitals, so nothing legitimate is lost.
JUXTAPOSITION_RE = re.compile(r"^[A-Z]{2,}[0-9]*$")

# A bare reference names an object in the figure. Only the shapes the figure
# actually uses are accepted: a single letter with optional digits, for a
# label (A, B, P) or an id (p0, l1). Anything else — 'eval', '__import__' —
# is rejected at parse time rather than being resolved later.
REFERENCE_RE = re.compile(r"^[A-Za-z][0-9]*$")

COMPARISONS = ("==", "<=", ">=", "!=", "<", ">")


@dataclass
class Node:
    kind: str
    op: str = ""
    name: str = ""
    value: float = 0.0
    args: list = field(default_factory=list)


def tokenize(text: str) -> list[tuple[str, str]]:
    tokens: list[tuple[str, str]] = []
    pos = 0
    while pos < len(text):
        if text[pos].isspace():
            pos += 1
            continue
        match = TOKEN_RE.match(text, pos)
        if not match or match.end() == match.start():
            raise ParseError(f"unexpected character {text[pos]!r} in {text!r}")
        pos = match.end()
        if match.group("number") is not None:
            tokens.append(("number", match.group("number")))
        elif match.group("name") is not None:
            tokens.append(("name", match.group("name")))
        else:
            tokens.append(("op", match.group("op")))
    return tokens


class Parser:
    def __init__(self, text: str):
        self.text = text
        self.tokens = tokenize(text)
        self.pos = 0

    # ---- token helpers --------------------------------------------------

    def peek(self) -> tuple[str, str] | None:
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def next(self) -> tuple[str, str]:
        token = self.peek()
        if token is None:
            raise ParseError(f"unexpected end of expression in {self.text!r}")
        self.pos += 1
        return token

    def accept_op(self, *ops: str) -> str | None:
        token = self.peek()
        if token and token[0] == "op" and token[1] in ops:
            self.pos += 1
            return token[1]
        return None

    def accept_name(self, *names: str) -> str | None:
        token = self.peek()
        if token and token[0] == "name" and token[1] in names:
            self.pos += 1
            return token[1]
        return None

    def expect_op(self, op: str) -> None:
        if self.accept_op(op) is None:
            got = self.peek()
            raise ParseError(
                f"expected {op!r} in {self.text!r}, found {got[1]!r}" if got
                else f"expected {op!r} in {self.text!r}, found end of expression"
            )

    # ---- grammar --------------------------------------------------------

    def parse(self) -> Node:
        if not self.tokens:
            raise ParseError("empty expression")
        node = self.expr()
        if self.pos != len(self.tokens):
            token = self.tokens[self.pos]
            raise ParseError(f"unexpected {token[1]!r} in {self.text!r}")
        return node

    def expr(self) -> Node:
        return self.or_expr()

    def or_expr(self) -> Node:
        left = self.and_expr()
        while True:
            op = self.accept_name("or")
            if op is None:
                return left
            right = self.and_expr()
            left = Node("boolop", op=op, args=[left, right])

    def and_expr(self) -> Node:
        left = self.not_expr()
        while True:
            op = self.accept_name("and")
            if op is None:
                return left
            right = self.not_expr()
            left = Node("boolop", op=op, args=[left, right])

    def not_expr(self) -> Node:
        if self.accept_name("not") is not None:
            return Node("not", args=[self.not_expr()])
        return self.cmp()

    def cmp(self) -> Node:
        left = self.term()
        op = self.accept_op(*COMPARISONS)
        if op is None:
            return left
        right = self.term()
        return Node("compare", op=op, args=[left, right])

    def term(self) -> Node:
        left = self.factor()
        while True:
            op = self.accept_op("+", "-")
            if op is None:
                return left
            right = self.factor()
            left = Node("binop", op=op, args=[left, right])

    def factor(self) -> Node:
        left = self.unary()
        while True:
            op = self.accept_op("*", "/")
            if op is None:
                return left
            right = self.unary()
            left = Node("binop", op=op, args=[left, right])

    def unary(self) -> Node:
        if self.accept_op("-") is not None:
            return Node("unary", args=[self.unary()])
        if self.accept_op("+") is not None:
            return self.unary()
        return self.power()

    def power(self) -> Node:
        base = self.primary()
        if self.accept_op("^") is not None:
            exponent = self.unary()
            return Node("binop", op="^", args=[base, exponent])
        return base

    def primary(self) -> Node:
        token = self.peek()
        if token is None:
            raise ParseError(f"unexpected end of expression in {self.text!r}")

        kind, text = token

        if kind == "number":
            self.pos += 1
            return Node("num", value=float(text))

        if kind == "name":
            self.pos += 1
            if self.accept_op("(") is None:
                if JUXTAPOSITION_RE.match(text):
                    raise ParseError(
                        f"{text!r} looks like a juxtaposition in {self.text!r}: "
                        f"write the measurement explicitly, e.g. dist({text[0]}, {text[1]})"
                    )
                if not REFERENCE_RE.match(text):
                    raise ParseError(
                        f"{text!r} is not a valid object reference in {self.text!r}: "
                        f"references are a single letter with optional digits (A, P, p0)"
                    )
                # a bare reference to an object in the figure
                return Node("ref", name=text)
            args = self.arguments()
            arity = ALL_FUNCTIONS.get(text)
            if arity is None:
                raise ParseError(f"unknown function {text!r} in {self.text!r}")
            if len(args) != arity:
                raise ParseError(
                    f"{text!r} takes {arity} argument(s), got {len(args)} in {self.text!r}"
                )
            return Node("call", name=text, args=args)

        if kind == "op" and text == "(":
            self.pos += 1
            node = self.expr()
            self.expect_op(")")
            return node

        raise ParseError(f"unexpected {text!r} in {self.text!r}")

    def arguments(self) -> list[Node]:
        args: list[Node] = []
        if self.accept_op(")") is not None:
            return args
        while True:
            args.append(self.expr())
            if self.accept_op(",") is not None:
                continue
            self.expect_op(")")
            return args


def parse(text: str) -> Node:
    """Parse a relation expression into an AST."""
    if not isinstance(text, str):
        raise ParseError(f"expression must be a string, got {type(text).__name__}")
    return Parser(text).parse()
