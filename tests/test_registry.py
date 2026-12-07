import pytest

from geometer_mcp.errors import DuplicateOpError
from geometer_mcp.registry import REGISTRY, op


def test_op_decorator_registers_spec():
    @op("test_registry_noop", family="test", params=[("x", "number")], returns="point")
    def _fn(f, args):
        return {"x": args["x"]}

    spec = REGISTRY["test_registry_noop"]
    assert spec.family == "test"
    assert spec.params == [("x", "number")]
    assert spec.returns == "point"
    assert callable(spec.fn)


def test_duplicate_op_name_rejected():
    with pytest.raises(DuplicateOpError):

        @op("pt_free", family="pt", params=[], returns="free_point")
        def _dup(f, args):
            return {}
