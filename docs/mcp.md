# MCP server

The pipeline as tools an agent host can call.

---

## Why this surface exists

People adopt tools **through their agent host**, not by opening another web application. A standalone
Chainlit app is invisible to anyone working inside Claude Code, Cursor or any MCP-capable host — however
good the app is.

So the same three capabilities are exposed over MCP, with two constraints that come from the
architecture rather than from MCP fashion.

## Install and run

```bash
pip install "sowsprint[mcp]"
python -m sowsprint.mcp        # or: sowsprint-mcp
```

The server speaks MCP over **stdio**.

### Claude Code

```bash
claude mcp add sowsprint -- python -m sowsprint.mcp
```

### Cursor

`~/.cursor/mcp.json`:

```json
{
  "mcpServers": {
    "sowsprint": {
      "command": "python",
      "args": ["-m", "sowsprint.mcp"]
    }
  }
}
```

### Any JSON-RPC client

```json
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"probe","version":"0"}}}
{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}
{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"audit_contract","arguments":{"document_text":"The Supplier shall delete records within 12 months after termination."}}}
```

## The tools

| Tool | Input | Output |
| :-- | :-- | :-- |
| `draft_sow` | brief, jurisdiction | a scoping **plan** and the gaps in the brief |
| `audit_contract` | document text, jurisdiction | each claim with a verdict and the passages it relied on |
| `get_evidence` | clause text, jurisdiction, limit | the passages the engine would cite |

## The three constraints, as properties rather than promises

### No provisioning

`draft_sow` returns a **plan**. It never calls Jira or Notion, and no tool here can — the only path to
provisioning remains the human approval gate in the application.

**A tool call is not a human approval.** Exposing the pipeline to an agent host must not remove the
gate, so the tool stops at the plan. Every response carries `"provisioned": false`, and a test asserts
that no tool has a provisioning path.

### No credentials required

Every tool is backed by the deterministic engine, so a client can try it before configuring a key.

### Answers carry their evidence

`audit_contract` returns the passages it relied on, and `get_evidence` exists so a calling agent can
**check a claim rather than trust it**.

```
$ python -c "from sowsprint.mcp import get_evidence; print(get_evidence('retention deletion').summary)"
5 passage(s) retrieved for the clause.
```

## The honest part

An agent host reading `audit_contract`'s output will treat the verdicts as findings. They are not.

| Limitation | Stated in every response |
| :-- | :-- |
| The verifier's macro-F1 is **0.23** on the 240-case golden benchmark | "treat them as leads, not conclusions" |
| The corpus is the bundled synthetic set | "not your customer's own policies" |
| Nobody reviewed the output | "nothing here is legal advice" |

A tool that returns confident verdicts and hides its measured accuracy is a tool that gets trusted for
the wrong reasons.

## What is not done

| Missing | Consequence |
| :-- | :-- |
| Directory listings | not submitted to the MCP server directories the issue names |
| SSE / HTTP transport | stdio only |
| Authentication | any client that can spawn the process can call it |
| A `draft_sow` that drafts | it returns a plan; the drafting pipeline is not wired into this path |
| Retrieval scoped by customer | `get_evidence` searches the bundled corpus, not a private one |
