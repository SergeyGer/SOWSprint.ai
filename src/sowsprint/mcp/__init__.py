"""The MCP surface: the pipeline as tools an agent host can call.

The package is importable without the `mcp` client library installed: `tools.py` holds the behaviour
and `server.py` holds the protocol, so a script or a test can use the tools without speaking JSON-RPC
and a deployment without the package can still import the schemas.
"""

from .tools import (
    Finding,
    Passage,
    ToolError,
    ToolResult,
    audit_contract,
    draft_sow,
    get_evidence,
)

__all__ = [
    "Finding",
    "Passage",
    "ToolError",
    "ToolResult",
    "audit_contract",
    "draft_sow",
    "get_evidence",
]
