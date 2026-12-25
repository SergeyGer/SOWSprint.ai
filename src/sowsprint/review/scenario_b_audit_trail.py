"""Immutable file-based audit-trail store for the Scenario B controlled-live run.

Phase 5.12D fixes a concrete history defect from Phase 5.11: the audit-1 input artifact
path was superseded while preparing the audit-2 input, so the exact audit-1 document was
no longer retrievable even though its hashes and raw response remained in the result.

Every write here creates a **new, never-reused record directory**. A record keeps the
actual inputs, the actual Critic request, the raw response, the parsed response, the
calibration record, deterministic checks, the final verdict, and a provenance file with
SHA-256 hashes for every artifact. Updating or auditing a later revision can therefore
never overwrite an earlier audit's inputs.

This module is standard-library only. It never makes a network call, opens a database,
or writes outside the root directory supplied by the caller.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import re
import shutil
import tempfile
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

AUDIT_DIR = "audits"
PROVENANCE_FILE = "provenance.json"
_STORE_LOCK = ".audit-store.lock"

#: Every record carries these files. They are all hashed in ``provenance.json``.
RECORD_FILES: dict[str, str] = {
    "input_document": "input-document.json",
    "blueprint": "blueprint.json",
    "evidence_block": "evidence-block.txt",
    "template_rules": "template-rules.json",
    "critic_request": "critic-request.json",
    "raw_response": "raw-response.txt",
    "parsed_response": "parsed-response.json",
    "calibration": "calibration.json",
    "deterministic_checks": "deterministic-checks.json",
    "final_verdict": "final-verdict.json",
}

#: Files written by a pre-call input-freeze record. A freeze is deliberately not an audit
#: verdict; it exists so the exact request inputs are hashed and retained *before* a paid
#: model call, and the later audit record references it.
FREEZE_FILES: dict[str, str] = {
    key: RECORD_FILES[key]
    for key in (
        "input_document",
        "blueprint",
        "evidence_block",
        "template_rules",
        "critic_request",
    )
}


class AuditTrailError(RuntimeError):
    """Raised when an immutable audit record cannot be written or verified."""


def _sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _sha256_text(text: str) -> str:
    return _sha256_bytes(text.encode("utf-8"))


def _json_text(payload: Any) -> str:
    return json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True, default=str) + "\n"


def _json_bytes(payload: Any) -> bytes:
    return _json_text(payload).encode("utf-8")


def _safe_slug(value: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", str(value or "audit")).strip("-.")
    return (slug or "audit")[:64]


def _audits_dir(root: str | Path) -> Path:
    return Path(root) / AUDIT_DIR


@contextlib.contextmanager
def _store_lock(root: Path) -> Iterator[None]:
    """Serialise sequence allocation and final directory rename when the OS supports it."""
    root.mkdir(parents=True, exist_ok=True)
    lock_path = root / _STORE_LOCK
    try:
        import fcntl
    except ImportError:  # pragma: no cover - Windows fallback
        yield
        return
    with lock_path.open("a+", encoding="utf-8") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def _next_sequence(audits: Path) -> int:
    sequences: list[int] = []
    if audits.is_dir():
        for child in audits.iterdir():
            if child.is_dir() and re.match(r"^\d{4}-", child.name):
                sequences.append(int(child.name[:4]))
    return max(sequences, default=0) + 1


def _write_files(directory: Path, blobs: dict[str, bytes]) -> dict[str, str]:
    hashes: dict[str, str] = {}
    for filename, payload in blobs.items():
        path = directory / filename
        path.write_bytes(payload)
        hashes[filename] = _sha256_bytes(payload)
    return hashes


def write_audit_record(
    root: str | Path,
    *,
    audit_id: str,
    run_id: str,
    revision_number: int,
    attempt: int,
    input_document: dict[str, Any],
    blueprint: dict[str, Any],
    evidence_block: str,
    template_rules: dict[str, Any],
    critic_request: Any,
    raw_response_text: str,
    parsed_response: dict[str, Any],
    calibration: dict[str, Any],
    deterministic_checks: list[dict[str, Any]] | dict[str, Any],
    final_verdict: dict[str, Any],
    snapshot_digest: str,
    identifiers: dict[str, Any],
    cost: dict[str, Any],
    provenance: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Write one immutable audit record and return its provenance metadata.

    The record directory is allocated under an exclusive store lock and is created with a
    temporary directory followed by a rename, so a failed write does not leave a
    half-written record at its final sequence number. Existing record directories are
    never reused or overwritten.
    """
    root_path = Path(root)
    audits = _audits_dir(root_path)
    blobs: dict[str, bytes] = {
        RECORD_FILES["input_document"]: _json_bytes(input_document),
        RECORD_FILES["blueprint"]: _json_bytes(blueprint),
        RECORD_FILES["evidence_block"]: str(evidence_block).encode("utf-8"),
        RECORD_FILES["template_rules"]: _json_bytes(template_rules),
        RECORD_FILES["critic_request"]: _json_bytes(critic_request),
        RECORD_FILES["raw_response"]: str(raw_response_text).encode("utf-8"),
        RECORD_FILES["parsed_response"]: _json_bytes(parsed_response),
        RECORD_FILES["calibration"]: _json_bytes(calibration),
        RECORD_FILES["deterministic_checks"]: _json_bytes(deterministic_checks),
        RECORD_FILES["final_verdict"]: _json_bytes(final_verdict),
    }

    with _store_lock(root_path):
        audits.mkdir(parents=True, exist_ok=True)
        temporary = Path(tempfile.mkdtemp(prefix=".tmp-audit-", dir=audits))
        try:
            file_hashes = _write_files(temporary, blobs)
            sequence = _next_sequence(audits)
            entry_id = f"{sequence:04d}-{_safe_slug(audit_id)}"
            destination = audits / entry_id
            while destination.exists():
                sequence += 1
                entry_id = f"{sequence:04d}-{_safe_slug(audit_id)}"
                destination = audits / entry_id
            record_provenance: dict[str, Any] = {
                "audit_entry_id": entry_id,
                "sequence": sequence,
                "audit_id": str(audit_id),
                "run_id": str(run_id),
                "revision_number": int(revision_number),
                "attempt": int(attempt),
                "snapshot_digest": str(snapshot_digest),
                "created_at_utc": datetime.now(UTC).isoformat(),
                "input_document_sha256": file_hashes[RECORD_FILES["input_document"]],
                "blueprint_sha256": file_hashes[RECORD_FILES["blueprint"]],
                "evidence_block_sha256": file_hashes[RECORD_FILES["evidence_block"]],
                "critic_request_sha256": file_hashes[RECORD_FILES["critic_request"]],
                "raw_response_sha256": file_hashes[RECORD_FILES["raw_response"]],
                "parsed_response_sha256": file_hashes[RECORD_FILES["parsed_response"]],
                "calibration_sha256": file_hashes[RECORD_FILES["calibration"]],
                "deterministic_checks_sha256": file_hashes[
                    RECORD_FILES["deterministic_checks"]
                ],
                "final_verdict_sha256": file_hashes[RECORD_FILES["final_verdict"]],
                "files": file_hashes,
                "identifiers": identifiers,
                "cost": cost,
                "provenance": provenance or {},
                "immutable": True,
            }
            provenance_blob = _json_bytes(record_provenance)
            (temporary / PROVENANCE_FILE).write_bytes(provenance_blob)
            temporary.rename(destination)
        except Exception:
            shutil.rmtree(temporary, ignore_errors=True)
            raise

    record_provenance["path"] = str(destination / PROVENANCE_FILE)
    record_provenance["directory"] = str(destination)
    return record_provenance


