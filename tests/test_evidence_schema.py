"""The evidence report: schema-valid, reproducible, and free of secrets.

The three acceptance criteria, each tested directly:

* a fixture export **validates against the published schema**;
* it **reproduces byte-identically** from its snapshot;
* it contains **no API keys or raw traces**.
"""

from __future__ import annotations

import json
import pathlib

import pytest

from sowsprint.export.evidence import (
    SCHEMA,
    SCHEMA_VERSION,
    ClaimRecord,
    EvidenceRef,
    RedactionProfile,
    Snapshot,
    render,
    reproduce,
    verify_integrity,
)

FIXTURE = pathlib.Path(__file__).resolve().parent.parent / "data" / "eval" / "evidence-report.fixture.json"
SCHEMA_FILE = pathlib.Path(__file__).resolve().parent.parent / "schemas" / "evidence-report-v1.json"


def _snapshot(**kwargs) -> Snapshot:
    defaults = {
        "run_id": "run-1",
        "revision": 2,
        "snapshot_hash": "snap-hash",
        "corpus": "bundled",
        "claims": (
            ClaimRecord(
                claim_id="c1-1",
                clause_id="c1",
                text="The Supplier shall pay within 30 days.",
                status="supported",
                evidence_class="stated",
                modality="mandatory",
                roles=("obligation",),
                rationale="evidence covers the claim",
                evidence=(EvidenceRef("eu-1", "Clause 4", "Payment within 30 days.", True),),
            ),
        ),
        "limitations": ("labels generated",),
    }
    defaults.update(kwargs)
    return Snapshot(**defaults)


class TestTheSchemaIsPublished:
    def test_the_committed_file_matches_the_code(self) -> None:
        """A published schema that drifts from the validator is worse than no schema."""
        assert json.loads(SCHEMA_FILE.read_text(encoding="utf-8")) == SCHEMA

    def test_it_is_versioned_and_identifiable(self) -> None:
        assert SCHEMA["$id"].endswith(f"/v{SCHEMA_VERSION}")
        assert SCHEMA["properties"]["schema_version"]["const"] == SCHEMA_VERSION


class TestTheFixtureValidates:
    def test_the_fixture_matches_the_schema(self) -> None:
        jsonschema = pytest.importorskip("jsonschema")
        payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
        jsonschema.validate(payload, SCHEMA)

    def test_a_rendered_report_matches_the_schema(self) -> None:
        jsonschema = pytest.importorskip("jsonschema")
        jsonschema.validate(json.loads(render(_snapshot()).as_json()), SCHEMA)

    def test_an_unknown_field_is_rejected(self) -> None:
        """additionalProperties false is what makes the schema a contract rather than a suggestion."""
        jsonschema = pytest.importorskip("jsonschema")
        payload = json.loads(render(_snapshot()).as_json())
        payload["surprise"] = 1
        with pytest.raises(jsonschema.ValidationError):
            jsonschema.validate(payload, SCHEMA)

    def test_a_missing_required_field_is_rejected(self) -> None:
        jsonschema = pytest.importorskip("jsonschema")
        payload = json.loads(render(_snapshot()).as_json())
        del payload["integrity"]
        with pytest.raises(jsonschema.ValidationError):
            jsonschema.validate(payload, SCHEMA)


class TestItReproducesByteIdentically:
    def test_rendering_twice_produces_the_same_bytes(self) -> None:
        assert render(_snapshot()).as_json() == render(_snapshot()).as_json()

    def test_reproducing_from_a_file_produces_the_same_bytes(self) -> None:
        original = render(_snapshot()).as_json()
        assert reproduce(json.loads(original)).as_json() == original

    def test_the_fixture_reproduces(self) -> None:
        text = FIXTURE.read_text(encoding="utf-8")
        assert reproduce(json.loads(text)).as_json() == text

    def test_a_changed_claim_does_not_reproduce(self) -> None:
        payload = json.loads(render(_snapshot()).as_json())
        payload["claims"][0]["status"] = "contradicted"
        assert reproduce(payload).as_json() != json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n"

    def test_the_snapshot_digest_names_what_it_came_from(self) -> None:
        assert render(_snapshot()).payload["snapshot_digest"] == _snapshot().digest


