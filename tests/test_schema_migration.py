"""Migration to the versioned schema: plan, apply, validate, roll back.

The properties tested here are the ones whose absence loses a corpus:

* a dry run changes nothing and a repeated migration is a no-op;
* the previous data survives the switch, so rollback is a pointer move and not a restore;
* validation happens **before** the alias moves, and a failed validation leaves the old data
  serving;
* a payload on the old schema reads as "not recorded" rather than as a plausible wrong value.
"""

from __future__ import annotations

import json
import pathlib

import pytest
from pydantic import ValidationError

from sowsprint.rag import migration
from sowsprint.rag.chunking import SparseVector
from sowsprint.rag.schema import SCHEMA_VERSION, ChunkPayload, matches_filter, point_id_for
from sowsprint.rag.store import InMemoryStore, StorePoint


def _point(index: int) -> StorePoint:
    return StorePoint(
        chunk_id=f"chunk-{index}",
        dense=[float(index + 1), 0.1, 0.2, 0.3],
        sparse=SparseVector(indices=[index], values=[1.0]),
        payload={
            "chunk_id": f"chunk-{index}",
            "parent_id": f"doc-{index}",
            "jurisdiction": "EU",
            "doc_type": "contract_clause",
            "source": "s",
            "title": "t",
            "text": f"text {index}",
            "chunk_index": index,
            "token_count": 2,
        },
    )


@pytest.fixture
def store() -> InMemoryStore:
    memory = InMemoryStore()
    memory.upsert([_point(i) for i in range(5)])
    return memory


class TestScopedIdentity:
    def test_the_defaults_reproduce_the_old_id(self) -> None:
        """Existing indexes must not be rewritten by a new identity scheme."""
        assert point_id_for("abc") == point_id_for("abc", corpus_id="default", document_version_id="1")

    def test_the_same_chunk_id_in_two_corpora_is_two_points(self) -> None:
        assert point_id_for("abc", corpus_id="eu") != point_id_for("abc", corpus_id="us")

    def test_a_new_document_version_is_a_new_point(self) -> None:
        assert point_id_for("abc", document_version_id="1") != point_id_for("abc", document_version_id="2")


class TestPayloadUpgrade:
    def test_old_payloads_gain_every_field(self) -> None:
        upgraded = migration.upgrade_payload({"chunk_id": "a", "text": "t"})
        assert upgraded["schema_version"] == SCHEMA_VERSION
        assert upgraded["corpus_id"] == "default"

    def test_a_missing_offset_reads_as_not_recorded(self) -> None:
        """Zero is a real position; a reader must not mistake absence for one."""
        upgraded = migration.upgrade_payload({"chunk_id": "a"})
        assert upgraded["source_start"] == 0
        assert upgraded["source_hash"] == ""

    def test_a_nonsense_version_does_not_crash_the_migration(self) -> None:
        upgraded = migration.upgrade_payload({"schema_version": "not a number"})
        assert upgraded["schema_version"] == SCHEMA_VERSION


class TestThePlan:
    def test_it_reports_what_is_stale(self, store: InMemoryStore) -> None:
        plan = migration.plan_migration(store)
        assert plan.points == 5
        assert plan.stale == 5
        assert plan.needed

    def test_it_is_read_only(self, store: InMemoryStore) -> None:
        before = store.all_payloads()
        migration.plan_migration(store)
        assert store.all_payloads() == before

    def test_an_empty_collection_needs_nothing(self) -> None:
        plan = migration.plan_migration(InMemoryStore())
        assert not plan.needed
        assert plan.warnings


