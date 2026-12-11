"""The MCP server: the same three tools, over the protocol an agent host speaks.

What the wrapper adds, and what it deliberately does not
--------------------------------------------------------
It adds the protocol: `initialize`, `tools/list`, `tools/call` over stdio. It adds **no capability** —
every tool below is the plain function from `tools.py`, and the constraint that matters (no tool can
provision anything) is a property of those functions rather than of this wrapper.

That separation is deliberate: a protocol wrapper is where authority tends to leak in, because it is
the layer that decides what a remote caller may ask for. Keeping the authority in the tool functions
means a second transport — SSE, HTTP — cannot quietly widen it.
"""

from __future__ import annotations

import json
from typing import Any

from .tools import ToolError, audit_contract, draft_sow, get_evidence

try:  # pragma: no cover - exercised by the integration test, not by the unit suite
    from mcp.server import Server
    from mcp.server.stdio import stdio_server
    from mcp.types import TextContent, Tool
except ImportError:  # pragma: no cover - the package is optional at import time
    Server = None  # type: ignore[assignment]
    stdio_server = None  # type: ignore[assignment]
    TextContent = None  # type: ignore[assignment]
    Tool = None  # type: ignore[assignment]

SERVER_NAME = "sowsprint-mcp"
SERVER_VERSION = "1.0.0"

#: The published tool definitions. Descriptions say what each tool does **and what it will not do**,
#: because a calling agent chooses a tool from its description and a description that overstates is a
#: caller that mis-plans.
TOOL_DEFINITIONS: tuple[dict[str, Any], ...] = (
    {
        "name": "draft_sow",
        "description": (
            "Plan a statement of work for an engagement brief. Returns a scoping plan and the "
            "clarification gaps in the brief. It does NOT provision anything and does NOT call Jira or "
            "Notion: a tool call is not a human approval, and provisioning stays behind the approval "
            "gate in the application."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "brief": {"type": "string", "description": "The engagement brief."},
                "jurisdiction": {
                    "type": "string",
                    "enum": ["EU", "US", "BOTH"],
                    "default": "EU",
                    "description": "The governing jurisdiction.",
                },
            },
            "required": ["brief"],
        },
    },
    {
        "name": "audit_contract",
        "description": (
            "Check the claims in a contract against the compliance corpus. Returns each claim with a "
            "verdict (SUPPORTED, CONTRADICTED, NOT_FOUND, REQUIRES_REVIEW) and the passages it relied "
            "on. Verdicts come from the deterministic verifier and are leads, not conclusions."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "document_text": {"type": "string", "description": "The contract text to audit."},
                "jurisdiction": {
                    "type": "string",
                    "enum": ["EU", "US", "BOTH"],
                    "default": "EU",
                },
            },
            "required": ["document_text"],
        },
    },
    {
        "name": "get_evidence",
        "description": (
            "Retrieve the passages the engine would cite for a clause. Use it to check a claim rather "
            "than trust it: a passage being retrieved does not mean it supports the clause."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "clause_text": {"type": "string", "description": "The clause to find evidence for."},
                "jurisdiction": {"type": "string", "enum": ["EU", "US", "BOTH"], "default": "EU"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 20, "default": 5},
            },
            "required": ["clause_text"],
        },
    },
)


def dispatch(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Run one tool by name. The only place a tool name is resolved, so an unknown name is one check."""
    handlers = {
        "draft_sow": lambda args: draft_sow(
            str(args.get("brief", "")), jurisdiction=str(args.get("jurisdiction", "EU"))
        ),
        "audit_contract": lambda args: audit_contract(
            str(args.get("document_text", "")), jurisdiction=str(args.get("jurisdiction", "EU"))
        ),
        "get_evidence": lambda args: get_evidence(
            str(args.get("clause_text", "")),
            jurisdiction=str(args.get("jurisdiction", "EU")),
            limit=int(args.get("limit", 5) or 5),
        ),
    }
    handler = handlers.get(name)
    if handler is None:
        raise ToolError(f"unknown tool {name!r}; available: {', '.join(sorted(handlers))}")
    return handler(arguments).as_dict()


def build_server():  # pragma: no cover - requires the mcp package
    """Construct the protocol server. Imported lazily so the tools work without the package."""
    if Server is None:
        raise RuntimeError("the `mcp` package is not installed; `pip install mcp`")

    server = Server(SERVER_NAME)

    @server.list_tools()
    async def list_tools() -> list[Any]:
        return [
            Tool(
                name=definition["name"],
                description=definition["description"],
                inputSchema=definition["input_schema"],
            )
            for definition in TOOL_DEFINITIONS
        ]

    @server.call_tool()
    async def call_tool(name: str, arguments: dict[str, Any] | None) -> list[Any]:
        try:
            result = dispatch(name, arguments or {})
        except ToolError as exc:
            raise ValueError(str(exc)) from exc
        return [TextContent(type="text", text=json.dumps(result, indent=2, ensure_ascii=False))]

    return server


async def serve() -> None:  # pragma: no cover - requires a connected client
    """Serve over stdio until the client disconnects."""
    if stdio_server is None:
        raise RuntimeError("the `mcp` package is not installed; `pip install mcp`")
    server = build_server()
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())