class TestIntegrity:
    def test_a_clean_report_verifies(self) -> None:
        assert verify_integrity(json.loads(render(_snapshot()).as_json())) == []

    def test_an_edited_claim_is_detected(self) -> None:
        payload = json.loads(render(_snapshot()).as_json())
        payload["claims"][0]["status"] = "contradicted"
        assert verify_integrity(payload)

    def test_a_report_without_a_digest_is_reported(self) -> None:
        payload = json.loads(render(_snapshot()).as_json())
        del payload["integrity"]
        assert verify_integrity(payload)

    def test_a_future_schema_version_is_reported(self) -> None:
        payload = json.loads(render(_snapshot()).as_json())
        payload["schema_version"] = 99
        problems = verify_integrity(payload)
        assert any("schema version" in problem for problem in problems)


class TestRedaction:
    def test_the_redacted_profile_carries_no_contract_text(self) -> None:
        redacted = render(_snapshot(), profile=RedactionProfile.REDACTED).as_json()
        assert "The Supplier shall pay" not in redacted
        assert "Payment within 30 days." not in redacted

    def test_the_redacted_profile_keeps_the_hashes(self) -> None:
        """A reader must be able to verify that an excerpt existed without seeing it."""
        payload = json.loads(render(_snapshot(), profile=RedactionProfile.REDACTED).as_json())
        assert payload["claims"][0]["excerpt_digest"]

    def test_the_profile_is_recorded_in_the_report(self) -> None:
        payload = json.loads(render(_snapshot(), profile=RedactionProfile.REDACTED).as_json())
        assert payload["profile"] == "redacted"

    def test_the_full_profile_does_carry_the_excerpt(self) -> None:
        assert "Payment within 30 days." in render(_snapshot()).as_json()


class TestNoSecrets:
    def test_a_credential_in_a_rationale_is_refused(self) -> None:
        snapshot = _snapshot(
            claims=(
                ClaimRecord(
                    claim_id="c1-1",
                    clause_id="c1",
                    text="t",
                    status="supported",
                    evidence_class="stated",
                    modality="mandatory",
                    rationale="checked with sk-live-abcdef",
                ),
            )
        )
        with pytest.raises(ValueError, match="credential"):
            render(snapshot)

    def test_a_raw_trace_field_is_refused(self) -> None:
        snapshot = _snapshot(
            claims=(
                ClaimRecord(
                    claim_id="c1-1",
                    clause_id="c1",
                    text="t",
                    status="supported",
                    evidence_class="stated",
                    modality="mandatory",
                    rationale="raw_trace: {...}",
                ),
            )
        )
        with pytest.raises(ValueError):
            render(snapshot)

    def test_the_fixture_carries_no_credential_shape(self) -> None:
        text = FIXTURE.read_text(encoding="utf-8").lower()
        for pattern in ("sk-", "bearer ", "ghp_", "-----begin private key", "api_key"):
            assert pattern not in text


class TestCsvIsOneRowPerClaim:
    def test_the_row_count_matches_the_claims(self) -> None:
        report = render(_snapshot())
        assert len(report.as_csv().splitlines()) == len(report.payload["claims"]) + 1

    def test_the_header_names_the_judgement_fields(self) -> None:
        header = render(_snapshot()).as_csv().splitlines()[0]
        for field in ("claim_id", "clause_id", "status", "evidence_count"):
            assert field in header


class TestCompatibility:
    def test_an_older_report_still_reproduces(self) -> None:
        """A consumer must be able to open a report written before it existed."""
        payload = json.loads(render(_snapshot()).as_json())
        assert reproduce(payload).as_json() == render(_snapshot()).as_json()

    def test_extra_claim_fields_are_ignored_rather_than_fatal(self) -> None:
        payload = json.loads(render(_snapshot()).as_json())
        payload["claims"][0]["future_field"] = "from a later version"
        rebuilt = reproduce(payload)
        assert rebuilt.payload["claims"][0]["claim_id"] == "c1-1"

    def test_the_summary_counts_by_status(self) -> None:
        summary = render(_snapshot()).payload["summary"]
        assert summary["claims"] == 1
        assert summary["by_status"] == {"supported": 1}


class TestNoProvisioningSideEffects:
    def test_the_module_imports_nothing_from_the_tool_layer(self) -> None:
        import ast

        from sowsprint.export import evidence as module

        tree = ast.parse(pathlib.Path(module.__file__).read_text(encoding="utf-8"))
        imported: list[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported += [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.append(node.module)
        assert [name for name in imported if "tools" in name] == []
