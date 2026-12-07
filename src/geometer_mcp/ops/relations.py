"""Relation operations: evaluate an expression against the figure."""

from __future__ import annotations

from ..registry import op
from ..rel.evaluate import check_relation


@op(
    "check_relation",
    family="rel",
    params=[("expr", "string"), ("tolerance", "number")],
    returns="relation",
    doc="Evaluate a relation expression against the figure and report whether "
    "it holds, together with the residual and the margin. Use dist(P, A) for "
    "a distance; the shorthand PA is not accepted.",
    defaults={"tolerance": 1e-9},
)
def check_relation_op(f, args):
    return check_relation(f, args["expr"], float(args.get("tolerance", 1e-9)))
