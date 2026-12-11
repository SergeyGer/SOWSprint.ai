"""The MCP tools: no credentials, no provisioning, and answers that carry their evidence.

The three design constraints from the issue are properties of these functions, so they are tested
here rather than asserted in the documentation:

* **no provisioning** — a test walks every tool and every response for a provisioning path;
* **no credentials** — the tools run without a key, on the deterministic engine;
* **evidence** — the audit returns the passages it relied on.
"""

from __future__ import annotations

import ast
import pathlib

import pytest

from sowsprint.mcp import audit_contract, draft_sow, get_evidence
from sowsprint.mcp.tools import JURISDICTIONS, ToolError

BRIEF = (
    "A financial-services customer needs a payments integration scoped, with payment milestones, "
    "termination rights, data protection obligations and service levels."
)
CONTRACT = (
    "The Supplier shall delete customer records within 12 months after contract termination. "
    "The Supplier shall notify the Client of a personal data breach within 30 days."
)


class TestNoCredentialsRequired:
    def test_every_tool_runs_without_a_key(self) -> None:
        assert draft_sow(BRIEF).engine == "offline"
        assert audit_contract(CONTRACT).engine == "offline"
        assert get_evidence("retention deletion").engine == "offline"

    def test_the_engine_is_named_in_the_result(self) -> None:
        assert audit_contract(CONTRACT).as_dict()["engine"] == "offline"


