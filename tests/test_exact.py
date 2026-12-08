"""Tests for exact mode (sympy at the current configuration)."""

import math

import pytest

from geometer_mcp.core import Figure
from geometer_mcp.errors import ParseError, UnknownObjectError
from geometer_mcp.exact import exact_check
from geometer_mcp.fixtures import build_pentagon, build_triangle_10_14_12

PENTAGON_RELATION = (
    "dist(P, A) + dist(P, D) == dist(P, B) + dist(P, C) + dist(P, E)"
)


def test_the_triangle_distance_is_verified_exactly():
    f = build_triangle_10_14_12()
    report = exact_check(f, "dist(E, S) == 5/3")
    assert report["status"] == "verified"
    assert report["holds"] is True
    assert report["detail"]


def test_the_triangle_similarity_is_verified_exactly():
    f = build_triangle_10_14_12()
    report = exact_check(f, "similar(M, S, E, M, A, B)")
    assert report["status"] == "verified"
    assert report["holds"] is True


def test_a_false_claim_is_refuted_exactly():
    f = build_triangle_10_14_12()
    report = exact_check(f, "dist(E, S) == 2")
    assert report["status"] == "verified"
    assert report["holds"] is False


def test_the_pentagon_is_verified_or_unavailable():
    f = build_pentagon()
    report = exact_check(f, PENTAGON_RELATION)
    assert report["status"] in {"verified", "unavailable"}
    assert report["holds"] is not False
    if report["status"] == "verified":
        assert report["holds"] is True


def test_a_rational_configuration_is_verified():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    b = f.call("pt_free", {"x": 3.0, "y": 4.0})
    f.set_label(a.id, "A")
    f.set_label(b.id, "B")
    report = exact_check(f, "dist(A, B) == 5")
    assert report["status"] == "verified"
    assert report["holds"] is True


def test_a_transcendental_input_is_unavailable():
    f = Figure()
    a = f.call("pt_free", {"x": math.pi, "y": 0.0})
    b = f.call("pt_free", {"x": 0.0, "y": 0.0})
    f.set_label(a.id, "A")
    f.set_label(b.id, "B")
    report = exact_check(f, "dist(A, B) == 3.141592653589793")
    assert report["status"] == "unavailable"
    assert report["holds"] is None


def test_an_unknown_label_raises():
    f = build_triangle_10_14_12()
    with pytest.raises(UnknownObjectError):
        exact_check(f, "dist(E, Q) == 1")


def test_a_bad_expression_raises_a_parse_error():
    f = build_triangle_10_14_12()
    with pytest.raises(ParseError):
        exact_check(f, "dist(E, S")


def test_collinearity_is_decided_exactly():
    f = Figure()
    ids = [
        f.call("pt_free", {"x": x, "y": y}).id
        for x, y in ((0.0, 0.0), (2.0, 2.0), (3.0, 3.0))
    ]
    for name, oid in zip(("A", "B", "C"), ids):
        f.set_label(oid, name)
    assert exact_check(f, "collinear(A, B, C)")["holds"] is True
    f.set_params(ids[2], {"x": 3.0, "y": 4.0})
    assert exact_check(f, "collinear(A, B, C)")["holds"] is False


def test_concyclicity_is_decided_exactly():
    f = Figure()
    corners = [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)]
    for name, (x, y) in zip(("A", "B", "C", "D"), corners):
        p = f.call("pt_free", {"x": x, "y": y})
        f.set_label(p.id, name)
    assert exact_check(f, "concyclic(A, B, C, D)")["holds"] is True
