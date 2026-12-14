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

## 0.1.0

- Initial release: geometry engine, MCP server, renderer, drag-test, exact
  checks, Claude Code and Antigravity plugins, ChatGPT desktop plugin.
