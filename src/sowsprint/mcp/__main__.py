"""`python -m sowsprint.mcp` — start the server over stdio."""

from __future__ import annotations

import asyncio
import sys


def main() -> int:
    try:
        from .server import serve
    except ImportError:
        print(
            "  the `mcp` package is required to run the server: pip install mcp",
            file=sys.stderr,
        )
        return 2
    try:
        asyncio.run(serve())
    except KeyboardInterrupt:
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
