"""The MCP tool surface, generated from the operation registry.

The server holds one figure per session. Every registry operation becomes a
tool whose input schema is generated from ``OpSpec.params``; eight meta tools
add batching, discovery, relation checking, exact checking, drag-testing (one
or many relations), snapshots and update checks: ``batch``, ``catalog``,
``check_relation``, ``exact_check``, ``drag_test``, ``drag_test_many``,
``snapshot``, ``check_for_updates``.
"""

from __future__ import annotations

import base64
import json
import re
import sys
from pathlib import Path

from ..core import Figure, Obj
from ..errors import (
    AmbiguousError,
    DegenerateError,
    DuplicateLabelError,
    DuplicateObjectError,
    DuplicateOpError,
    ExactUnavailableError,
    GeometerError,
    NoIntersectionError,
    NotSupportedError,
    ParseError,
    UnknownObjectError,
    UnknownOpError,
)
from ..registry import REGISTRY

SUPPORTED_PROTOCOL_VERSIONS = (
    "2024-11-05",
    "2025-03-26",
    "2025-06-18",
    "2025-11-25",
)
PROTOCOL_VERSION = SUPPORTED_PROTOCOL_VERSIONS[-1]
SERVER_NAME = "geometer-mcp"
SERVER_VERSION = "0.2.0"
SERVER_INSTRUCTIONS = (
    "Geometer is a headless dynamic-geometry engine. Build figures with the "
    "tool families (pt_, ln_, ci_, ix_, pg_, cn_, tf_, ms_, pr_, cl_, mc_, lo_), "
    "measure them, and show the picture with snapshot. For any conjecture use "
    "drag_test and report total/valid/invalid/holds/fails and the seed; say "
    "'holds on N/N valid samples', never 'proved'. Use exact_check only for the "
    "current configuration. Call catalog once to see every tool signature."
)

META_NAMES = {
    "batch",
    "catalog",
    "check_for_updates",
    "check_relation",
    "drag_test",
    "drag_test_many",
    "exact_check",
    "snapshot",
}
COMPACT_FAMILIES = {"fig", "pt", "ix", "ln", "ci", "ms", "pr"}

PARAM_TYPES = {
    "ref": {"type": "string", "description": "object id or label"},
    "pointlist": {"type": "array", "items": {"type": "string"}},
    "number": {"type": "number"},
    "integer": {"type": "integer"},
    "string": {"type": "string"},
    "boolean": {"type": "boolean"},
    "array": {"type": "array"},
    "object": {"type": "object"},
}


def _schema(properties: dict, required: list[str] | None = None) -> dict:
    return {
        "type": "object",
        "properties": properties,
        "required": list(required or []),
    }


SESSION_TOOLS = [
    ("fig_new", "Start a new empty figure.", _schema({})),
    (
        "fig_load",
        "Load a figure from a JSON file.",
        _schema({"path": {"type": "string"}}, ["path"]),
    ),
    (
        "fig_save",
        "Save the current figure to a JSON file.",
        _schema({"path": {"type": "string"}}, ["path"]),
    ),
    ("fig_export_json", "Return the current figure as schema-v1 JSON.", _schema({})),
    ("fig_list", "List the objects in the current figure.", _schema({})),
    (
        "fig_delete",
        "Delete an object and everything that depends on it.",
        _schema({"ref": {"type": "string"}}, ["ref"]),
    ),
    ("fig_clear", "Remove every object but keep the figure.", _schema({})),
    (
        "fig_label",
        "Give an object a unique label.",
        _schema({"ref": {"type": "string"}, "label": {"type": "string"}}, ["ref", "label"]),
    ),
    ("fig_clone", "Return a copy of the current figure as JSON.", _schema({})),
    ("fig_undo", "Undo the last change.", _schema({})),
    ("fig_redo", "Redo the last undone change.", _schema({})),
]

