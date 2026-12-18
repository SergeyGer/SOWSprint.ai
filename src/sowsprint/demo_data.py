"""One demonstration dataset for every screen (UX-03).

All screens read the same records: the same customer, people and roles, the same cases, the same findings per
case, the same milestone states. The counts shown in a list are derived from the findings shown in the detail,
so a case cannot claim three supported findings while its review shows different categories.

Fictional names and roles are intentional; nothing here refers to a real person or organisation.
"""

from __future__ import annotations

CUSTOMER = "Northwind Logistics"
WORKSPACE = f"{CUSTOMER} · Contract Workspace"
JURISDICTION = "EU"
REVIEWER = "Maya Chen"
REVIEWER_ROLE = "Contract Manager"

PEOPLE = {
    "Maya Chen": "Contract Manager",
    "Daniel Okafor": "Delivery Manager",
    "Priya Nair": "Legal Counsel",
    "Tomás Ruiz": "Security Lead",
    "Lena Fischer": "Frontend Lead",
}

#: Automated assessment categories (the only labels the interface uses).
ASSESSMENTS = ("contradicted", "manual_review", "supported")

#: Each finding: id, section, claim, automated assessment, reviewer decision, workflow status.
FINDINGS = {
    "supplier-hosting": (
        {"id": "F-1", "section": "7.2", "claim": "Retention exceeds the deletion policy",
         "assessment": "contradicted", "decision": "Correction requested", "status": "Awaiting correction",
         "action": "request_correction", "resolution": None, "justification": ""},
        {"id": "F-2", "section": "8.1", "claim": "Certification scope is not confirmed",
         "assessment": "manual_review", "decision": "Not decided", "status": "Awaiting reviewer decision",
         "action": None, "resolution": None, "justification": ""},
        {"id": "F-3", "section": "12", "claim": "Liability cap stated in numbers",
         "assessment": "supported", "decision": "Finding confirmed", "status": "Resolved",
         "action": "confirm_finding", "resolution": "verified", "justification": ""},
    ),
    "analytics-platform": (
        {"id": "F-1", "section": "7.2", "claim": "Retention exceeds the deletion policy",
         "assessment": "contradicted", "decision": "Correction requested", "status": "Awaiting correction",
         "action": "request_correction", "resolution": None, "justification": ""},
        {"id": "F-2", "section": "8.1", "claim": "Certification scope is not confirmed",
         "assessment": "manual_review", "decision": "Reviewed with justification", "status": "Resolved",
         "action": "mark_reviewed_with_reason", "resolution": None,
         "justification": "ISO 27001 scope confirmed by the customer in writing"},
        {"id": "F-3", "section": "12", "claim": "Liability cap stated in numbers",
         "assessment": "supported", "decision": "Finding confirmed", "status": "Resolved",
         "action": "confirm_finding", "resolution": "verified", "justification": ""},
    ),
    "onboarding-portal": (
        {"id": "F-1", "section": "5.1", "claim": "Access roles match the approved matrix",
         "assessment": "supported", "decision": "Finding confirmed", "status": "Resolved",
         "action": "confirm_finding", "resolution": "verified", "justification": ""},
        {"id": "F-2", "section": "7.2", "claim": "Deletion window stated in months",
         "assessment": "supported", "decision": "Finding confirmed", "status": "Resolved",
         "action": "confirm_finding", "resolution": "verified", "justification": ""},
        {"id": "F-3", "section": "12", "claim": "Liability cap stated in numbers",
         "assessment": "supported", "decision": "Finding confirmed", "status": "Resolved",
         "action": "confirm_finding", "resolution": "verified", "justification": ""},
    ),
    "data-processing-addendum": (
        {"id": "F-1", "section": "4", "claim": "Processor notifies the controller without undue delay",
         "assessment": "supported", "decision": "Finding confirmed", "status": "Resolved",
         "action": "confirm_finding", "resolution": "verified", "justification": ""},
        {"id": "F-2", "section": "9", "claim": "Sub-processor list kept current",
         "assessment": "supported", "decision": "Finding confirmed", "status": "Resolved",
         "action": "confirm_finding", "resolution": "verified", "justification": ""},
    ),
}

