"""Loci and curves, sampled over a parameter or a polynomial."""

from __future__ import annotations

from itertools import pairwise

from .. import geom
from ..core import Figure
from ..errors import DegenerateError, GeometerError
from ..registry import op

PARAMETER_AXIS = {
    "pt_on_line": "t",
    "pt_on_segment": "t",
    "pt_on_ray": "t",
    "pt_on_arc": "t",
    "pt_on_circle": "angle",
}


def _axis(parameter):
    axis = PARAMETER_AXIS.get(parameter.op)
    if axis is None or axis not in parameter.params:
        raise DegenerateError(
            "a locus parameter must be a point on a line, segment, ray, arc or circle"
        )
    return axis


def _values(lo, hi, samples):
    count = max(1, int(samples))
    return [lo + (hi - lo) * i / count for i in range(count + 1)]


def _at(figure: Figure, parameter, axis: str, value: float) -> Figure:
    data = figure.to_json()
    # A locus is an output, never an input to the traced construction. Drop
    # every locus object from the clone: recomputing this very op inside its
    # own sample would recurse forever.
    data["objects"] = [
        entry for entry in data["objects"] if not entry.get("op", "").startswith("lo_")
    ]
    for entry in data["objects"]:
        if entry["id"] == parameter.id:
            entry["params"][axis] = float(value)
            break
    return Figure.from_json(data)


def _poly(coefficients, t: float) -> float:
    total = 0.0
    for coefficient in reversed(coefficients):
        total = total * t + float(coefficient)
    return total


@op(
    "lo_locus_point",
    family="lo",
    params=[
        ("trace", "ref"),
        ("parameter", "ref"),
        ("lo", "number"),
        ("hi", "number"),
        ("samples", "number"),
    ],
    returns="locus",
    defaults={"samples": 60},
    doc="Trace a point while a scalar parameter runs from lo to hi.",
)
def lo_locus_point(f, args):
    trace = args["trace"]
    parameter = args["parameter"]
    if "x" not in trace.state or "y" not in trace.state:
        raise DegenerateError("the traced object is not a point")
    axis = _axis(parameter)
    points = []
    for value in _values(float(args["lo"]), float(args["hi"]), args.get("samples", 60)):
        try:
            candidate = _at(f, parameter, axis, value)
        except GeometerError:
            continue
        if trace.id not in candidate.objs:
            raise DegenerateError("the traced object is not part of the construction")
        st = candidate.objs[trace.id].state
        if "x" not in st:
            raise DegenerateError("the traced object is not a point")
        points.append((st["x"], st["y"]))
    if not points:
        raise DegenerateError("no sample of the locus is valid")
    return {"pts": points}


@op(
    "lo_locus_line",
    family="lo",
    params=[
        ("trace", "ref"),
        ("parameter", "ref"),
        ("lo", "number"),
        ("hi", "number"),
        ("samples", "number"),
    ],
    returns="locus",
    defaults={"samples": 60},
    doc="Trace the anchor point of a moving line while a parameter runs.",
)
def lo_locus_line(f, args):
    trace = args["trace"]
    parameter = args["parameter"]
    if "a" not in trace.state or "b" not in trace.state:
        raise DegenerateError("the traced object is not a line")
    axis = _axis(parameter)
    points = []
    for value in _values(float(args["lo"]), float(args["hi"]), args.get("samples", 60)):
        try:
            candidate = _at(f, parameter, axis, value)
        except GeometerError:
            continue
        if trace.id not in candidate.objs:
            raise DegenerateError("the traced object is not part of the construction")
        st = candidate.objs[trace.id].state
        if "a" not in st:
            raise DegenerateError("the traced object is not a line")
        points.append(tuple(st["a"]))
    if not points:
        raise DegenerateError("no sample of the locus is valid")
    return {"pts": points}


@op(
    "lo_envelope",
    family="lo",
    params=[
        ("line", "ref"),
        ("parameter", "ref"),
        ("lo", "number"),
        ("hi", "number"),
        ("samples", "number"),
    ],
    returns="locus",
    defaults={"samples": 60},
    doc="The envelope of a one-parameter family of lines: intersections of "
    "consecutive positions.",
)
def lo_envelope(f, args):
    line = args["line"]
    parameter = args["parameter"]
    if "a" not in line.state or "b" not in line.state:
        raise DegenerateError("the traced object is not a line")
    axis = _axis(parameter)
    positions = []
    for value in _values(float(args["lo"]), float(args["hi"]), args.get("samples", 60)):
        try:
            candidate = _at(f, parameter, axis, value)
        except GeometerError:
            continue
        if line.id not in candidate.objs:
            raise DegenerateError("the traced object is not part of the construction")
        st = candidate.objs[line.id].state
        if "a" not in st:
            raise DegenerateError("the traced object is not a line")
        positions.append((tuple(st["a"]), tuple(st["b"])))
    points = []
    for (a1, b1), (a2, b2) in pairwise(positions):
        try:
            point = geom.intersect_lines(
                geom.line_through(a1, b1), geom.line_through(a2, b2)
            )
        except GeometerError:
            continue
        points.append(point)
    if not points:
        raise DegenerateError("the family of lines has no envelope")
    return {"pts": points}


@op(
    "lo_function_graph",
    family="lo",
    params=[
        ("coefficients", "array"),
        ("lo", "number"),
        ("hi", "number"),
        ("samples", "number"),
    ],
    returns="locus",
    defaults={"samples": 60},
    doc="The graph of the polynomial sum(coefficients[i] * x^i) over [lo, hi].",
)
def lo_function_graph(f, args):
    coefficients = args["coefficients"]
    if not coefficients:
        raise DegenerateError("a graph needs at least one coefficient")
    points = [
        (x, _poly(coefficients, x))
        for x in _values(float(args["lo"]), float(args["hi"]), args.get("samples", 60))
    ]
    return {"pts": points}


@op(
    "lo_parametric",
    family="lo",
    params=[
        ("x_coefficients", "array"),
        ("y_coefficients", "array"),
        ("lo", "number"),
        ("hi", "number"),
        ("samples", "number"),
    ],
    returns="locus",
    defaults={"samples": 60},
    doc="The parametric curve (x(t), y(t)) with polynomial coordinates over "
    "[lo, hi].",
)
def lo_parametric(f, args):
    xs = args["x_coefficients"]
    ys = args["y_coefficients"]
    if not xs or not ys:
        raise DegenerateError("a parametric curve needs both coordinate polynomials")
    points = [
        (_poly(xs, t), _poly(ys, t))
        for t in _values(float(args["lo"]), float(args["hi"]), args.get("samples", 60))
    ]
    return {"pts": points}