META_TOOLS = [
    (
        "batch",
        "Run several tool calls in one round-trip.",
        _schema(
            {
                "calls": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "tool": {"type": "string"},
                            "args": {"type": "object"},
                        },
                        "required": ["tool"],
                    },
                }
            },
            ["calls"],
        ),
    ),
    ("catalog", "List every tool with its signature.", _schema({})),
    (
        "check_relation",
        "Evaluate a relation expression against the current figure.",
        _schema(
            {
                "expr": {"type": "string"},
                "tolerance": {"type": "number"},
                "exact": {"type": "boolean"},
            },
            ["expr"],
        ),
    ),
    (
        "exact_check",
        (
            "Check a relation exactly at the current configuration with sympy "
            "(verified, unavailable or failed). Not a proof over free parameters."
        ),
        _schema({"expr": {"type": "string"}}, ["expr"]),
    ),
    (
        "drag_test",
        "Sample every parameter jointly and report whether a relation survives.",
        _schema(
            {
                "expr": {"type": "string"},
                "n": {"type": "integer"},
                "seed": {"type": "integer"},
                "tol": {"type": "number"},
                "ranges": {"type": "object"},
                "exact": {"type": "boolean"},
                "png_path": {"type": "string"},
            },
            ["expr"],
        ),
    ),
    (
        "drag_test_many",
        (
            "Run drag_test for several relations in one call. Returns one report per "
            "expression and attaches the worst counterexample image when any fails."
        ),
        _schema(
            {
                "exprs": {"type": "array", "items": {"type": "string"}},
                "n": {"type": "integer"},
                "seed": {"type": "integer"},
                "tol": {"type": "number"},
                "ranges": {"type": "object"},
                "exact": {"type": "boolean"},
                "png_path": {"type": "string"},
            },
            ["exprs"],
        ),
    ),
    (
        "snapshot",
        ("Render the figure to a PNG plus a text summary. Optional png_path/svg_path "
        "also write the picture to disk."),
        _schema(
            {
                "labels": {"type": "boolean"},
                "measurements": {"type": "array", "items": {"type": "string"}},
                "size": {"type": "array", "items": {"type": "integer"}},
                "include_svg": {"type": "boolean"},
                "png_path": {"type": "string"},
                "svg_path": {"type": "string"},
                "title": {"type": "string"},
                "show_axes": {"type": "boolean"},
                "summary_path": {"type": "string"},
            }
        ),
    ),
    (
        "check_for_updates",
        "Check GitHub Releases for a newer version of the Geometer plugin.",
        _schema({}),
    ),
]


def _drag_verdict(report) -> str:
    if report.inconclusive or report.valid == 0:
        return (
            f"Inconclusive: only {report.valid} of {report.total} samples were valid "
            f"(seed {report.seed})."
        )
    if report.fails == 0:
        return (
            f"Holds on {report.holds}/{report.valid} valid samples within tolerance "
            f"(seed {report.seed})."
        )
    return (
        f"Fails on {report.fails} of {report.valid} valid samples; max residual "
        f"{report.max_residual:.6g} (seed {report.seed})."
    )


