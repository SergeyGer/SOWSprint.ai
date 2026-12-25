#!/usr/bin/env python3
"""Render the Phase 5.7C working Revision 1 PDF and the rejected Revision 4 candidate PDF (no live calls)."""

from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.export.sow_pdf import render_sow_pdf  # noqa: E402
from sowsprint.models import SOWDocument  # noqa: E402
from sowsprint.storage.store import RunStore  # noqa: E402

RUN_ID = "run-0627ffc6a2ac"
DOCS = ROOT / "docs" / "fin-509"
REV1_PDF = DOCS / "phase5.7c-working-revision-1.pdf"
REV4_PDF = DOCS / "phase5.7c-revision-4-rejected-candidate.pdf"
LEGACY_REV1_PDF = DOCS / "phase5.5-working-revision-1.pdf"
REJECTED_NOTE = (
    "REJECTED CANDIDATE — NOT APPROVED — NOT FOR PUBLICATION · Revision 4 · "
    "Audit execution: PASS · Document quality: FAIL · Candidate acceptance: REJECTED · "
    "Working revision remains Revision 1"
)


def main() -> int:
    store = RunStore.from_url(f"sqlite:///{ROOT / 'data' / 'runs.db'}")
    rev1 = store.get_revision(RUN_ID, 1)
    rev4 = store.get_revision(RUN_ID, 4)
    if rev1 is None or rev4 is None:
        print("saved Revision 1 or 4 not found", file=sys.stderr)
        return 2
    rev1_note = (
        "CURRENT WORKING REVISION — Revision 1 — NOT APPROVED; NOT PUBLISHED · "
        "Audit: UNVERIFIED (legacy audit flagged degraded; execution ERROR) · "
        "Document quality: UNVERIFIED · Working revision remains Revision 1"
    )
    render_sow_pdf(SOWDocument.model_validate(rev1.document), REV1_PDF, status_note=rev1_note)
    render_sow_pdf(SOWDocument.model_validate(rev4.document), REV4_PDF, status_note=REJECTED_NOTE)
    print(REV1_PDF.relative_to(ROOT))
    print(REV4_PDF.relative_to(ROOT))
    print(f"historical PDF left unchanged: {LEGACY_REV1_PDF.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