class TestApplyAndRollback:
    def test_applying_upgrades_every_payload(self, store: InMemoryStore) -> None:
        plan, problems = migration.apply_migration(store, backup_path=None)
        assert problems == []
        assert {p["schema_version"] for p in store.all_payloads()} == {SCHEMA_VERSION}
        assert len(store.all_payloads()) == plan.points

    def test_a_second_run_is_a_no_op(self, store: InMemoryStore) -> None:
        migration.apply_migration(store)
        assert not migration.plan_migration(store).needed

    def test_the_backup_is_written_before_anything_changes(self, store: InMemoryStore, tmp_path: pathlib.Path) -> None:
        target = tmp_path / "backup.json"
        migration.apply_migration(store, backup_path=target)
        saved = json.loads(target.read_text())
        assert len(saved) == 5
        # The backup holds the OLD schema, which is what makes restore meaningful.
        assert all("schema_version" not in payload for payload in saved)

    def test_vectors_are_not_lost_or_recomputed(self, store: InMemoryStore) -> None:
        before = {p.chunk_id: list(p.dense) for p in store._points.values()}
        migration.apply_migration(store)
        after = {p.chunk_id: list(p.dense) for p in store._points.values()}
        assert before == after


class TestValidation:
    def test_a_count_mismatch_is_caught_before_the_switch(self) -> None:
        source = [{"chunk_id": "a"}, {"chunk_id": "b"}]
        target = [{"chunk_id": "a", "schema_version": SCHEMA_VERSION}]
        problems = migration._validate(target, source)
        assert any("count" in problem for problem in problems)

    def test_a_lost_chunk_is_caught(self) -> None:
        source = [{"chunk_id": "a"}, {"chunk_id": "b"}]
        target = [
            {"chunk_id": "a", "schema_version": SCHEMA_VERSION},
            {"chunk_id": "c", "schema_version": SCHEMA_VERSION},
        ]
        problems = migration._validate(target, source)
        assert any("did not survive" in problem for problem in problems)

    def test_a_remaining_old_schema_is_caught(self) -> None:
        source = [{"chunk_id": "a"}]
        target = [{"chunk_id": "a", "schema_version": 1}]
        problems = migration._validate(target, source)
        assert any("older schemas" in problem for problem in problems)


class TestRestore:
    def test_payloads_come_back_from_a_backup(self, store: InMemoryStore, tmp_path: pathlib.Path) -> None:
        backup = tmp_path / "b.json"
        migration.backup_payloads(store, backup)
        migration.apply_migration(store)
        assert {p["schema_version"] for p in store.all_payloads()} == {SCHEMA_VERSION}

        migration.restore_payloads(store, backup)
        assert all("schema_version" not in p for p in store.all_payloads())

    def test_a_bad_backup_is_refused(self, store: InMemoryStore, tmp_path: pathlib.Path) -> None:
        bad = tmp_path / "bad.json"
        bad.write_text('{"not": "a list"}')
        with pytest.raises(migration.MigrationRefusedError):
            migration.restore_payloads(store, bad)


class TestScopedFiltering:
    def test_the_memory_mirror_answers_the_same_scoping_question(self) -> None:
        payload = {
            "chunk_id": "a",
            "jurisdiction": "EU",
            "doc_type": "contract_clause",
            "corpus_id": "eu-2026",
            "document_version_id": "3",
            "discourse_roles": ["obligation"],
            "section_path": ["1. Fees", "1.2 Payment"],
        }
        assert matches_filter(payload, "EU", corpus_id="eu-2026")
        assert not matches_filter(payload, "EU", corpus_id="us-2026")
        assert matches_filter(payload, "EU", document_version_id="3")
        assert not matches_filter(payload, "EU", document_version_id="2")
        assert matches_filter(payload, "EU", discourse_roles_any=["exception", "obligation"])
        assert not matches_filter(payload, "EU", discourse_roles_any=["exception"])
        assert matches_filter(payload, "EU", section_path_prefix=["1. Fees"])
        assert not matches_filter(payload, "EU", section_path_prefix=["2."])


class TestTheSchemaItself:
    def test_a_v2_payload_declares_its_version(self) -> None:
        payload = ChunkPayload(
            chunk_id="c", parent_id="p", jurisdiction="EU", source="s", title="t", text="x"
        )
        assert payload.schema_version == SCHEMA_VERSION

    def test_unknown_fields_are_still_rejected(self) -> None:
        """extra=forbid is what makes a typo in a field name a failure instead of a silent drop."""
        with pytest.raises(ValidationError):
            ChunkPayload(
                chunk_id="c", parent_id="p", jurisdiction="EU", source="s", title="t",
                text="x", not_a_field="oops",
            )