def _snake(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


ERROR_CODES = {
    UnknownOpError: "invalid_op",
    UnknownObjectError: "unknown_object",
    ParseError: "parse_error",
    NoIntersectionError: "no_intersection",
    DegenerateError: "degenerate",
    AmbiguousError: "ambiguous",
    ExactUnavailableError: "exact_unavailable",
    NotSupportedError: "not_supported",
    DuplicateObjectError: "duplicate_object",
    DuplicateLabelError: "duplicate_label",
    DuplicateOpError: "duplicate_op",
}


def _error_code(exc: Exception) -> str:
    for cls in type(exc).__mro__:
        if cls in ERROR_CODES:
            return ERROR_CODES[cls]
        if cls.__name__ == "RelationError":
            return "relation_error"
    return _snake(type(exc).__name__)


def _obj_payload(obj: Obj) -> dict:
    return {
        "id": obj.id,
        "kind": obj.kind,
        "label": obj.label,
        "params": dict(obj.params),
        "state": dict(obj.state),
    }


class GeometerServer:
    """One figure per session, with tools generated from the registry."""

    def __init__(self, compact: bool = False, figure: Figure | None = None):
        self.figure = figure if figure is not None else Figure()
        self.compact = compact

    # ---- tool discovery -------------------------------------------------

    def list_tools(self) -> list[dict]:
        tools = []
        for name, spec in sorted(REGISTRY.items()):
            if name in META_NAMES:
                continue
            if self.compact and spec.family not in COMPACT_FAMILIES:
                continue
            properties = {
                parameter: dict(PARAM_TYPES.get(kind, {"type": "string"}))
                for parameter, kind in spec.params
            }
            required = [p for p, _ in spec.params if p not in spec.defaults]
            tools.append(
                {
                    "name": name,
                    "description": spec.doc or name,
                    "inputSchema": _schema(properties, required),
                }
            )
        # The fig session tools are part of the compact core too. Ones that
        # also exist in the registry are already listed from there.
        for name, description, schema in SESSION_TOOLS:
            if name in REGISTRY:
                continue
            tools.append(
                {"name": name, "description": description, "inputSchema": schema}
            )
        for name, description, schema in META_TOOLS:
            tools.append(
                {"name": name, "description": description, "inputSchema": schema}
            )
        return sorted(tools, key=lambda tool: tool["name"])

    # ---- dispatch -------------------------------------------------------

    def call_tool(self, name: str, arguments: dict | None = None):
        args = dict(arguments or {})
        if name == "batch":
            return self._batch(args)
        if name == "catalog":
            return self._catalog()
        if name == "check_relation":
            return self._check_relation(args)
        if name == "exact_check":
            return self._exact_check(args)
        if name == "drag_test":
            return self._drag_test(args)
        if name == "drag_test_many":
            return self._drag_test_many(args)
        if name == "snapshot":
            return self._snapshot(args)
        if name == "check_for_updates":
            return self._check_for_updates()
        handler = getattr(self, f"_tool_{name}", None)
        if handler is not None:
            return handler(args)
        if name not in REGISTRY:
            raise UnknownOpError(name)
        return self._serialize(self.figure.call(name, args))

    def _serialize(self, result):
        if isinstance(result, Obj):
            return _obj_payload(result)
        if isinstance(result, Figure):
            return result.to_json()
        return result

    # ---- session tools --------------------------------------------------

    def _tool_fig_new(self, args):
        self.figure = Figure()
        return {"created": "figure"}

    def _tool_fig_load(self, args):
        from .. import serialize

        self.figure = serialize.load(args["path"])
        return {"loaded": args["path"], "objects": len(self.figure.objs)}

    def _tool_fig_save(self, args):
        from .. import serialize

        serialize.save(self.figure, args["path"])
        return {"saved": args["path"], "objects": len(self.figure.objs)}

    def _tool_fig_export_json(self, args):
        return self.figure.to_json()

    def _tool_fig_list(self, args):
        return {"objects": self.figure.list_objects()}

    def _tool_fig_delete(self, args):
        self.figure.delete(args["ref"])
        return {"deleted": args["ref"]}

    def _tool_fig_clear(self, args):
        self.figure.clear()
        return {"cleared": True}

    def _tool_fig_label(self, args):
        self.figure.set_label(args["ref"], args["label"])
        return {"labeled": args["ref"], "label": args["label"]}

    def _tool_fig_clone(self, args):
        return self.figure.clone().to_json()

    def _tool_fig_undo(self, args):
        return {"undone": self.figure.undo(), "objects": len(self.figure.objs)}

    def _tool_fig_redo(self, args):
        return {"redone": self.figure.redo(), "objects": len(self.figure.objs)}

    # ---- meta tools -----------------------------------------------------

    def _batch(self, args):
        calls = args.get("calls")
        if not isinstance(calls, list):
            raise TypeError("batch needs a 'calls' list")
        results = []
        for item in calls:
            try:
                value = self.call_tool(item["tool"], item.get("args") or {})
                if isinstance(value, dict) and "_image" in value:
                    value = {k: v for k, v in value.items() if k != "_image"}
                results.append({"ok": True, "result": value})
            except Exception as exc:  # noqa: BLE001 - reported per call
                results.append(
                    {"ok": False, "error": {"type": type(exc).__name__, "message": str(exc)}}
                )
        return results

    def _catalog(self) -> dict:
        lines = ["| tool | family | signature | description |", "|---|---|---|---|"]
        for tool in self.list_tools():
            name = tool["name"]
            spec = REGISTRY.get(name)
            family = spec.family if spec is not None else "meta"
            properties = tool["inputSchema"]["properties"]
            signature = ", ".join(properties) if properties else ""
            description = tool["description"].replace("|", "\\|").replace("\n", " ")
            lines.append(f"| {name} | {family} | {signature} | {description} |")
        return {"markdown": "\n".join(lines), "tools": len(self.list_tools())}

    def _check_relation(self, args) -> dict:
        from ..rel.evaluate import check_relation

        report = check_relation(
            self.figure, args["expr"], float(args.get("tolerance", 1e-9))
        )
        if args.get("exact"):
            from ..exact import exact_check

            report["exact"] = exact_check(self.figure, args["expr"])
        return report

    def _exact_check(self, args) -> dict:
        from ..exact import exact_check

        report = exact_check(self.figure, args["expr"])
        return {"expression": args["expr"], **report}

    def _drag_test(self, args) -> dict:
        from ..drag import drag_test

        report = drag_test(
            self.figure,
            args["expr"],
            n=int(args.get("n", 200)),
            seed=int(args.get("seed", 0)),
            tol=float(args.get("tol", 1e-6)),
            ranges=args.get("ranges"),
            exact=bool(args.get("exact", False)),
        )
        payload = {
            "expression": report.expression,
            "total": report.total,
            "valid": report.valid,
            "invalid": report.invalid,
            "holds": report.holds,
            "fails": report.fails,
            "max_residual": report.max_residual,
            "min_margin": report.min_margin,
            "worst": report.worst,
            "seed": report.seed,
            "valid_fraction": report.valid_fraction,
            "inconclusive": report.inconclusive,
            "tolerance": report.tolerance,
            "verdict": _drag_verdict(report),
            "_image": report.png,
        }
        if args.get("png_path") and report.png:
            path = Path(args["png_path"]).expanduser()
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(report.png)
            payload["png_path"] = str(path.resolve())
        return payload

    def _drag_test_many(self, args) -> dict:
        exprs = args.get("exprs")
        if not isinstance(exprs, list) or not exprs or not all(
            isinstance(expr, str) for expr in exprs
        ):
            raise ValueError("drag_test_many needs a non-empty 'exprs' list of strings")
        shared = {
            key: args[key]
            for key in ("n", "seed", "tol", "ranges", "exact")
            if key in args
        }
        results = []
        image = None
        image_for = None
        for expr in exprs:
            payload = self._drag_test({**shared, "expr": expr})
            png = payload.pop("_image", None)
            results.append(payload)
            if image is None and payload["fails"] > 0:
                image, image_for = png, expr
        response = {
            "results": results,
            "seed": results[0]["seed"],
            "tolerance": results[0]["tolerance"],
            "failing": sum(1 for item in results if item["fails"] > 0),
            "inconclusive": any(item["inconclusive"] for item in results),
        }
        if image is not None:
            response["_image"] = image
            response["image_for"] = image_for
            if args.get("png_path"):
                path = Path(args["png_path"]).expanduser()
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(image)
                response["png_path"] = str(path.resolve())
        return response

    def _check_for_updates(self) -> dict:
        from ..updates import check_for_updates

        return check_for_updates()

    def _snapshot(self, args) -> dict:
        from ..render import render_snapshot

        size = tuple(args.get("size") or (800, 600))
        png, svg, summary = render_snapshot(
            self.figure,
            labels=bool(args.get("labels", True)),
            measurements=args.get("measurements"),
            size=size,
            title=args.get("title"),
            show_axes=bool(args.get("show_axes", False)),
        )
        payload = {"summary": summary, "_image": png}
        if args.get("include_svg"):
            payload["svg"] = svg
        if args.get("png_path"):
            path = Path(args["png_path"]).expanduser()
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(png)
            payload["png_path"] = str(path.resolve())
        if args.get("svg_path"):
            path = Path(args["svg_path"]).expanduser()
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(svg, encoding="utf-8", newline="\n")
            payload["svg_path"] = str(path.resolve())
        if args.get("summary_path"):
            path = Path(args["summary_path"]).expanduser()
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(summary, encoding="utf-8", newline="\n")
            payload["summary_path"] = str(path.resolve())
        return payload

    # ---- JSON-RPC -------------------------------------------------------

    def handle(self, message: dict) -> dict | None:
        if not isinstance(message, dict):
            return self._error(None, -32600, "invalid request", "invalid_request")
        request_id = message.get("id")
        method = message.get("method")

        if request_id is None:
            # notifications never get a response
            return None

        if method == "initialize":
            params = message.get("params") or {}
            requested = params.get("protocolVersion")
            version = (
                requested
                if requested in SUPPORTED_PROTOCOL_VERSIONS
                else PROTOCOL_VERSION
            )
            return self._ok(
                request_id,
                {
                    "protocolVersion": version,
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
                    "instructions": SERVER_INSTRUCTIONS,
                },
            )
        if method == "ping":
            return self._ok(request_id, {})
        if method == "tools/list":
            return self._ok(request_id, {"tools": self.list_tools()})
        if method == "tools/call":
            params = message.get("params") or {}
            name = params.get("name")
            try:
                payload = self.call_tool(name, params.get("arguments") or {})
            except GeometerError as exc:
                return self._error(request_id, -32000, str(exc), _error_code(exc))
            except (KeyError, TypeError, ValueError, ArithmeticError, OSError) as exc:
                return self._error(request_id, -32602, str(exc), "invalid_params")
            except Exception as exc:  # noqa: BLE001 - never kill the server
                return self._error(
                    request_id, -32603, f"{type(exc).__name__}: {exc}", "internal_error"
                )
            return self._ok(request_id, self._tool_result(payload))
        return self._error(request_id, -32601, f"unknown method {method!r}", "unknown_method")

    @staticmethod
    def _ok(request_id, result):
        return {"jsonrpc": "2.0", "id": request_id, "result": result}

    @staticmethod
    def _error(request_id, code, message, data_code=None):
        error = {"code": code, "message": message}
        if data_code:
            error["data"] = {"code": data_code}
        return {"jsonrpc": "2.0", "id": request_id, "error": error}

    @staticmethod
    def _tool_result(payload) -> dict:
        image = None
        if isinstance(payload, dict) and "_image" in payload:
            image = payload.get("_image")
            payload = {key: value for key, value in payload.items() if key != "_image"}
        content = [
            {
                "type": "text",
                "text": json.dumps(
                    payload,
                    indent=2,
                    sort_keys=True,
                    default=str,
                    allow_nan=False,
                ),
            }
        ]
        if image:
            content.append(
                {
                    "type": "image",
                    "mimeType": "image/png",
                    "data": base64.b64encode(image).decode("ascii"),
                }
            )
        return {"content": content, "isError": False}


def _reject_json_constant(value: str):
    raise ValueError(f"invalid JSON constant {value!r}")


def run_stdio(server: GeometerServer, instream=None, outstream=None) -> None:
    """Serve newline-delimited JSON-RPC until the input closes."""
    instream = instream or sys.stdin.buffer
    outstream = outstream or sys.stdout.buffer
    for line in instream:
        if not line.strip():
            continue
        try:
            if isinstance(line, bytes):
                text = line.decode("utf-8")
            else:
                text = str(line)
            message = json.loads(text, parse_constant=_reject_json_constant)
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
            response = GeometerServer._error(
                None, -32700, f"parse error: {exc}", "parse_error"
            )
        else:
            try:
                response = server.handle(message)
            except Exception as exc:  # noqa: BLE001 - one bad call must not stop the loop
                response = GeometerServer._error(
                    message.get("id") if isinstance(message, dict) else None,
                    -32603,
                    f"{type(exc).__name__}: {exc}",
                    "internal_error",
                )
        if response is not None:
            outstream.write(
                (json.dumps(response, allow_nan=False) + "\n").encode("utf-8")
            )
            outstream.flush()


USAGE = (
    "usage: geometer-mcp [--version] [--compact] [--help]\n\n"
    "Serve Geometer over MCP on stdio (newline-delimited JSON-RPC).\n"
    "--compact lists only the core fig/pt/ix/ln/ci/ms/pr tool families."
)


def main() -> None:
    import os

    argv = sys.argv[1:]
    if "--version" in argv or "-V" in argv:
        print(f"{SERVER_NAME} {SERVER_VERSION}")
        return
    if "--help" in argv or "-h" in argv:
        print(USAGE)
        return
    compact = os.environ.get("GEOMETER_COMPACT") == "1" or "--compact" in argv
    run_stdio(GeometerServer(compact=compact))