class TestNoProvisioning:
    def test_draft_sow_returns_a_plan_not_a_provision(self) -> None:
        result = draft_sow(BRIEF)
        assert result.plan
        assert result.as_dict()["provisioned"] is False

    def test_the_plan_stops_at_the_approval_gate(self) -> None:
        plan = " ".join(draft_sow(BRIEF).plan).lower()
        assert "approval gate" in plan
        assert "provisioning requires a person" in plan

    def test_every_response_says_it_provisioned_nothing(self) -> None:
        for result in (draft_sow(BRIEF), audit_contract(CONTRACT), get_evidence("records")):
            assert result.as_dict()["provisioned"] is False

    def test_no_tool_module_imports_a_connector(self) -> None:
        """A test walks the imports: a provisioning path added later fails here rather than in review."""
        from sowsprint.mcp import tools as module

        tree = ast.parse(pathlib.Path(module.__file__).read_text(encoding="utf-8"))
        imported: list[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported += [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.append(node.module)
        forbidden = [name for name in imported if "tools.executor" in name or "connectors" in name]
        assert forbidden == []


class TestEvidenceTravelsWithTheAnswer:
    def test_the_audit_returns_the_passages_it_used(self) -> None:
        result = audit_contract(CONTRACT)
        assert result.findings
        assert any(finding.evidence for finding in result.findings)

    def test_every_finding_has_a_verdict_and_a_note(self) -> None:
        for finding in audit_contract(CONTRACT).findings:
            assert finding.verdict in {"SUPPORTED", "CONTRADICTED", "NOT_FOUND", "REQUIRES_REVIEW"}
            assert finding.note

    def test_get_evidence_returns_citable_passages(self) -> None:
        result = get_evidence("retention deletion records")
        assert result.evidence
        for passage in result.evidence:
            assert passage.chunk_id
            assert "§" in passage.citation
            assert passage.text

    def test_get_evidence_says_a_passage_is_not_proof(self) -> None:
        limitations = " ".join(get_evidence("retention").limitations).lower()
        assert "does not mean it supports" in limitations


class TestRefusals:
    def test_an_unsupported_jurisdiction_is_refused(self) -> None:
        with pytest.raises(ToolError, match="jurisdiction"):
            draft_sow(BRIEF, jurisdiction="MARS")

    def test_every_supported_jurisdiction_is_accepted(self) -> None:
        for jurisdiction in JURISDICTIONS:
            assert draft_sow(BRIEF, jurisdiction=jurisdiction).plan

    def test_an_empty_brief_is_refused(self) -> None:
        with pytest.raises(ToolError, match="brief"):
            draft_sow("   ")

    def test_an_empty_document_is_refused(self) -> None:
        with pytest.raises(ToolError):
            audit_contract("")

    def test_an_empty_clause_is_refused(self) -> None:
        with pytest.raises(ToolError):
            get_evidence("")

    def test_a_document_with_no_checkable_claim_says_so(self) -> None:
        """Nothing is not a clean bill of health, and the result says that rather than reporting success."""
        result = audit_contract("Hello.")
        assert not result.findings
        assert "extraction" in " ".join(result.limitations).lower()


class TestTheHonestLimitations:
    def test_the_audit_states_the_measured_accuracy(self) -> None:
        limitations = " ".join(audit_contract(CONTRACT).limitations)
        assert "0.23" in limitations

    def test_it_says_the_corpus_is_not_the_customers(self) -> None:
        limitations = " ".join(audit_contract(CONTRACT).limitations)
        assert "not your customer's own policies" in limitations

    def test_it_says_it_is_not_legal_advice(self) -> None:
        limitations = " ".join(audit_contract(CONTRACT).limitations).lower()
        assert "legal advice" in limitations and "nothing here is" in limitations


class TestToolDefinitions:
    def test_three_tools_are_declared(self) -> None:
        from sowsprint.mcp.server import TOOL_DEFINITIONS

        assert len(TOOL_DEFINITIONS) == 3
        assert {definition["name"] for definition in TOOL_DEFINITIONS} == {
            "draft_sow",
            "audit_contract",
            "get_evidence",
        }

    def test_every_definition_has_a_schema_and_a_description(self) -> None:
        from sowsprint.mcp.server import TOOL_DEFINITIONS

        for definition in TOOL_DEFINITIONS:
            assert definition["description"]
            assert definition["input_schema"]["type"] == "object"
            assert definition["input_schema"]["required"]

    def test_draft_sow_says_it_does_not_provision(self) -> None:
        from sowsprint.mcp.server import TOOL_DEFINITIONS

        definition = next(item for item in TOOL_DEFINITIONS if item["name"] == "draft_sow")
        assert "does NOT provision" in definition["description"]

    def test_dispatch_refuses_an_unknown_tool(self) -> None:
        from sowsprint.mcp.server import dispatch

        with pytest.raises(ToolError, match="unknown tool"):
            dispatch("provision_everything", {})

    def test_dispatch_runs_a_known_tool(self) -> None:
        from sowsprint.mcp.server import dispatch

        result = dispatch("get_evidence", {"clause_text": "retention"})
        assert result["summary"]


class TestTheProtocol:
    """The server over stdio: initialize, tools/list, tools/call.

    Slow and process-spawning, so it is one test rather than a fixture: the point is that a real client
    can do these three things against a real process.
    """

    def test_a_client_can_initialise_list_and_call(self) -> None:
        import json
        import subprocess
        import sys

        messages = [
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "probe", "version": "0"},
                },
            },
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "draft_sow", "arguments": {"brief": "A payments integration with milestones."}},
            },
        ]
        # Write one message at a time and keep stdin open: closing it immediately after the last write
        # races the server's read loop, and the race loses a response every few runs.
        import time

        process = subprocess.Popen(
            [sys.executable, "-m", "sowsprint.mcp"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        assert process.stdin is not None
        for message in messages:
            process.stdin.write(json.dumps(message) + "\n")
            process.stdin.flush()
            time.sleep(0.15)
        responses: dict[int, dict] = {}
        deadline = time.monotonic() + 120
        assert process.stdout is not None
        while len(responses) < 3 and time.monotonic() < deadline:
            line = process.stdout.readline()
            if not line:
                break
            if not line.strip().startswith("{"):
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                continue
            if "id" in item:
                responses[item["id"]] = item
        process.stdin.close()
        process.wait(timeout=60)
        assert responses[1]["result"]["serverInfo"]["name"] == "sowsprint-mcp"
        assert {tool["name"] for tool in responses[2]["result"]["tools"]} == {
            "draft_sow",
            "audit_contract",
            "get_evidence",
        }
        content = json.loads(responses[3]["result"]["content"][0]["text"])
        assert content["provisioned"] is False
        assert content["plan"]
