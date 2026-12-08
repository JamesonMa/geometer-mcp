from ..core import Figure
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
    target = args["ref"]
    f.set_params(target.id, {"range": [float(args["lo"]), float(args["hi"])]})
    return target
