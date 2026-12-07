from ..registry import op


@op(
    "pt_free",
    family="pt",
    params=[("x", "number"), ("y", "number")],
    returns="free_point",
    doc="Create a free point parameter at (x, y).",
)
def pt_free(f, args):
    return {"x": float(args["x"]), "y": float(args["y"])}
