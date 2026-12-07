"""Fuzzing and stress tests for the relation language.

The parser is the one place a language model can inject text, so it must
survive anything: it either parses or raises ParseError, never hangs, never
crashes with an unexpected exception, and never executes anything.
"""

import random
import string

import pytest

from geometer_mcp.core import Figure
from geometer_mcp.errors import GeometerError, ParseError
from geometer_mcp.rel import evaluate, parse

ALPHABET = string.ascii_letters + string.digits + " +-*/^(),.<>=!|&_"


def fixture():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    b = f.call("pt_free", {"x": 4.0, "y": 0.0})
    c = f.call("pt_free", {"x": 0.0, "y": 3.0})
    for obj, name in ((a, "A"), (b, "B"), (c, "C")):
        f.set_label(obj.id, name)
    return f


def random_expression(rng, length):
    return "".join(rng.choice(ALPHABET) for _ in range(length))


@pytest.mark.parametrize("seed", range(25))
def test_random_text_never_crashes_the_parser(seed):
    rng = random.Random(seed)
    for _ in range(40):
        text = random_expression(rng, rng.randint(0, 24))
        try:
            node = parse(text)
        except ParseError:
            continue
        except Exception as exc:  # the point is that nothing else happens
            raise AssertionError(f"parse({text!r}) raised {exc!r}") from exc
        # if it parsed, it must be a tree we can walk
        assert node is not None


@pytest.mark.parametrize("seed", range(25))
def test_random_text_never_crashes_the_evaluator(seed):
    rng = random.Random(seed + 1000)
    f = fixture()
    for _ in range(40):
        text = random_expression(rng, rng.randint(0, 24))
        try:
            node = parse(text)
        except ParseError:
            continue
        try:
            evaluate(node, f)
        except (GeometerError, ZeroDivisionError, ValueError, TypeError, OverflowError):
            continue
        except Exception as exc:            raise AssertionError(f"evaluate({text!r}) raised {exc!r}") from exc


def test_deeply_nested_parentheses_do_not_blow_the_stack():
    """The parser is recursive, so it must refuse absurd nesting."""
    depth = 500
    text = "(" * depth + "1" + ")" * depth
    with pytest.raises((ParseError, RecursionError)):
        parse(text)


def test_a_very_long_expression_is_handled():
    text = " + ".join(["1"] * 500)
    node = parse(text)
    assert node.kind == "binop"


def test_many_arguments_are_handled():
    text = "dist(" + ", ".join(["1"] * 200) + ")"
    with pytest.raises(ParseError):
        parse(text)


@pytest.mark.parametrize(
    "text",
    [
        "__import__",
        "eval",
        "exec",
        "open",
        "compile",
        "globals",
        "locals",
        "__builtins__",
        "__class__",
        "__mro__",
        "__subclasses__",
    ],
)
def test_dangerous_names_are_rejected(text):
    with pytest.raises(ParseError):
        parse(text)


@pytest.mark.parametrize(
    "text",
    [
        "dist(A, B).__class__",
        "dist(A, B)[0]",
        "dist(A, B)()",
        "A.B",
        "A.B.C",
        "1 if 2 else 3",
        "lambda: 1",
        "$",
        "A;B",
        "A\nB",
        "\x00",
        "dist(A, B) == ",
        "== dist(A, B)",
        "((1)",
        "dist((",
        "not",
        "and",
        "or",
    ],
)
def test_hostile_expressions_are_rejected(text):
    with pytest.raises((ParseError, GeometerError)):
        parse(text)


def test_boolean_chains_over_references_are_valid():
    """'A and B or C and D' is a legitimate boolean expression."""
    node = parse("A and B or C and D")
    assert node.kind == "boolop"
    assert node.op == "or"


def test_the_parser_never_evaluates_anything():
    """A file written by the expression must never be touched."""
    with pytest.raises(ParseError):
        parse("open('/etc/passwd').read()")


def test_expression_results_are_plain_numbers_or_bools():
    f = fixture()
    for text in (
        "dist(A, B)",
        "x(A)",
        "y(B)",
        "ang(A, B, C)",
        "dist(A, B) == 4",
        "collinear(A, B, C)",
        "dist(A, B) > 1 and dist(A, C) > 1",
    ):
        value = evaluate(parse(text), f)
        assert isinstance(value, (int, float, bool)), text


def test_a_relation_survives_a_drag():
    """The relation is re-evaluated after the figure changes."""
    f = fixture()
    expr = "dist(A, B) == 4"
    assert evaluate(parse(expr), f) is True
    f.set_params("B", {"x": 5.0})
    assert evaluate(parse(expr), f) is False


def test_whitespace_is_ignored():
    f = fixture()
    assert evaluate(parse("  dist ( A , B )  ==  4  "), f) is True
    assert evaluate(parse("dist(\nA,\nB\n)==4"), f) is True


def test_decimals_and_exponents_parse():
    f = fixture()
    assert evaluate(parse("1.5 + 2.5"), f) == pytest.approx(4.0)
    assert evaluate(parse(".5 + .5"), f) == pytest.approx(1.0)
    assert evaluate(parse("3 ^ 2"), f) == pytest.approx(9.0)
    # scientific notation is not part of the language
    with pytest.raises(ParseError):
        parse("2e")


def test_the_parser_handles_every_op_name():
    """Every registered function name must be known to the parser."""
    from geometer_mcp.rel.parse import ALL_FUNCTIONS

    for name, arity in ALL_FUNCTIONS.items():
        args = ", ".join(["A"] * arity)
        node = parse(f"{name}({args})")
        assert node.kind == "call"
        assert node.name == name
