"""Deterministic builder helpers for the Phase 5.19 B28 corrected Revision 8.

The historical Revision 8 candidate, its PDF/DOCX and the Phase 5.19 audits remain
untouched.  This module rebuilds only the corrected candidate from that frozen input with
the B28 history correction applied by :mod:`scenario_b_b28`.  Rendered artifacts are made
byte-deterministic (ReportLab invariant mode with a fixed source-date epoch and a
fixed-timestamp DOCX zip) so a rebuild produces the same SHA-256.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import pathlib
import zipfile
from typing import Any

from . import scenario_b_b28 as b28
from .scenario_b_fixtures import canonical_digest

try:  # pypdf is a project dependency; importing lazily keeps the pure checker light.
    from pypdf import PdfReader
except Exception:  # pragma: no cover - only used when rendering
    PdfReader = None  # type: ignore[assignment]

FIXED_GENERATED_AT = "2026-12-28T10:00:00Z"
#: Preserve the historical candidate PDF's metadata timestamp while making the rebuilt
#: PDF byte-deterministic (ReportLab invariant mode consumes SOURCE_DATE_EPOCH).
PDF_SOURCE_DATE_EPOCH = 1798399569
OLD_CANDIDATE_RELATIVE = "docs/fin-509/phase5.18-revision-8-candidate.json"
CORRECTED_CANDIDATE_RELATIVE = (
    "docs/fin-509/phase5.19-correction-revision-8-candidate.json"
)
CORRECTED_PDF_RELATIVE = "docs/fin-509/phase5.19-correction-revision-8-candidate.pdf"
CORRECTED_WORD_RELATIVE = "docs/fin-509/phase5.19-correction-revision-8-word.docx"
STATUS_NOTE = (
    "SCENARIO B — REVISION 8 CANDIDATE — TEST ONLY — NOT AUDITED — NOT APPROVED — "
    "NOT PUBLISHED"
)
DOCX_ZIP_DATE = (1980, 1, 1, 0, 0, 0)


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    return sha256_bytes(path.read_bytes())


def _load_upgrade():
    from . import scenario_b_live as sbl
    from . import scenario_b_upgrade as upgrade

    return sbl, upgrade


def render_pdf(
    document: dict[str, Any],
    path: pathlib.Path,
    *,
    status_note: str | None = None,
    source_date_epoch: int | None = None,
) -> dict[str, Any]:
    """Render a deterministic PDF and return its binding plus consistency report.

    ``status_note`` and ``source_date_epoch`` are optional so later revisions can render
    their own status marker while the historical Revision 8 build keeps its exact bytes.
    """
    import reportlab.rl_config as rl_config

    from ..export.sow_pdf import render_sow_pdf
    from .pdf_consistency import verify_pdf_consistency

    sbl, _upgrade = _load_upgrade()
    path.parent.mkdir(parents=True, exist_ok=True)
    previous_invariant = rl_config.invariant
    previous_epoch = os.environ.get("SOURCE_DATE_EPOCH")
    epoch = PDF_SOURCE_DATE_EPOCH if source_date_epoch is None else int(source_date_epoch)
    rl_config.invariant = 1
    os.environ["SOURCE_DATE_EPOCH"] = str(epoch)
    try:
        render_sow_pdf(
            sbl.SOWDocument.model_validate(document),
            path,
            status_note=STATUS_NOTE if status_note is None else status_note,
        )
    finally:
        rl_config.invariant = previous_invariant
        if previous_epoch is None:
            os.environ.pop("SOURCE_DATE_EPOCH", None)
        else:
            os.environ["SOURCE_DATE_EPOCH"] = previous_epoch
    reader = PdfReader(str(path))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    consistency = verify_pdf_consistency(
        document, text, expected_schedules=["Schedule 1", "Schedule 2"]
    )
    return {
        "path": None,
        "sha256": sha256_file(path),
        "bytes": path.stat().st_size,
        "pages": len(reader.pages),
        "consistency_ok": bool(consistency.get("ok")),
        "consistency": consistency,
        "text": text,
        "text_sha256": sha256_bytes(text.encode("utf-8")),
        "deterministic": {
            "mode": "reportlab-invariant",
            "source_date_epoch": epoch,
            "creation_date": (
                "2026-12-27T19:26:09+00:00"
                if epoch == PDF_SOURCE_DATE_EPOCH
                else "fixed source-date epoch (Revision 9)"
            ),
        },
    }


def _build_word_document(document: dict[str, Any]) -> Any:
    from docx import Document

    word = Document()
    word.add_heading(str(document.get("title") or "Revision 8"), level=0)
    word.add_paragraph(f"Revision field: {document.get('revision')}")
    word.add_paragraph(f"User-facing revision: {document.get('revision_label')}")
    word.add_paragraph(
        f"Revision traceability: index {document.get('revision_index')}, "
        f"number {document.get('revision_number')}, label {document.get('revision_label')}"
    )
    word.add_paragraph(
        f"Blueprint: {document.get('blueprint_id')} v{document.get('blueprint_version')}"
    )
    word.add_paragraph(
        "Acceptance-pack statement: " + str(document.get("acceptance_pack_statement") or "")
    )
    for key in (
        "client_name",
        "vendor_name",
        "effective_date",
        "governing_law",
        "acceptance_process",
        "schedule_basis",
        "change_control",
        "termination",
        "data_protection",
        "intellectual_property",
    ):
        word.add_heading(key, level=1)
        word.add_paragraph(str(document.get(key) or ""))
    word.add_heading("Executive summary", level=1)
    word.add_paragraph(str(document.get("executive_summary") or ""))
    word.add_heading("Assumptions and dependencies", level=1)
    for item in document.get("assumptions_and_dependencies") or []:
        word.add_paragraph(str(item), style="List Bullet")
    word.add_heading("Compliance notes", level=1)
    for item in document.get("compliance_notes") or []:
        word.add_paragraph(str(item), style="List Bullet")
    for clause in document.get("clauses") or []:
        word.add_heading(f"{clause.get('number')} {clause.get('heading')}", level=1)
        word.add_paragraph(str(clause.get("body") or ""))
    word.add_heading("Schedules and payment schedule", level=1)
    word.add_paragraph(json.dumps(document.get("payment_schedule") or [], indent=2, sort_keys=True))
    word.add_paragraph(json.dumps(document.get("schedules") or [], indent=2, sort_keys=True))
    return word


def word_text(document: dict[str, Any]) -> str:
    """Return the DOCX paragraph surface without writing a file."""
    return "\n".join(paragraph.text for paragraph in _build_word_document(document).paragraphs)


def render_docx(document: dict[str, Any], path: pathlib.Path) -> tuple[str, str]:
    """Write a byte-deterministic DOCX and return (text, sha256)."""
    word = _build_word_document(document)
    buffer = io.BytesIO()
    word.save(buffer)
    buffer.seek(0)
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(buffer) as source, zipfile.ZipFile(
        path, mode="w", compression=zipfile.ZIP_DEFLATED
    ) as target:
        for name in sorted(source.namelist()):
            info = zipfile.ZipInfo(name, date_time=DOCX_ZIP_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o600 << 16
            target.writestr(info, source.read(name))
    text = "\n".join(paragraph.text for paragraph in word.paragraphs)
    return text, sha256_file(path)


def read_docx_text(path: pathlib.Path) -> str:
    from docx import Document

    return "\n".join(str(paragraph.text) for paragraph in Document(str(path)).paragraphs)


def make_corrected_artifact(
    old_artifact: dict[str, Any],
    *,
    pdf_path: pathlib.Path,
    word_path: pathlib.Path,
    check_summary: dict[str, Any] | None = None,
    base_document: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return the corrected Revision 8 candidate artifact with re-rendered surfaces.

    ``base_document`` carries the historical Revision 8 document in its generation order.
    The frozen JSON is key-sorted, so re-rendering the PDF from the JSON directly would
    reorder the schedule tables and create a large unrelated PDF diff; the ordered document
    is rebuilt deterministically from the frozen Revision 7 fixture instead.
    """
    corrected_document, semantic_changes = b28.correct_document(
        base_document if base_document is not None else old_artifact["document"]
    )
    document_sha = canonical_digest(corrected_document)
    pdf = render_pdf(corrected_document, pdf_path)
    word_surface_text_value, word_sha = render_docx(corrected_document, word_path)

    artifact = json.loads(json.dumps(old_artifact))
    artifact["document"] = corrected_document
    artifact["document_sha256"] = document_sha
    artifact["phase"] = "5.19-correction"
    artifact["label"] = (
        "SYNTHETIC TEST FIXTURE — SOW REVISION 8 CORRECTED CANDIDATE (B28) — NOT AUDITED "
        "— NOT APPROVED — NOT PUBLISHED — AWAITING OWNER AUTHORIZATION FOR PAID AUDIT"
    )
    artifact["candidate_state"] = "CANDIDATE_PENDING_OWNER_AUTHORIZATION_FOR_PAID_AUDIT"
    artifact["owner_authorization_status"] = "PENDING_OWNER_DECISION"
    artifact["audited"] = False
    artifact["approved"] = False
    artifact["published"] = False
    artifact["paid_calls"] = 0
    artifact["paid_audits_completed"] = 0
    artifact["external_writes"] = 0
    artifact["live_store_revision_row_inserted"] = False
    artifact["workspace_revision_pinned"] = 7
    artifact["pdf"] = {**pdf, "path": str(pdf_path)}
    artifact["word_surface"] = {
        "checked": True,
        "path": str(word_path),
        "sha256": word_sha,
        "byte_deterministic": True,
        "zip_timestamp": "1980-01-01T00:00:00",
    }
    artifact["correction"] = {
        "phase": "5.19-correction",
        "finding_id": "B28",
        "generated_at_utc": FIXED_GENERATED_AT,
        "base_candidate": {
            "path": OLD_CANDIDATE_RELATIVE,
            "file_sha256": old_artifact.get("_file_sha256"),
            "document_sha256": old_artifact["document_sha256"],
        },
        "semantic_edits": semantic_changes,
        "historical_artifacts_modified": False,
        "live_store_revision_row_inserted": False,
        "workspace_revision_pinned": 7,
        "candidate_state": artifact["candidate_state"],
        "audit_authorization": "PENDING_OWNER_DECISION",
        "open_owner_decisions": [
            "Authorize or decline the paid audit of the corrected Revision 8 SHA-256.",
            "Decide how the corrected SHA-256 will be recorded against the historical live "
            "Revision 8 row (expired/rejected old SHA) without modifying historical rows.",
        ],
    }
    if check_summary is not None:
        artifact["validation"] = {
            **artifact.get("validation", {}),
            "phase519_b28": check_summary,
        }
    # Keep the stored word text available for consistency checks without adding a
    # non-deterministic timestamp.
    artifact["correction"]["word_text_sha256"] = sha256_bytes(
        word_surface_text_value.encode("utf-8")
    )
    return artifact


def leaf_changes(before: Any, after: Any, path: str = "") -> list[dict[str, Any]]:
    """Return every changed leaf with a stable path; no other paths are touched."""
    changes: list[dict[str, Any]] = []
    if isinstance(before, dict) and isinstance(after, dict):
        for key in sorted(set(before) | set(after)):
            child_path = f"{path}/{key}"
            if key not in before:
                changes.append({"path": child_path, "old": None, "new": after[key]})
            elif key not in after:
                changes.append({"path": child_path, "old": before[key], "new": None})
            else:
                changes.extend(leaf_changes(before[key], after[key], child_path))
        return changes
    if isinstance(before, list) and isinstance(after, list):
        if len(before) != len(after):
            changes.append(
                {
                    "path": path,
                    "old": {"length": len(before)},
                    "new": {"length": len(after)},
                }
            )
            return changes
        for index, (old_item, new_item) in enumerate(zip(before, after, strict=True)):
            changes.extend(leaf_changes(old_item, new_item, f"{path}[{index}]"))
        return changes
    if before != after:
        changes.append({"path": path, "old": before, "new": after})
    return changes