def write_input_freeze_record(
    root: str | Path,
    *,
    audit_id: str,
    run_id: str,
    revision_number: int,
    attempt: int,
    input_document: dict[str, Any],
    blueprint: dict[str, Any],
    evidence_block: str,
    template_rules: dict[str, Any],
    critic_request: Any,
    snapshot_digest: str,
    identifiers: dict[str, Any],
    cost_guard: dict[str, Any],
    extra_files: dict[str, bytes] | None = None,
    provenance: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Persist the exact inputs of a *future* paid audit call before that call is made.

    This is an immutable, separately sequenced row in the same store as the audit records.
    It contains no response, calibration or verdict and is explicitly marked
    ``record_type=input_freeze``. The audit record written after the call keeps its own
    row and must reference this freeze. Later writes never alter this freeze.
    """
    root_path = Path(root)
    audits = _audits_dir(root_path)
    blobs: dict[str, bytes] = {
        FREEZE_FILES["input_document"]: _json_bytes(input_document),
        FREEZE_FILES["blueprint"]: _json_bytes(blueprint),
        FREEZE_FILES["evidence_block"]: str(evidence_block).encode("utf-8"),
        FREEZE_FILES["template_rules"]: _json_bytes(template_rules),
        FREEZE_FILES["critic_request"]: _json_bytes(critic_request),
    }
    for filename, payload in (extra_files or {}).items():
        if not re.fullmatch(r"[A-Za-z0-9._-]+", filename) or filename in blobs:
            raise AuditTrailError(f"invalid or colliding extra freeze file name: {filename!r}")
        if not isinstance(payload, (bytes, bytearray)):
            raise AuditTrailError(f"extra freeze file {filename!r} must be bytes")
        blobs[filename] = bytes(payload)

    with _store_lock(root_path):
        audits.mkdir(parents=True, exist_ok=True)
        temporary = Path(tempfile.mkdtemp(prefix=".tmp-freeze-", dir=audits))
        try:
            file_hashes = _write_files(temporary, blobs)
            sequence = _next_sequence(audits)
            entry_id = f"{sequence:04d}-freeze-{_safe_slug(audit_id)}"
            destination = audits / entry_id
            while destination.exists():
                sequence += 1
                entry_id = f"{sequence:04d}-freeze-{_safe_slug(audit_id)}"
                destination = audits / entry_id
            record_provenance: dict[str, Any] = {
                "audit_entry_id": entry_id,
                "sequence": sequence,
                "record_type": "input_freeze",
                "audit_id": str(audit_id),
                "run_id": str(run_id),
                "revision_number": int(revision_number),
                "attempt": int(attempt),
                "snapshot_digest": str(snapshot_digest),
                "created_at_utc": datetime.now(UTC).isoformat(),
                "input_document_sha256": file_hashes[FREEZE_FILES["input_document"]],
                "blueprint_sha256": file_hashes[FREEZE_FILES["blueprint"]],
                "evidence_block_sha256": file_hashes[FREEZE_FILES["evidence_block"]],
                "critic_request_sha256": file_hashes[FREEZE_FILES["critic_request"]],
                "files": file_hashes,
                "identifiers": identifiers,
                "cost_guard": cost_guard,
                "provenance": provenance or {},
                "immutable": True,
            }
            (temporary / PROVENANCE_FILE).write_bytes(_json_bytes(record_provenance))
            temporary.rename(destination)
        except Exception:
            shutil.rmtree(temporary, ignore_errors=True)
            raise

    record_provenance["path"] = str(destination / PROVENANCE_FILE)
    record_provenance["directory"] = str(destination)
    return record_provenance


def list_audit_records(root: str | Path) -> list[dict[str, Any]]:
    """Return provenance metadata for every record, ordered by sequence."""
    audits = _audits_dir(root)
    if not audits.is_dir():
        return []
    records: list[dict[str, Any]] = []
    for child in sorted(audits.iterdir(), key=lambda path: path.name):
        if not child.is_dir() or not re.match(r"^\d{4}-", child.name):
            continue
        provenance_path = child / PROVENANCE_FILE
        if not provenance_path.is_file():
            raise AuditTrailError(f"audit record {child.name} has no {PROVENANCE_FILE}")
        record = json.loads(provenance_path.read_text(encoding="utf-8"))
        record["path"] = str(provenance_path)
        record["directory"] = str(child)
        records.append(record)
    return records


def load_audit_record(root: str | Path, entry_id: str) -> dict[str, Any]:
    """Load one record's metadata and verify that its stored input still has its hash."""
    directory = _audits_dir(root) / entry_id
    provenance_path = directory / PROVENANCE_FILE
    if not provenance_path.is_file():
        raise AuditTrailError(f"audit record {entry_id!r} does not exist")
    record = json.loads(provenance_path.read_text(encoding="utf-8"))
    record["path"] = str(provenance_path)
    record["directory"] = str(directory)
    input_path = directory / RECORD_FILES["input_document"]
    if not input_path.is_file():
        raise AuditTrailError(f"audit record {entry_id!r} is missing its input document")
    actual = _sha256_bytes(input_path.read_bytes())
    if actual != record.get("input_document_sha256"):
        raise AuditTrailError(
            f"audit record {entry_id!r} input document hash does not match its provenance"
        )
    return record


def verify_audit_store(root: str | Path) -> dict[str, Any]:
    """Recompute every stored file hash; report missing or modified artifacts."""
    errors: list[str] = []
    checked_files = 0
    records: list[dict[str, Any]] = []
    try:
        records = list_audit_records(root)
    except Exception as exc:
        return {
            "ok": False,
            "errors": [f"could not enumerate audit records: {type(exc).__name__}: {exc}"],
            "records": 0,
            "checked_files": 0,
        }
    for record in records:
        entry_id = str(record.get("audit_entry_id") or "")
        directory = Path(str(record.get("directory") or ""))
        files = record.get("files") or {}
        for filename, expected in files.items():
            checked_files += 1
            path = directory / filename
            if not path.is_file():
                errors.append(f"{entry_id}: missing artifact {filename}")
                continue
            actual = _sha256_bytes(path.read_bytes())
            if actual != expected:
                errors.append(
                    f"{entry_id}: artifact {filename} hash changed "
                    f"({expected[:12]}… -> {actual[:12]}…)"
                )
    return {
        "ok": not errors,
        "errors": errors,
        "records": len(records),
        "checked_files": checked_files,
        "audit_entry_ids": [str(record.get("audit_entry_id") or "") for record in records],
    }


def artifact_path(root: str | Path, entry_id: str, key: str) -> Path:
    """Return the path of one named artifact in a record (key from :data:`RECORD_FILES`)."""
    if key not in RECORD_FILES:
        raise KeyError(f"unknown audit artifact key {key!r}")
    return _audits_dir(root) / entry_id / RECORD_FILES[key]


def sha256_text(text: str) -> str:
    """Small helper used by callers and tests to compare recorded input hashes."""
    return _sha256_text(text)
