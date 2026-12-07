"""Tests for the relation expression language.

The grammar is deliberately small and safe: no eval, no attribute access, no
names other than the figure's own objects.
"""


import pytest

from geometer_mcp.core import Figure
from geometer_mcp.errors import ParseError, UnknownObjectError
from geometer_mcp.rel import evaluate, parse


def fixture():
    """A figure with a labelled triangle, used by the evaluation tests."""
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    b = f.call("pt_free", {"x": 4.0, "y": 0.0})
    c = f.call("pt_free", {"x": 0.0, "y": 3.0})
    for obj, name in ((a, "A"), (b, "B"), (c, "C")):
        f.set_label(obj.id, name)
    return f, a.id, b.id, c.id


# ---- parsing ------------------------------------------------------------


def test_parses_a_number():
    node = parse("42")
    assert node.kind == "num"


def test_parses_a_reference():
    node = parse("P")
    assert node.kind == "ref"
    assert node.name == "P"


def test_parses_a_call():
    node = parse("dist(A, B)")
    assert node.kind == "call"
    assert node.name == "dist"
    assert len(node.args) == 2


def test_parses_a_binary_operation():
    node = parse("1 + 2 * 3")
    assert node.kind == "binop"
    assert node.op == "+"


def test_parses_a_comparison():
    node = parse("1 == 2")
    assert node.kind == "compare"
    assert node.op == "=="


def test_parses_parentheses():
    node = parse("(1 + 2) * 3")
    assert node.kind == "binop"
    assert node.op == "*"


def test_parses_unary_minus():
    node = parse("-5")
    assert node.kind == "unary"


def test_parses_exponentiation():
    node = parse("2 ^ 10")
    assert node.kind == "binop"
    assert node.op == "^"


def test_parses_boolean_operators():
    node = parse("x == 1 and y == 2 or z == 3")
    assert node.kind == "boolop"


def test_parses_not():
    node = parse("not (x == 1)")
    assert node.kind == "not"


def test_rejects_juxtaposition():
    """'PA' must not silently parse as two references."""
    with pytest.raises(ParseError):
        parse("PA")


def test_rejects_juxtaposition_inside_an_expression():
    with pytest.raises(ParseError):
        parse("dist(P,A) + PA == 3")


def test_rejects_unbalanced_parentheses():
    with pytest.raises(ParseError):
        parse("dist(P,A")


def test_rejects_unclosed_call():
    with pytest.raises(ParseError):
        parse("dist(P,A")


def test_rejects_trailing_garbage():
    with pytest.raises(ParseError):
        parse("1 + 2)")


def test_rejects_empty_expression():
    with pytest.raises(ParseError):
        parse("")


def test_rejects_only_whitespace():
    with pytest.raises(ParseError):
        parse("   ")


def test_rejects_an_unknown_function():
    with pytest.raises(ParseError):
        parse("frobnicate(1, 2)")


def test_rejects_a_missing_argument():
    with pytest.raises(ParseError):
        parse("dist(P)")


def test_rejects_dangling_operator():
    with pytest.raises(ParseError):
        parse("1 +")


def test_rejects_dangling_comparison():
    with pytest.raises(ParseError):
        parse("1 ==")


def test_rejects_illegal_characters():
    with pytest.raises(ParseError):
        parse("1 & 2")


def test_rejects_a_call_with_too_many_arguments():
    with pytest.raises(ParseError):
        parse("dist(A, B, C)")


def test_error_message_names_the_problem():
    with pytest.raises(ParseError) as exc:
        parse("PA")
    assert "PA" in str(exc.value)


# ---- evaluation ---------------------------------------------------------


def test_evaluates_arithmetic():
    f, *_ = fixture()
    assert evaluate(parse("1 + 2 * 3"), f) == pytest.approx(7.0)
    assert evaluate(parse("(1 + 2) * 3"), f) == pytest.approx(9.0)
    assert evaluate(parse("2 ^ 10"), f) == pytest.approx(1024.0)
    assert evaluate(parse("7 / 2"), f) == pytest.approx(3.5)
    assert evaluate(parse("-3 + 1"), f) == pytest.approx(-2.0)


def test_evaluates_a_distance():
    f, _a, _b, _c = fixture()
    assert evaluate(parse("dist(A, B)"), f) == pytest.approx(4.0)
    assert evaluate(parse("dist(B, A)"), f) == pytest.approx(4.0)
    assert evaluate(parse("dist(A, C)"), f) == pytest.approx(3.0)


def test_evaluates_an_angle():
    f, *_ = fixture()
    # ang(a, b, c) is the angle at b: the triangle here is right-angled at A
    assert evaluate(parse("ang(B, A, C)"), f) == pytest.approx(90.0, abs=1e-9)
    assert evaluate(parse("ang(A, B, C)"), f) == pytest.approx(36.86989764584402, abs=1e-9)
    assert evaluate(parse("ang(A, C, B)"), f) == pytest.approx(53.13010235415598, abs=1e-9)


def test_evaluates_coordinates():
    f, *_ = fixture()
    assert evaluate(parse("x(B)"), f) == pytest.approx(4.0)
    assert evaluate(parse("y(C)"), f) == pytest.approx(3.0)


def test_evaluates_a_ratio():
    f, *_ = fixture()
    assert evaluate(parse("ratio(A, B, A, C)"), f) == pytest.approx(4.0 / 3.0)


def test_evaluates_a_comparison():
    f, *_ = fixture()
    assert evaluate(parse("dist(A, B) == 4"), f) is True
    assert evaluate(parse("dist(A, B) == 5"), f) is False
    assert evaluate(parse("dist(A, B) <= 4"), f) is True
    assert evaluate(parse("dist(A, B) >= 5"), f) is False


def test_evaluates_boolean_operators():
    f, *_ = fixture()
    assert evaluate(parse("dist(A,B) == 4 and dist(A,C) == 3"), f) is True
    assert evaluate(parse("dist(A,B) == 4 and dist(A,C) == 4"), f) is False
    assert evaluate(parse("dist(A,B) == 9 or dist(A,C) == 3"), f) is True
    assert evaluate(parse("not (dist(A,B) == 4)"), f) is False


def test_evaluates_predicates():
    f, a, b, c = fixture()
    assert evaluate(parse("collinear(A, B, C)"), f) is False
    # the two legs of the right triangle are perpendicular
    ab = f.call("ln_two_points", {"a": a, "b": b})
    ac = f.call("ln_two_points", {"a": a, "b": c})
    assert evaluate(parse(f"perp({ab.id}, {ac.id})"), f) is True
    assert evaluate(parse(f"perp({ab.id}, {ab.id})"), f) is False


def test_evaluates_the_on_predicate():
    f, a, b, _c = fixture()
    ab = f.call("ln_two_points", {"a": a, "b": b})
    assert evaluate(parse(f"on(A, {ab.id})"), f) is True
    assert evaluate(parse(f"on(C, {ab.id})"), f) is False


def test_unknown_object_reference_raises():
    f, *_ = fixture()
    with pytest.raises(UnknownObjectError):
        evaluate(parse("dist(A, Q)"), f)


def test_division_by_zero_raises():
    f, *_ = fixture()
    with pytest.raises(ZeroDivisionError):
        evaluate(parse("1 / (dist(A,B) - 4)"), f)


def test_the_parser_does_not_execute_code():
    """The parser must not offer any escape hatch."""
    for hostile in (
        "__import__('os').system('echo hi')",
        "().__class__",
        "dist.__globals__",
        "A.__class__",
    ):
        with pytest.raises(ParseError):
            parse(hostile)
