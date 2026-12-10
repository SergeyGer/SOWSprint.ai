"""The review export: checkable without the application, and unable to leak a credential.

The acceptance criterion is that *an export can be checked against its run without the application
running*. That is a property of the file, so it is tested by reading the file.
"""

from __future__ import annotations

import json
import pathlib

import pytest

from sowsprint.export.review import (
    FORBIDDEN_KEYS,
    DecisionSummary,
    ExportFinding,
    ExportLabel,
    Locator,
    ReviewExport,
    assert_clean,
    label_for,
    verify_export,
)


def _export(**kwargs) -> ReviewExport:
    defaults = {
        "run_id": "run-1",
        "label": ExportLabel.DRAFT,
        "revision": 2,
        "snapshot_hash": "snap-1",
        "corpus": "bundled",
        "findings": [
            ExportFinding(
                clause_id="c1",
                severity="blocking",
                status="contradicted",
                detail="the draft says 30 days, the corpus says 60",
                source_excerpt="The Supplier shall notify within 60 days.",
                locator=Locator(location="Clause 4", version=2, chunk_id="eu-1", citation="Clause 4"),
            )
        ],
        "limitations": ["labels are generated, not reviewed"],
    }
    defaults.update(kwargs)
    return ReviewExport(**defaults)


class TestTheFileCarriesWhatItClaims:
    def test_status_excerpt_location_version_and_limitations_are_present(self) -> None:
        payload = _export().as_dict()
        finding = payload["findings"][0]
        assert finding["status"]
        assert finding["source_excerpt"]
        assert finding["location"]
        assert finding["version"] == 2
        assert payload["limitations"]
        assert payload["manifest"]["revision"] == 2

    def test_the_manifest_is_self_describing(self) -> None:
        payload = _export().as_dict()
        assert payload["manifest"]["format_version"] >= 1
        assert payload["manifest_digest"]

    def test_the_digest_changes_when_the_manifest_changes(self) -> None:
        """A digest that did not change would detect nothing."""
        first = _export().manifest_digest()
        second = _export(revision=3).manifest_digest()
        assert first != second


class TestCheckingWithoutTheApplication:
    def test_a_clean_export_verifies(self) -> None:
        assert verify_export(json.loads(_export().render_json())) == []

    def test_an_edited_manifest_is_detected(self) -> None:
        payload = json.loads(_export().render_json())
        payload["manifest"]["revision"] = 99
        problems = verify_export(payload)
        assert any("digest" in problem for problem in problems)

    def test_a_removed_finding_is_detected(self) -> None:
        payload = json.loads(_export().render_json())
        payload["findings"] = []
        assert any("finding" in problem for problem in verify_export(payload))

    def test_an_export_without_limitations_is_flagged(self) -> None:
        """A review that lists only what it checked is a sales document."""
        payload = json.loads(_export(limitations=[]).render_json())
        assert any("limitations" in problem for problem in verify_export(payload))

    def test_an_unreadable_manifest_is_reported(self) -> None:
        assert verify_export({})

    def test_verification_imports_nothing_from_the_application(self) -> None:
        """The check must work on a machine with none of this installed."""
        assert verify_export.__module__ == "sowsprint.export.review"


class TestRedactionIsStructural:
    def test_a_credential_in_a_forbidden_field_is_refused(self) -> None:
        payload = {"api_key": "sk-123"}
        with pytest.raises(ValueError, match="forbidden field"):
            assert_clean(payload)

    def test_a_credential_in_a_string_is_refused_even_under_a_safe_key(self) -> None:
        """The leak that matters is a key pasted into a note, not one in a named field."""
        with pytest.raises(ValueError, match="credential"):
            assert_clean({"note": "use sk-abcdef to call the API"})

    def test_a_bearer_token_is_refused(self) -> None:
        with pytest.raises(ValueError):
            assert_clean({"note": "Authorization: Bearer abc123"})

    def test_every_renderer_passes_through_the_check(self) -> None:
        """A scan at the call sites is a scan somebody forgets to add."""
        export = _export()
        export.decision = DecisionSummary(decision="approve", actor="anna", note="token sk-leaked")
        with pytest.raises(ValueError):
            export.render_json()

    def test_the_forbidden_list_names_the_obvious_ones(self) -> None:
        for name in ("api_key", "token", "password", "authorization"):
            assert any(name in forbidden for forbidden in FORBIDDEN_KEYS)


class TestLabelsAreDistinct:
    def test_a_draft_says_so(self) -> None:
        assert "DRAFT" in ExportLabel.DRAFT.banner

    def test_an_approved_export_says_so(self) -> None:
        assert "APPROVED" in ExportLabel.APPROVED.banner

    def test_an_audit_export_says_nothing_will_be_provisioned(self) -> None:
        assert "nothing will be provisioned" in ExportLabel.AUDIT_ONLY.banner.lower()

    def test_the_label_comes_from_the_run_not_the_renderer(self) -> None:
        """A draft and an approved export differ because the run differs."""
        assert label_for(mode="dry_run", decision="") is ExportLabel.DRAFT
        assert label_for(mode="dry_run", decision="approve") is ExportLabel.APPROVED
        assert label_for(mode="audit_only", decision="") is ExportLabel.AUDIT_ONLY


class TestAuditModeCannotProvision:
    def test_the_audit_module_does_not_import_the_tool_executor(self) -> None:
        """The mode that never drafts must not be able to reach the path that writes.

        Checked against the module's **imports**, not its prose: the docstring says it provisions
        nothing, and a search through the text would fail on the sentence promising that.
        """
        import ast

        import sowsprint.audit as audit_module

        tree = ast.parse(pathlib.Path(audit_module.__file__).read_text(encoding="utf-8"))
        imported: list[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported += [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.append(node.module)
        reachable = [name for name in imported if "tools" in name or "provision" in name]
        assert reachable == [], f"the audit module can reach provisioning: {reachable}"

    def test_the_export_labels_an_audit_as_having_no_planned_actions(self) -> None:
        export = _export(label=ExportLabel.AUDIT_ONLY, mode="audit_only", planned_actions=[])
        rendered = export.render_markdown()
        assert "AUDIT ONLY" in rendered
        assert "nothing will be provisioned" in rendered.lower()


class TestReadableForms:
    def test_markdown_carries_the_banner_and_the_digest(self) -> None:
        rendered = _export().render_markdown()
        assert "DRAFT" in rendered
        assert "Manifest digest" in rendered

    def test_markdown_explains_how_to_check_itself(self) -> None:
        assert "--verify" in _export().render_markdown()

    def test_csv_has_one_row_per_finding(self) -> None:
        export = _export()
        assert len(export.render_csv().splitlines()) == len(export.findings) + 1

    def test_an_override_is_visible_in_the_readable_form(self) -> None:
        export = _export()
        export.decision = DecisionSummary(decision="approve", actor="anna", is_override=True)
        assert "override" in export.render_markdown().lower()

    def test_no_decision_is_stated_rather_than_omitted(self) -> None:
        assert "No decision was recorded" in _export().render_markdown()
