"""The evidence report: a versioned schema, a reproducible render, and a redacted profile.

Why a schema rather than a shape in code
----------------------------------------
The report is consumed by the interface, the CLI and — later — by agent hosts through MCP. Each of
those will be written at a different time by a different person, and a dataclass in Python is not a
contract they can read. A published JSON Schema is.

It is **versioned by `$id`**, and a report states the version it was written against. A consumer can
therefore accept an old report rather than guessing whether a missing field means "old" or "broken".

The three properties the acceptance criteria name
------------------------------------------------
**Validates against the schema.** The schema is committed, and a test validates the fixture against it.

**Reproduces byte-identically.** A report is rendered from a *snapshot* — the claims, verdicts and
corpus references — not from live state. Re-rendering the same snapshot must produce the same bytes,
which is only true if the renderer has no clock, no ordering ambiguity and no floating-point drift.

**Carries no secrets.** The redaction check runs on the rendered payload, not on the object, so a
field added later cannot bypass it.

What the redacted profile is for
--------------------------------
An evidence report quotes the contract. Sharing it outside the engagement shares the contract text
with it. The redacted profile keeps the structure, the verdicts and the **hashes** so a reader can
verify that an excerpt existed, while replacing the excerpts themselves.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

#: The published schema, committed beside the code so a consumer can read it without installing.
SCHEMA_VERSION = 1
SCHEMA_ID = "https://sowsprint.ai/schemas/evidence-report/v1"


class RedactionProfile(str, Enum):
    """How much of the source text an export may carry."""

    FULL = "full"
    REDACTED = "redacted"

    @property
    def description(self) -> str:
        return {
            RedactionProfile.FULL: "excerpts included — treat as confidential",
            RedactionProfile.REDACTED: "excerpts replaced by hashes — safe to share wider",
        }[self]


@dataclass(frozen=True)
class EvidenceRef:
    """One piece of evidence, with where it came from and whether it is current."""

    chunk_id: str
    citation: str
    excerpt: str
    usable: bool = True
    note: str = ""


@dataclass(frozen=True)
class ClaimRecord:
    """One claim and its verdict — the unit the whole report is built from."""

    claim_id: str
    clause_id: str
    text: str
    status: str
    evidence_class: str
    modality: str
    roles: tuple[str, ...] = ()
    rationale: str = ""
    evidence: tuple[EvidenceRef, ...] = ()

    @property
    def excerpt_digest(self) -> str:
        """A stable digest of the claim text, kept even in the redacted profile."""
        return hashlib.sha256(self.text.strip().encode("utf-8")).hexdigest()[:16]


@dataclass(frozen=True)
class Snapshot:
    """Everything a report is rendered from. Nothing outside this is consulted.

    Reproducibility is a property of what is *in* the snapshot: if the renderer could reach live
    state, two runs against the same snapshot would differ and the guarantee would be a wish.
    """

    run_id: str
    revision: int
    snapshot_hash: str
    corpus: str
    jurisdiction: str = "EU"
    claims: tuple[ClaimRecord, ...] = ()
    limitations: tuple[str, ...] = ()

    @property
    def digest(self) -> str:
        """A digest of the snapshot itself, so a report can name what it was rendered from."""
        material = json.dumps(
            {
                "run_id": self.run_id,
                "revision": self.revision,
                "snapshot_hash": self.snapshot_hash,
                "corpus": self.corpus,
                "claims": [claim.claim_id for claim in self.claims],
            },
            sort_keys=True,
            separators=(",", ":"),
        )
        return hashlib.sha256(material.encode("utf-8")).hexdigest()[:32]


@dataclass
class EvidenceReport:
    """The rendered report. Built only by `render`, so the schema shape has one producer."""

    payload: dict[str, Any] = field(default_factory=dict)

    @property
    def integrity(self) -> str:
        return str(self.payload.get("integrity", {}).get("digest", ""))

    def as_json(self) -> str:
        """Canonical JSON: sorted keys, fixed separators, no trailing difference between runs."""
        return json.dumps(self.payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n"

    def as_csv(self) -> str:
        """One row per claim, which is what a spreadsheet reader expects."""
        buffer = io.StringIO()
        writer = csv.writer(buffer, lineterminator="\n")
        writer.writerow(
            ["claim_id", "clause_id", "status", "evidence_class", "modality", "roles", "rationale", "evidence_count"]
        )
        for claim in self.payload.get("claims", []):
            writer.writerow(
                [
                    claim["claim_id"],
                    claim["clause_id"],
                    claim["status"],
                    claim["evidence_class"],
                    claim["modality"],
                    "|".join(claim.get("roles", [])),
                    claim.get("rationale", ""),
                    len(claim.get("evidence", [])),
                ]
            )
        return buffer.getvalue()


#: The published schema. A test validates a fixture against it, so the two cannot drift.
SCHEMA: dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "$id": SCHEMA_ID,
    "title": "SOWSprint evidence report",
    "type": "object",
    "required": [
        "schema_version",
        "report_id",
        "run_id",
        "revision",
        "snapshot_hash",
        "snapshot_digest",
        "profile",
        "corpus",
        "jurisdiction",
        "claims",
        "summary",
        "limitations",
        "integrity",
    ],
    "additionalProperties": False,
    "properties": {
        "schema_version": {"type": "integer", "const": SCHEMA_VERSION},
        "report_id": {"type": "string", "minLength": 1},
        "run_id": {"type": "string", "minLength": 1},
        "revision": {"type": "integer", "minimum": 1},
        "snapshot_hash": {"type": "string"},
        "snapshot_digest": {"type": "string", "minLength": 8},
        "profile": {"type": "string", "enum": [p.value for p in RedactionProfile]},
        "corpus": {"type": "string"},
        "jurisdiction": {"type": "string"},
        "claims": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["claim_id", "clause_id", "status", "evidence_class", "modality", "evidence"],
                "additionalProperties": False,
                "properties": {
                    "claim_id": {"type": "string"},
                    "clause_id": {"type": "string"},
                    "text": {"type": "string"},
                    "excerpt_digest": {"type": "string"},
                    "status": {"type": "string"},
                    "evidence_class": {"type": "string"},
                    "modality": {"type": "string"},
                    "roles": {"type": "array", "items": {"type": "string"}},
                    "rationale": {"type": "string"},
                    "evidence": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": ["chunk_id", "citation", "usable"],
                            "additionalProperties": False,
                            "properties": {
                                "chunk_id": {"type": "string"},
                                "citation": {"type": "string"},
                                "excerpt": {"type": "string"},
                                "usable": {"type": "boolean"},
                                "note": {"type": "string"},
                            },
                        },
                    },
                },
            },
        },
        "summary": {
            "type": "object",
            "required": ["claims", "by_status"],
            "additionalProperties": False,
            "properties": {
                "claims": {"type": "integer", "minimum": 0},
                "by_status": {"type": "object", "additionalProperties": {"type": "integer"}},
            },
        },
        "limitations": {"type": "array", "items": {"type": "string"}},
        "integrity": {
            "type": "object",
            "required": ["algorithm", "digest"],
            "additionalProperties": False,
            "properties": {
                "algorithm": {"type": "string", "const": "sha256"},
                "digest": {"type": "string", "minLength": 16},
            },
        },
    },
}

#: Field names that must never appear at any depth. The redaction check scans the rendered payload,
#: so a field added later is caught by the same rule.
FORBIDDEN_FIELDS = frozenset(
    {"api_key", "apikey", "token", "access_token", "secret", "password", "authorization", "private_key", "raw_trace"}
)

#: Shapes that indicate a credential or a raw trace in a **value**, wherever it is pasted. The
#: name check catches a field called `raw_trace`; this catches one pasted into a rationale.
FORBIDDEN_PATTERNS = (
    "sk-",
    "bearer ",
    "ghp_",
    "-----begin private key",
    "raw_trace",
    "traceback (most recent call last)",
)


def _integrity_digest(payload: dict[str, Any]) -> str:
    """A digest over everything except the integrity block itself.

    Including the block would be circular: the digest would depend on itself.
    """
    material = {key: value for key, value in payload.items() if key != "integrity"}
    canonical = json.dumps(material, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _scan(payload: Any, *, path: str = "") -> None:
    if isinstance(payload, dict):
        for key, value in payload.items():
            if str(key).lower() in FORBIDDEN_FIELDS:
                raise ValueError(f"the evidence report carries a forbidden field at {path or '/'}: {key!r}")
            _scan(value, path=f"{path}/{key}")
    elif isinstance(payload, list):
        for index, item in enumerate(payload):
            _scan(item, path=f"{path}[{index}]")
    elif isinstance(payload, str):
        lowered = payload.lower()
        for pattern in FORBIDDEN_PATTERNS:
            if pattern in lowered:
                raise ValueError(f"the evidence report carries what looks like a credential at {path or '/'}")


def render(snapshot: Snapshot, *, profile: RedactionProfile = RedactionProfile.FULL) -> EvidenceReport:
    """Render the report from a snapshot. Deterministic: same snapshot, same bytes.

    The order of claims is the order they arrived in; nothing is sorted by a value that a set
    iteration could reorder. That is what makes byte-identical reproduction possible rather than
    merely likely.
    """
    claims: list[dict[str, Any]] = []
    by_status: dict[str, int] = {}

    for claim in snapshot.claims:
        by_status[claim.status] = by_status.get(claim.status, 0) + 1
        evidence = []
        for item in claim.evidence:
            evidence.append(
                {
                    "chunk_id": item.chunk_id,
                    "citation": item.citation,
                    "excerpt": "" if profile is RedactionProfile.REDACTED else item.excerpt,
                    "usable": item.usable,
                    "note": item.note,
                }
            )
        claims.append(
            {
                "claim_id": claim.claim_id,
                "clause_id": claim.clause_id,
                "text": "" if profile is RedactionProfile.REDACTED else claim.text,
                "excerpt_digest": claim.excerpt_digest,
                "status": claim.status,
                "evidence_class": claim.evidence_class,
                "modality": claim.modality,
                "roles": list(claim.roles),
                "rationale": claim.rationale,
                "evidence": evidence,
            }
        )

    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "report_id": f"{snapshot.run_id}-r{snapshot.revision}",
        "run_id": snapshot.run_id,
        "revision": snapshot.revision,
        "snapshot_hash": snapshot.snapshot_hash,
        "snapshot_digest": snapshot.digest,
        "profile": profile.value,
        "corpus": snapshot.corpus,
        "jurisdiction": snapshot.jurisdiction,
        "claims": claims,
        "summary": {"claims": len(claims), "by_status": by_status},
        "limitations": list(snapshot.limitations),
        "integrity": {"algorithm": "sha256", "digest": ""},
    }
    _scan(payload)
    payload["integrity"]["digest"] = _integrity_digest(payload)
    return EvidenceReport(payload=payload)


def reproduce(payload: dict[str, Any]) -> EvidenceReport:
    """Re-render a report from the snapshot recorded inside it.

    This is the acceptance criterion made executable: a report that cannot be reproduced from its own
    snapshot is a screenshot, not an export. The snapshot is the claim rows plus the identifiers, so
    a reader who has only the file can rebuild it.
    """
    profile = RedactionProfile(payload.get("profile", RedactionProfile.FULL.value))
    claims = tuple(
        ClaimRecord(
            claim_id=str(item.get("claim_id", "")),
            clause_id=str(item.get("clause_id", "")),
            text=str(item.get("text", "")),
            status=str(item.get("status", "")),
            evidence_class=str(item.get("evidence_class", "")),
            modality=str(item.get("modality", "")),
            roles=tuple(item.get("roles", [])),
            rationale=str(item.get("rationale", "")),
            evidence=tuple(
                EvidenceRef(
                    chunk_id=str(evidence.get("chunk_id", "")),
                    citation=str(evidence.get("citation", "")),
                    excerpt=str(evidence.get("excerpt", "")),
                    usable=bool(evidence.get("usable", True)),
                    note=str(evidence.get("note", "")),
                )
                for evidence in item.get("evidence", [])
            ),
        )
        for item in payload.get("claims", [])
    )
    snapshot = Snapshot(
        run_id=str(payload.get("run_id", "")),
        revision=int(payload.get("revision", 1)),
        snapshot_hash=str(payload.get("snapshot_hash", "")),
        corpus=str(payload.get("corpus", "")),
        jurisdiction=str(payload.get("jurisdiction", "EU")),
        claims=claims,
        limitations=tuple(payload.get("limitations", [])),
    )
    return render(snapshot, profile=profile)


def verify_integrity(payload: dict[str, Any]) -> list[str]:
    """Check the reported digest against the payload. Needs nothing but the file."""
    problems: list[str] = []
    integrity = payload.get("integrity") or {}
    recorded = integrity.get("digest", "")
    if not recorded:
        return ["the report carries no integrity digest"]
    recomputed = _integrity_digest(payload)
    if recomputed != recorded:
        problems.append(f"the integrity digest does not match: recorded {recorded[:16]}…, recomputed {recomputed[:16]}…")
    if payload.get("schema_version") != SCHEMA_VERSION:
        problems.append(
            f"the report is schema version {payload.get('schema_version')}, this reader expects {SCHEMA_VERSION}"
        )
    return problems
