"""PDF layout regression: payment table wraps inside columns and appendices render in full (Phase 5.6A.5)."""

from __future__ import annotations

from pypdf import PdfReader

from sowsprint.export.sow_pdf import render_sow_pdf, revision_status_note
from sowsprint.models import SOWDocument


def _sow() -> SOWDocument:
    return SOWDocument(
        title="Layout SOW", client_name="Nordwind Logistics GmbH", vendor_name="SOWSprint Delivery Team",
        clauses=[{"number": "4", "heading": "Measurement", "body": "Long-stop is the 20th Business Day after the Measurement Month."},
                 {"number": "7", "heading": "Acceptance", "body": "Acceptance follows Schedule 1."}],
        payment_schedule=[
            {"name": "M1 — Governance, data dictionary and platform foundation for six distribution centres", "percentage": 10.0,
             "trigger": "Written acceptance (or deemed acceptance) of the M1 Acceptance Pack including the signed DPIA and data dictionary."},
            {"name": "M2 — Extraction, transformation and warehouse load", "percentage": 15.0, "trigger": "Acceptance of M2."},
        ],
        schedules=[{
            "id": "Schedule 1", "title": "Delivery Blueprint", "source": "approved_delivery_blueprint",
            "estimated_total_points": 114, "estimated_duration_weeks": 8,
            "milestones": [{"id": "M1", "name": "Governance", "objective": "Stand up governance.",
                            "duration_weeks": 2, "epics": [{"key": "GOV", "name": "Governance", "objective": "Legal gates",
                                                           "stories": [{"title": "Signed DPIA", "points": 5,
                                                                        "acceptance_criteria": ["DPIA signed by both parties"]}]}]}],
            "non_functional_requirements": ["Availability 99.5% during hypercare"],
            "definition_of_done": ["All acceptance criteria evidenced"],
        }],
    )


def test_payment_table_and_appendices_render_without_truncation(tmp_path) -> None:
    pdf = render_sow_pdf(_sow(), tmp_path / "layout.pdf", status_note=revision_status_note({"revision": 0}, {"passed": False}))
    reader = PdfReader(str(pdf))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    flat = " ".join(text.split())
    assert "M1 — Governance, data dictionary and platform foundation for six distribution centres" in flat, "long milestone name wrapped, not clipped"
    assert "signed DPIA and data dictionary" in flat, "full payment trigger visible"
    assert "Schedule 1 — Delivery Blueprint" in flat and "Signed DPIA" in flat and "DPIA signed by both parties" in flat
    assert "Availability 99.5% during hypercare" in flat and "All acceptance criteria evidenced" in flat
    assert "114" in flat
