"""Backup manifests, verification and retention.

The two properties that matter more than the code:

* **a backup is verified by restoring it, not by existing.** A truncated dump opens without error and
  restores to a database missing its last pages; only the hash and size catch that;
* **retention is per kind.** Pruning the database on the artefact schedule destroys the only evidence
  that a contract was approved.
"""

from __future__ import annotations

import json
import pathlib
import time

import pytest

from sowsprint.backup import (
    COMPONENTS,
    RETENTION_DAYS,
    BackupManifest,
    Component,
    ComponentRecord,
    Policy,
    prune,
    read_manifest,
    verify_backup,
    write_manifest,
)


def _write_component(directory: pathlib.Path, component: Component, payload: bytes) -> ComponentRecord:
    path = directory / f"{component.value}.bin"
    path.write_bytes(payload)
    import hashlib

    return ComponentRecord(
        component=component,
        path=path.name,
        size_bytes=len(payload),
        sha256=hashlib.sha256(payload).hexdigest(),
    )


def _complete_backup(directory: pathlib.Path) -> BackupManifest:
    manifest = BackupManifest(created_at="2026-12-10T00:00:00Z")
    for component in COMPONENTS:
        manifest.components.append(_write_component(directory, component, b"payload-" + component.value.encode()))
    write_manifest(directory, manifest)
    return manifest


class TestRetentionIsPerKind:
    def test_the_database_is_never_pruned(self) -> None:
        """It holds the only evidence that a contract was approved."""
        assert Policy().keep_days(Component.DATABASE) is None
        assert not Policy().prunable(Component.DATABASE, 3650)

    def test_vectors_expire_before_artefacts(self) -> None:
        """Vectors are rebuildable from the corpus; deliverables may be needed in a dispute."""
        assert RETENTION_DAYS[Component.VECTORS] < RETENTION_DAYS[Component.ARTEFACTS]

    def test_source_blobs_outlive_artefacts(self) -> None:
        assert RETENTION_DAYS[Component.SOURCE_BLOBS] > RETENTION_DAYS[Component.ARTEFACTS]

    def test_a_component_within_its_window_is_kept(self) -> None:
        assert not Policy().prunable(Component.ARTEFACTS, 10)

    def test_the_policy_describes_itself(self) -> None:
        from sowsprint.backup import describe_policy

        rendered = describe_policy()
        assert "database" in rendered
        assert "decommissioning" in rendered


class TestManifest:
    def test_a_complete_backup_knows_it_is_complete(self, tmp_path: pathlib.Path) -> None:
        manifest = _complete_backup(tmp_path)
        assert manifest.complete
        assert manifest.missing() == []

    def test_a_missing_component_is_named(self, tmp_path: pathlib.Path) -> None:
        manifest = BackupManifest()
        manifest.components.append(_write_component(tmp_path, Component.DATABASE, b"x"))
        write_manifest(tmp_path, manifest)
        assert not manifest.complete
        assert Component.ARTEFACTS in manifest.missing()

    def test_it_round_trips_through_json(self, tmp_path: pathlib.Path) -> None:
        _complete_backup(tmp_path)
        restored = read_manifest(tmp_path)
        assert restored.complete
        assert {record.component for record in restored.components} == set(COMPONENTS)

    def test_a_directory_without_a_manifest_is_not_a_backup(self, tmp_path: pathlib.Path) -> None:
        with pytest.raises(FileNotFoundError, match="not a backup"):
            read_manifest(tmp_path)


class TestVerification:
    def test_a_faithful_backup_verifies(self, tmp_path: pathlib.Path) -> None:
        _complete_backup(tmp_path)
        assert verify_backup(tmp_path) == []

    def test_a_truncated_file_is_caught(self, tmp_path: pathlib.Path) -> None:
        """A truncated dump opens without error and restores to a database missing its last pages."""
        _complete_backup(tmp_path)
        (tmp_path / "database.bin").write_bytes(b"pay")
        problems = verify_backup(tmp_path)
        assert any("bytes" in problem for problem in problems)

    def test_a_corrupted_file_with_the_same_size_is_caught(self, tmp_path: pathlib.Path) -> None:
        """Size alone is not enough; the hash is what makes the check mean something."""
        _complete_backup(tmp_path)
        original = (tmp_path / "database.bin").read_bytes()
        (tmp_path / "database.bin").write_bytes(b"X" + original[1:])
        problems = verify_backup(tmp_path)
        assert any("hash" in problem for problem in problems)

    def test_a_missing_file_is_caught(self, tmp_path: pathlib.Path) -> None:
        _complete_backup(tmp_path)
        (tmp_path / "vectors.bin").unlink()
        assert any("not present" in problem for problem in verify_backup(tmp_path))

    def test_an_unreadable_manifest_is_reported_not_raised(self, tmp_path: pathlib.Path) -> None:
        (tmp_path / "manifest.json").write_text("{not json")
        problems = verify_backup(tmp_path)
        assert problems and "unreadable" in problems[0]


class TestPruning:
    def test_old_backups_are_removed(self, tmp_path: pathlib.Path) -> None:
        import os

        old = tmp_path / "backup-old"
        old.mkdir()
        ancient = time.time() - 400 * 86400
        os.utime(old, (ancient, ancient))

        removed = prune(tmp_path, now=time.time())
        assert removed == ["backup-old"]
        assert not old.exists()

    def test_recent_backups_are_kept(self, tmp_path: pathlib.Path) -> None:
        recent = tmp_path / "backup-recent"
        recent.mkdir()
        assert prune(tmp_path, now=time.time()) == []
        assert recent.exists()

    def test_a_published_run_is_protected(self, tmp_path: pathlib.Path) -> None:
        """It is the record of what a customer's workspace received."""
        import os

        published = tmp_path / "backup-published"
        published.mkdir()
        ancient = time.time() - 400 * 86400
        os.utime(published, (ancient, ancient))

        removed = prune(tmp_path, now=time.time(), keep_published={"backup-published"})
        assert removed == []
        assert published.exists()

    def test_protection_can_be_turned_off(self, tmp_path: pathlib.Path) -> None:
        import os

        published = tmp_path / "backup-published"
        published.mkdir()
        ancient = time.time() - 400 * 86400
        os.utime(published, (ancient, ancient))

        removed = prune(tmp_path, policy=Policy(protect_published=False), now=time.time())
        assert removed == ["backup-published"]

    def test_manifest_json_is_human_readable(self, tmp_path: pathlib.Path) -> None:
        """A restore is often done by a person under pressure."""
        _complete_backup(tmp_path)
        payload = json.loads((tmp_path / "manifest.json").read_text())
        assert payload["complete"] is True
        assert len(payload["components"]) == len(COMPONENTS)
