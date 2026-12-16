# Changelog

## 0.2.0 — 2026-12-14

- `snapshot` accepts `png_path`, `svg_path` and `summary_path` to write the
  picture and summary to disk as well as returning them, so clients that cannot show image blocks still deliver
  a file, and the teacher gets a picture to keep. `title` adds a caption.
- `geometer-agents`: one cross-agent installer for Claude Code, Antigravity,
  opencode, Kimi Code, dsh, Codex, Gemini CLI and Cursor. It detects installed
  hosts, installs the server once, merges MCP configs (backing up each file,
  preserving other servers), and copies the five skills.
- `geometer-mcp --version` and `--help` print and exit instead of waiting on
  stdio; `--compact` selects the core tool families like `GEOMETER_COMPACT=1`.
- New operations and tools: `pt_brocard`, `pt_isodynamic`, `pt_orthopole`,
  `pt_radical_center`, `pt_similitude_center`, `ms_arc_length`, and the
  `exact_check` / `drag_test_many` MCP meta tools.
- Undo/redo report whether anything changed; save/load expand `~` and create
  parent folders; `geometer-agents` adds `--status` and `--version`.
- Rendered figures label circles, arcs, polygons, lines, conics and all object
  kinds; the MCP server exposes instructions and drag verdicts.

## 0.1.0

- Initial release: geometry engine, MCP server, renderer, drag-test, exact
  checks, Claude Code and Antigravity plugins, ChatGPT desktop plugin.
