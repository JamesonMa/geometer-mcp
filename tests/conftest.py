"""Test-only operations shared by the graph/session tests."""

from geometer_mcp.registry import op


@op(
    "test_double",
    family="test",
    params=[("a", "ref")],
    returns="point",
    doc="Test-only: return twice the coordinates of a point.",
)
def _test_double(f, args):
    p = args["a"].state
    return {"x": 2 * p["x"], "y": 2 * p["y"]}
