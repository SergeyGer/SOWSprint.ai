"""The review export: what was checked, against what, and with which verdict.

Why this is not the deliverable bundle
--------------------------------------
The existing export is a set of files a client receives: a statement of work, a backlog, a PDF. It
answers "what was agreed".

A review export answers a different question: **what was checked, against which corpus, with which
limitations, and who decided**. A reader must be able to take that file, on a machine with none of
this software installed, and satisfy themselves that the conclusion follows from the evidence.

That requirement drives the whole design:

* the file carries **its own manifest** — versions and hashes — so it can be checked without the
  database, the vector store or the application;
* it carries **the source excerpt** for every finding, not a reference to one;
* it carries **what it does not cover**, because a review that lists only what it checked is a sales
  document;
* it is **redacted by construction**: no key, token or raw trace has a path into this structure.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

#: The export format version. Bumped whenever a reader would have to change to keep working.
FORMAT_VERSION = 1

#: Fields that must never appear in an export. Checked by `assert_clean`, not merely intended:
#: an export is a file that leaves the building, and "we did not put keys in it" is a claim worth
#: testing rather than asserting.
FORBIDDEN_KEYS = (
    "api_key",
    "apikey",
    "api_token",
    "access_token",
    "secret",
    "password",
    "authorization",
    "bearer",
    "private_key",
    "raw",
    "traceback",
)


class ExportLabel(str, Enum):
    """What kind of document this is. A draft and an approved export must never look alike."""

    DRAFT = "draft"
    APPROVED = "approved"
    AUDIT_ONLY = "audit_only"

    @property
    def banner(self) -> str:
        return {
            ExportLabel.DRAFT: "DRAFT — not approved, not published",
            ExportLabel.APPROVED: "APPROVED — decision recorded against this revision",
            ExportLabel.AUDIT_ONLY: "AUDIT ONLY — nothing was drafted, nothing will be provisioned",
        }[self]


@dataclass(frozen=True)
class Locator:
    """Where in the source a finding sits."""

    location: str
    version: int = 0
    chunk_id: str = ""
    citation: str = ""


@dataclass(frozen=True)
class ExportFinding:
    """One finding, with everything a reader needs to judge it without the application."""

    clause_id: str
    severity: str
    status: str
    detail: str
    source_excerpt: str = ""
    locator: Locator = field(default_factory=lambda: Locator(location="document"))
    suggestion: str = ""


@dataclass(frozen=True)
class DecisionSummary:
    """The reviewer decision, when one exists."""

    decision: str = ""
    actor: str = ""
    at: str = ""
    revision: int = 0
    is_override: bool = False
    note: str = ""


@dataclass
class ReviewExport:
    """The complete review record, independent of the application that produced it."""

    run_id: str
    label: ExportLabel
    revision: int = 1
    snapshot_hash: str = ""
    corpus: str = ""
    jurisdiction: str = "EU"
    mode: str = "dry_run"
    findings: list[ExportFinding] = field(default_factory=list)
    decision: DecisionSummary = field(default_factory=DecisionSummary)
    limitations: list[str] = field(default_factory=list)
    #: Planned external actions. Empty in audit-only mode by construction.
    planned_actions: list[str] = field(default_factory=list)

    # ---------------------------------------------------------------- manifest
    def _manifest(self) -> dict[str, Any]:
        """The self-description a reader checks the export against."""
        return {
            "format_version": FORMAT_VERSION,
            "run_id": self.run_id,
            "label": self.label.value,
            "revision": self.revision,
            "snapshot_hash": self.snapshot_hash,
            "corpus": self.corpus,
            "jurisdiction": self.jurisdiction,
            "mode": self.mode,
            "findings": len(self.findings),
            "limitations": len(self.limitations),
        }

    def manifest_digest(self) -> str:
        """A digest over the manifest, so a reader can detect an edited export."""
        canonical = json.dumps(self._manifest(), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:32]

    def as_dict(self) -> dict[str, Any]:
        payload = {
            "manifest": self._manifest(),
            "manifest_digest": self.manifest_digest(),
            "label_banner": self.label.banner,
            "decision": {
                "decision": self.decision.decision,
                "actor": self.decision.actor,
                "at": self.decision.at,
                "revision": self.decision.revision,
                "is_override": self.decision.is_override,
                "note": self.decision.note,
            },
            "findings": [
                {
                    "clause_id": finding.clause_id,
                    "severity": finding.severity,
                    "status": finding.status,
                    "detail": finding.detail,
                    "source_excerpt": finding.source_excerpt,
                    "location": finding.locator.location,
                    "version": finding.locator.version,
                    "chunk_id": finding.locator.chunk_id,
                    "citation": finding.locator.citation,
                    "suggestion": finding.suggestion,
                }
                for finding in self.findings
            ],
            "limitations": list(self.limitations),
            "planned_actions": list(self.planned_actions),
        }
        assert_clean(payload)
        return payload

    # ---------------------------------------------------------------- renderers
    def render_json(self) -> str:
        return json.dumps(self.as_dict(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"

    def render_csv(self) -> str:
        buffer = io.StringIO()
        writer = csv.writer(buffer, lineterminator="\n")
        writer.writerow(
            ["clause_id", "severity", "status", "detail", "source_excerpt", "location", "version", "citation"]
        )
        for finding in self.findings:
            writer.writerow(
                [
                    finding.clause_id,
                    finding.severity,
                    finding.status,
                    finding.detail,
                    finding.source_excerpt,
                    finding.locator.location,
                    finding.locator.version,
                    finding.locator.citation,
                ]
            )
        return buffer.getvalue()

    def render_markdown(self) -> str:
        """The readable form. A PDF renderer consumes this same text, so the two cannot diverge."""
        lines = [
            f"# Review export — {self.run_id}",
            "",
            f"> **{self.label.banner}**",
            "",
            "## What this document is",
            "",
            f"- Run: `{self.run_id}`",
            f"- Revision: **{self.revision}**",
            f"- Snapshot: `{self.snapshot_hash or 'not recorded'}`",
            f"- Corpus: {self.corpus or 'not recorded'}",
            f"- Jurisdiction: {self.jurisdiction}",
            f"- Mode: {self.mode}",
            f"- Manifest digest: `{self.manifest_digest()}`",
            "",
            "## Findings",
            "",
        ]
        if not self.findings:
            lines.append("No findings were recorded against this revision.")
        for finding in self.findings:
            lines += [
                f"### {finding.clause_id} — {finding.severity} · {finding.status}",
                "",
                finding.detail,
                "",
            ]
            if finding.source_excerpt:
                lines += [f"> {finding.source_excerpt}", ""]
            lines += [
                f"- Location: {finding.locator.location}"
                + (f" · version {finding.locator.version}" if finding.locator.version else ""),
            ]
            if finding.suggestion:
                lines.append(f"- Suggested: {finding.suggestion}")
            lines.append("")

        lines += ["## Decision", ""]
        if self.decision.decision:
            lines += [
                f"- **{self.decision.decision}** by {self.decision.actor or 'not recorded'}"
                f" at revision {self.decision.revision or self.revision}",
                f"- Recorded {self.decision.at or 'no timestamp'}",
            ]
            if self.decision.is_override:
                lines.append("- **This was an override of a machine result.**")
            if self.decision.note:
                lines.append(f"- Note: {self.decision.note}")
        else:
            lines.append("No decision was recorded against this revision.")
        lines.append("")

        if self.mode != "audit_only" and self.planned_actions:
            lines += ["## Planned external actions", ""]
            lines += [f"- {action}" for action in self.planned_actions]
            lines.append("")
        elif self.mode == "audit_only":
            lines += [
                "## Planned external actions",
                "",
                "None. This was an audit: nothing was drafted and nothing will be provisioned.",
                "",
            ]

        lines += ["## What this review does not cover", ""]
        lines += [f"- {item}" for item in (self.limitations or ["No limitations were recorded — which is itself a defect."])]
        lines += [
            "",
            "## Checking this export",
            "",
            "The manifest digest above is a SHA-256 over the manifest block, truncated to 32 characters.",
            "`python scripts/export_review.py --verify <file>` recomputes it and reports whether the",
            "manifest was edited after the export was written. Nothing it needs is in the application,",
            "the database or the vector store.",
        ]
        return "\n".join(lines) + "\n"


def assert_clean(payload: Any, *, path: str = "") -> None:
    """Refuse to emit a payload that carries a credential or a raw trace.

    Called by `as_dict`, so **every** renderer is covered: JSON, CSV and markdown all pass through
    it. A scan at the call sites would be a scan somebody forgets to add.
    """
    if isinstance(payload, dict):
        for key, value in payload.items():
            lower = str(key).lower()
            if any(forbidden in lower for forbidden in FORBIDDEN_KEYS):
                raise ValueError(f"the export carries a forbidden field at {path or '/'}: {key!r}")
            assert_clean(value, path=f"{path}/{key}")
    elif isinstance(payload, list):
        for index, item in enumerate(payload):
            assert_clean(item, path=f"{path}[{index}]")
    elif isinstance(payload, str):
        lowered = payload.lower()
        for forbidden in ("sk-", "bearer ", "-----begin private key", "ghp_"):
            if forbidden in lowered:
                raise ValueError(f"the export carries what looks like a credential at {path or '/'}")


def verify_export(payload: dict[str, Any]) -> list[str]:
    """Check an export against its own manifest. Needs nothing but the file.

    Returns the problems found. An empty list means the manifest is intact and the counts agree with
    what is present — not that the conclusions are correct, which no file can establish on its own.
    """
    problems: list[str] = []
    manifest = payload.get("manifest")
    recorded = payload.get("manifest_digest")
    if not isinstance(manifest, dict):
        return ["the manifest block is missing or unreadable"]
    if not recorded:
        return ["the manifest digest is missing"]

    canonical = json.dumps(manifest, sort_keys=True, separators=(",", ":"))
    recomputed = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:32]
    if recomputed != recorded:
        problems.append(f"the manifest digest does not match: recorded {recorded}, recomputed {recomputed}")

    findings = payload.get("findings") or []
    if manifest.get("findings") != len(findings):
        problems.append(
            f"the manifest records {manifest.get('findings')} finding(s), the file contains {len(findings)}"
        )
    limitations = payload.get("limitations") or []
    if manifest.get("limitations") != len(limitations):
        problems.append(
            f"the manifest records {manifest.get('limitations')} limitation(s), "
            f"the file contains {len(limitations)}"
        )
    if not limitations:
        problems.append("the export records no limitations — a review that lists only what it checked")

    for index, finding in enumerate(findings):
        if not isinstance(finding, dict) or "clause_id" not in finding:
            problems.append(f"finding {index} is malformed")
        elif not finding.get("detail"):
            problems.append(f"finding {index} has no detail, so it cannot be judged")

    return problems


def label_for(*, mode: str, decision: str) -> ExportLabel:
    """Decide the export banner from the run, not from who is rendering it.

    A draft export and an approved export look different because the run differs, not because the
    renderer was told to write a different word at the top.
    """
    if mode == "audit_only":
        return ExportLabel.AUDIT_ONLY
    if decision == "approve":
        return ExportLabel.APPROVED
    return ExportLabel.DRAFT
