from ..core import Figure
from ..errors import DegenerateError
from ..registry import op


def fig_new() -> Figure:
    return Figure()


def fig_clone(f: Figure) -> Figure:
    return f.clone()


def fig_list(f: Figure) -> list[dict]:
    return f.list_objects()


def fig_clear(f: Figure) -> None:
    f.clear()


def fig_delete(f: Figure, ref: str) -> None:
    f.delete(ref)


def fig_label(f: Figure, ref: str, label: str) -> None:
    f.set_label(ref, label)


def fig_undo(f: Figure) -> None:
    f.undo()


def fig_redo(f: Figure) -> None:
    f.redo()


@op(
    "fig_range",
    family="fig",
    params=[("ref", "ref"), ("lo", "number"), ("hi", "number")],
    returns="range",
    doc="Restrict a parameter to the interval [lo, hi] during drag-tests.",
    action=True,
)
def fig_range(f, args):
    from ..drag import PARAMETER_AXES

    target = args["ref"]
    if target.op not in PARAMETER_AXES:
        raise DegenerateError(
            "fig_range needs a free or constrained point parameter"
        )
    lo, hi = float(args["lo"]), float(args["hi"])
    # A free point has two independent axes; a scalar parameter has one.
    if target.op == "pt_free":
        interval = {"x": [lo, hi], "y": [lo, hi]}
    else:
        interval = [lo, hi]
    f.set_params(target.id, {"range": interval})
    return target


# The remaining fig operations are registry actions so the catalog is complete
# and they can be called on a Figure directly. The MCP server keeps its own
# session-aware wrappers for fig_new/fig_load (which replace the session).


@op(
    "fig_new",
    family="fig",
    params=[],
    returns="figure",
    doc="Clear the current figure back to an empty one.",
    action=True,
)
def fig_new_op(f, args):
    f.clear()
    f.macros.clear()
    return {"created": "figure"}


@op(
    "fig_load",
    family="fig",
    params=[("path", "string")],
    returns="figure",
    doc="Replace the current figure with one loaded from a JSON file.",
    action=True,
)
def fig_load_op(f, args):
    from ..serialize import load

    loaded = load(args["path"])
    f._snapshot()
    f.objs = loaded.objs
    f._counters = loaded._counters
    f.macros = loaded.macros
    f.compute()
    return {"loaded": args["path"], "objects": len(f.objs)}


@op(
    "fig_save",
    family="fig",
    params=[("path", "string")],
    returns="figure",
    doc="Save the current figure to a JSON file.",
    action=True,
)
def fig_save_op(f, args):
    from ..serialize import save

    save(f, args["path"])
    return {"saved": args["path"], "objects": len(f.objs)}


@op(
    "fig_export_json",
    family="fig",
    params=[],
    returns="figure",
    doc="Return the current figure as schema-v1 JSON.",
    action=True,
)
def fig_export_json_op(f, args):
    return f.to_json()


@op(
    "fig_list",
    family="fig",
    params=[],
    returns="figure",
    doc="List the objects in the current figure.",
    action=True,
)
def fig_list_op(f, args):
    return {"objects": f.list_objects()}


@op(
    "fig_delete",
    family="fig",
    params=[("ref", "ref")],
    returns="figure",
    doc="Delete an object and everything depending on it.",
    action=True,
)
def fig_delete_op(f, args):
    target = args["ref"]
    f.delete(target)
    return {"deleted": target.id}


@op(
    "fig_clear",
    family="fig",
    params=[],
    returns="figure",
    doc="Remove every object from the current figure.",
    action=True,
)
def fig_clear_op(f, args):
    f.clear()
    return {"cleared": True}


@op(
    "fig_label",
    family="fig",
    params=[("ref", "ref"), ("label", "string")],
    returns="figure",
    doc="Give an object a unique label.",
    action=True,
)
def fig_label_op(f, args):
    target = args["ref"]
    f.set_label(target, args["label"])
    return {"labeled": target.id, "label": args["label"]}


@op(
    "fig_clone",
    family="fig",
    params=[],
    returns="figure",
    doc="Return a copy of the current figure as JSON.",
    action=True,
)
def fig_clone_op(f, args):
    return f.clone().to_json()


@op(
    "fig_undo",
    family="fig",
    params=[],
    returns="figure",
    doc="Undo the last change.",
    action=True,
)
def fig_undo_op(f, args):
    return {"undone": f.undo()}


@op(
    "fig_redo",
    family="fig",
    params=[],
    returns="figure",
    doc="Redo the last undone change.",
    action=True,
)
def fig_redo_op(f, args):
    return {"redone": f.redo()}
