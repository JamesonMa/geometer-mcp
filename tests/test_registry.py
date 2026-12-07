import pytest

from geometer_mcp.errors import DuplicateOpError
from geometer_mcp.registry import REGISTRY, op


@pytest.fixture(autouse=True)
def restore_registry():
    """Registry tests register temporary operations; the registry must be left
    exactly as it was, or later tests see them."""
    before = dict(REGISTRY)
    yield
    REGISTRY.clear()
    REGISTRY.update(before)


def test_op_decorator_registers_spec():
    @op(
        "test_registry_noop",
        family="test",
        params=[("x", "number")],
        returns="point",
        doc="A temporary operation used by this test.",
    )
    def _fn(f, args):
        return {"x": args["x"]}

    spec = REGISTRY["test_registry_noop"]
    assert spec.family == "test"
    assert spec.params == [("x", "number")]
    assert spec.returns == "point"
    assert callable(spec.fn)


def test_duplicate_op_name_rejected():
    with pytest.raises(DuplicateOpError):

        @op("pt_free", family="pt", params=[], returns="free_point", doc="duplicate")
        def _dup(f, args):
            return {}


def test_the_registry_is_restored_after_the_test():
    assert "test_registry_noop" not in REGISTRY


def test_op_spec_reports_its_dependency_count():
    @op(
        "test_registry_deps",
        family="test",
        params=[("a", "ref"), ("x", "number")],
        returns="point",
        doc="A temporary operation used by this test.",
    )
    def _fn(f, args):
        return {}

    assert REGISTRY["test_registry_deps"].deps == 1
