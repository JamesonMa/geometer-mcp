"""A small vendored MCP server: JSON-RPC over stdio, one tool per operation."""

from .server import GeometerServer, main, run_stdio

__all__ = ["GeometerServer", "main", "run_stdio"]
