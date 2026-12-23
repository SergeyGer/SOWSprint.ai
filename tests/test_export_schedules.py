"""Export renders the same attached schedule set that Critic and Workspace see (Phase 5.3 P2)."""

from __future__ import annotations

from sowsprint.export.sow_markdown import render_sow_markdown
from sowsprint.export.sow_pdf import render_sow_pdf
from sowsprint.models import SOWDocument
from sowsprint.review.completeness import attach_generated_schedules


def _doc(tmp_path):
    return SOWDocument(
        title="Test SOW", client_name="Nordwind", vendor_name="Vendor",
        clauses=[{"number": "7", "heading": "Acceptance", "body": "Acceptance follows Schedule 1."}],
        schedules=attach_generated_schedules(
            {"clauses": [{"number": "7", "body": "Acceptance follows Schedule 1."}]},
            {"milestones": [{"name": "M1 — Foundation", "objective": "Obj", "epics": [{"key": "GOV", "name": "Governance"}]}]},
        )["schedules"],
    )


def test_markdown_and_pdf_include_the_attached_schedule(tmp_path) -> None:
    doc = _doc(tmp_path)
    markdown = render_sow_markdown(doc)
    assert "Appendix — Attached schedules" in markdown and "Schedule 1 — Delivery Blueprint" in markdown
    assert "M1 — Foundation" in markdown and "GOV: Governance" in markdown
    pdf = render_sow_pdf(doc, tmp_path / "sow.pdf")
    assert pdf.exists() and pdf.stat().st_size > 0
