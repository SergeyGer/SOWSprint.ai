"""The baseline is a promise about reproducibility, so it is tested like one.

`scripts/eval_baseline.py` freezes the conditions — commit, corpus checksum, provider, retrieval
settings — and reports what it measured *and what it did not*. These tests exist so that:

* the pinned settings cannot silently drift into "whatever is configured here";
* a metric that regresses is caught in CI rather than noticed in a release note;
* the file of unmeasured metrics cannot be quietly emptied to make the report look complete.

The last one matters most. A benchmark that reports only what it can compute reads as complete;
the honesty of this one is that it prints its own gaps.
"""

from __future__ import annotations

import importlib.util
import json
import pathlib
import sys

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "scripts" / "eval_baseline.py"


def _module():
    name = "eval_baseline"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


@pytest.fixture(scope="module")
def report():
    return _module().run()


class TestPinnedConditions:
    def test_the_baseline_cannot_reach_a_cloud_provider(self) -> None:
        """Two people comparing numbers must be comparing the same system."""
        settings = _module().BASELINE_SETTINGS
        assert settings["llm_provider"] == "mock"
        assert settings["critic_provider"] == "mock"
        assert settings["enable_cloud_fallback"] is False
        assert settings["dry_run_integrations"] is True

    def test_the_corpus_is_identified_by_content_not_by_path(self, report) -> None:
        digest = report["pinned"]["corpus_sha256"]
        assert len(digest) == 64
        assert report["pinned"]["corpus_chunks"] > 0


class TestMeasuredMetrics:
    def test_the_audit_finds_every_injected_defect(self, report) -> None:
        assert report["audit"]["recall"] == 1.0

    def test_the_clean_baseline_raises_nothing(self, report) -> None:
        """If it does, every other number in the report is fiction."""
        assert report["audit"]["clean_findings"] == 0

    def test_self_retrieval_finds_the_passage_it_was_asked_about(self, report) -> None:
        """A wiring check, not a relevance metric — but 0% would mean retrieval is broken."""
        assert report["retrieval"]["recall_at"]["5"] >= 0.90

    def test_no_citation_names_evidence_outside_the_corpus(self, report) -> None:
        """An invented citation is the one defect a reviewer cannot see for themselves."""
        assert report["generation"]["citation_validity"] == 1.0

    def test_two_identical_runs_produce_the_same_document(self, report) -> None:
        """Volatile fields are excluded: determinism is about content, not about the clock."""
        assert report["generation"]["deterministic"] is True


class TestReportedGaps:
    def test_the_unmeasured_list_is_not_empty(self, report) -> None:
        """A report that measures everything is claiming more than this one can."""
        gaps = report["not_measured"]
        assert len(gaps) >= 4
        for name in (
            "expert_labelled_retrieval_recall",
            "claim_verification_precision_recall",
            "cloud_judge_quality",
            "false_supported_rate",
        ):
            assert name in gaps, f"{name} disappeared from the report"

    def test_cost_is_unavailable_rather_than_zero(self, report) -> None:
        """`0.00` and `unknown` are different claims, and only one of them is true offline."""
        assert report["cost"]["usd_per_run"] is None
        assert report["cost"]["reason"]


class TestTheCommittedFileMatchesTheCode:
    def test_the_json_in_the_repository_is_current(self, report) -> None:
        committed = REPO_ROOT / "docs" / "eval-baseline.json"
        assert committed.is_file(), "run scripts/eval_baseline.py --json"
        stored = json.loads(committed.read_text())
        for key in ("audit", "retrieval", "generation", "not_measured"):
            assert key in stored
        assert stored["pinned"]["corpus_chunks"] == report["pinned"]["corpus_chunks"]


class TestClaimRecall:
    """Retrieval measured against labelled evidence, not against itself."""

    def test_the_fixture_is_present(self, report) -> None:
        claims = report["claim_retrieval"]
        assert claims["available"], claims.get("reason")

    def test_the_held_out_split_clearsthe_gate(self, report) -> None:
        """The specification's gate is recall@10 ≥ 90% on held-out documents."""
        held_out = report["claim_retrieval"]["splits"]["heldout"]
        assert held_out["recall_at"]["10"] >= 0.90, held_out

    def test_the_held_out_split_carries_real_weight(self, report) -> None:
        assert report["claim_retrieval"]["splits"]["heldout"]["claims_scored"] >= 30

    def test_the_fixture_is_reported_as_synthetic(self, report) -> None:
        provenance = report["claim_retrieval"]["provenance"]
        assert provenance["expert_reviewed"] is False


class TestTheMeasurementControlsItsOwnConditions:
    def test_the_pipeline_matches_the_pinned_settings(self) -> None:
        """`get_pipeline` is a process-wide singleton built on first use.

        Without `refresh=True` the baseline measured whatever instance an earlier test had built,
        while reporting its own settings — 85.3% inside the suite against 94.1% in isolation, from
        the same fixture and the same code.
        """
        module = _module()
        settings = module._settings()
        pipeline = module._pipeline(settings)
        assert pipeline.settings.retrieval_final_k == settings.retrieval_final_k
        assert pipeline.settings.embedding_provider == settings.embedding_provider