CASES = (
    {"id": "supplier-hosting", "title": "Supplier hosting agreement", "workflow": "Audit a contract",
     "revision": "Revision 2", "run_id": "run-demo-supplier-hosting-2", "digest": "digest-supplier-hosting-2",
     "status": "Review incomplete", "owner": "Maya Chen",
     "outstanding_action": "Resolve 2 findings", "assigned_to": "Maya Chen"},
    {"id": "analytics-platform", "title": "Customer Analytics Platform", "workflow": "Draft a Statement of Work",
     "revision": "Revision 2", "run_id": "run-demo-analytics-2", "digest": "digest-analytics-2",
     "status": "Review incomplete", "owner": "Daniel Okafor",
     "outstanding_action": "Resolve 1 finding", "assigned_to": "Daniel Okafor"},
    {"id": "onboarding-portal", "title": "Supplier onboarding portal", "workflow": "Draft a Statement of Work",
     "revision": "Revision 1", "run_id": "run-demo-onboarding-1", "digest": "digest-onboarding-1",
     "status": "Ready for approval", "owner": "Daniel Okafor",
     "outstanding_action": "Approve this revision", "assigned_to": "Daniel Okafor"},
    {"id": "data-processing-addendum", "title": "Data processing addendum", "workflow": "Audit a contract",
     "revision": "Revision 1", "run_id": "run-demo-addendum-1", "digest": "digest-addendum-1",
     "status": "Review complete", "owner": "Priya Nair",
     "outstanding_action": "None", "assigned_to": "Priya Nair"},
)

#: Milestones of the Customer Analytics Platform SOW (weeks 1-12).
MILESTONES = (
    {"id": "M1", "name": "Discovery and data model", "start": 1, "end": 3, "owner": "Maya Chen",
     "depends_on": "", "status": "accepted"},
    {"id": "M2", "name": "Dashboard MVP", "start": 4, "end": 7, "owner": "Lena Fischer",
     "depends_on": "M1", "status": "accepted"},
    {"id": "M3", "name": "Backend and integrations", "start": 8, "end": 10, "owner": "Tomás Ruiz",
     "depends_on": "M1", "status": "active"},
    {"id": "M4", "name": "Rollout and handover", "start": 11, "end": 12, "owner": "Daniel Okafor",
     "depends_on": "M2, M3", "status": "planned"},
)


def assessment_counts(case_id: str) -> dict[str, int]:
    """Counts shown in a list row, derived from the same findings the detail shows."""
    counts = dict.fromkeys(ASSESSMENTS, 0)
    for finding in FINDINGS[case_id]:
        counts[finding["assessment"]] += 1
    return counts


def case_summaries() -> list[dict]:
    """List rows with derived automated-finding counts and outstanding human actions."""
    rows = []
    for case in CASES:
        counts = assessment_counts(case["id"])
        outstanding = sum(1 for f in FINDINGS[case["id"]] if f["status"] != "Resolved")
        rows.append({**case, "counts": counts, "outstanding": outstanding})
    return rows


#: Acceptance criteria for the selected milestone (M3), with their status.
ACCEPTANCE_CRITERIA = (
    {"id": "1", "criterion": "Salesforce account data synchronised within 15 minutes",
     "evidence": "Integration test report", "status": "Awaiting evidence"},
    {"id": "2", "criterion": "SAP shipment events land in the warehouse",
     "evidence": "Sample event extract", "status": "Awaiting evidence"},
    {"id": "3", "criterion": "Aggregate-only metrics confirmed by the customer",
     "evidence": "Signed metric definition", "status": "Confirmed"},
)

SELECTED_MILESTONE = "M3"

_STATUS_CLASS = {"accepted": "accepted", "active": "active", "planned": "planned", "blocked": "blocked"}


#: An approval recorded for an earlier revision of the Customer Analytics Platform SOW. It no longer applies
#: to Revision 2: the document changed after it was recorded.
PRIOR_APPROVALS = {"analytics-platform": {"revision": "Revision 1", "digest": "digest-analytics-1",
                                            "reviewer": "Maya Chen"}}
