"""Run the cross-agent installer straight from a checkout."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from geometer_mcp.agents import main

if __name__ == "__main__":
    raise SystemExit(main())
