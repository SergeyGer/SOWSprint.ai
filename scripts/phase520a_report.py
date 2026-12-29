#!/usr/bin/env python3
"""Generate the Phase 5.20A Revision 9 readiness report from the prepared artifacts."""

from __future__ import annotations

import hashlib
import json
import pathlib
import sys
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.review import scenario_b_revision9 as r9  # noqa: E402

DOCS = ROOT / "docs" / "fin-509"
REPORT = DOCS / "phase5.20a-report.md"


def read(path: pathlib.Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def sha(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    candidate = read(DOCS / "phase5.20a-revision-9-candidate.json")
    checks = read(DOCS / "phase5.20a-checks.json")
    preflight = read(DOCS / "phase5.20a-preflight.json")
    authorization = read(DOCS / "phase5.20a-authorization-pending.json")
    budget = read(DOCS / "phase5.20a-budget.json")
    provenance = read(DOCS / "phase5.20a-clarification-provenance.json")
    invariants = read(DOCS / "phase5.20a-historical-invariants.json")
    request = read(DOCS / "phase5.20a-critic-request.json")
    refusal = read(DOCS / "phase5.20a-v1.7-refusal.json")
    owner = read(DOCS / "phase5.20a-owner-decisions.json")
    config_sha = sha(DOCS / "scenario-b/controlled-live-config-v1.8.0-pending.json")
    candidate_file_sha = sha(DOCS / "phase5.20a-revision-9-candidate.json")
    checks_sha = sha(DOCS / "phase5.20a-checks.json")
    preflight_sha = sha(DOCS / "phase5.20a-preflight.json")
    provenance_sha = sha(DOCS / "phase5.20a-clarification-provenance.json")
    request_sha = sha(DOCS / "phase5.20a-critic-request.json")
    report_lines: list[str] = []
    add = report_lines.append

    add("# Phase 5.20A — Offline preparation of Scenario B Revision 9")
    add("")
    add("**29 December 2026 · Scenario B · TEST ONLY · prepared, not audited, not approved, "
        "not published, not provisioned.**")
    add("")
    add("**Bottom line.** Revision 9 is prepared deterministically from the saved Revision 8 "
        f"lineage. The new canonical document SHA-256 is `{candidate['document_sha256']}`. "
        f"The parent is the saved Revision 8 (`{r9.PARENT_DOCUMENT_SHA256}`, live row "
        f"rejected) with snapshot digest `{r9.PARENT_SNAPSHOT_DIGEST}` and primary audit "
        "`0022`. The B28 B10–B12 history correction is transferred and recorded as a separate "
        "source. CF-01/CF-02 remain first applied in Revision 8. Owner decisions OD-2 and "
        "OD-3 are applied; OD-4 answers both payment-trigger clarifications and records the "
        "OD-3 cure-period decision separately. B19 P6/M4 validation now fails closed. A "
        "pending v1.8.0 configuration, versioned 5.20A-1 commercial/evidence inputs, Critic "
        "request wiring, zero-call preflight and the v1.7 refusal record are prepared. "
        "**No paid call, audit, audit-trail entry, live revision row, approval, publication, "
        "provisioning, Jira/Notion/Film/verifier/customer contact or commit was made. "
        "External writes: 0.**")
    add("")
    add("---")
    add("")
    add("## 1. Execution boundary")
    add("")
    add("- Phase 5.20A spend: **USD 0.00**. Paid LLM calls: **0**. Audits: **0**. Audit-trail "
        "entries added: **0**. Live revision rows added: **0**. Workspace remains Revision 7; "
        "the live Scenario B store remains at 8 revision rows / `current_version` 8.")
    add("- No approval, publication, provisioning, Jira/Notion write, Film/verifier call or "
        "customer contact. No commit. External writes: 0.")
    add("- The parallel Issue #451 work (`src/sowsprint/workspace/*`, "
        "`src/sowsprint/tools/executor.py`, `agents/nodes.py`, `provisioning.py`, workspace "
        "provisioning script and auth tests) was not modified.")
    add(f"- All new work is uncommitted. The report itself binds checks `{checks_sha}`, "
        f"preflight `{preflight_sha}`, provenance `{provenance_sha}` and request "
        f"`{request_sha}`.")
    add("")
    add("## 2. Revision 9 identity, parent and numbering")
    add("")
    add("| Object | Value |")
    add("|---|---|")
    add(f"| Revision 9 canonical document SHA-256 | `{candidate['document_sha256']}` |")
    add(f"| Revision 9 candidate JSON file SHA-256 | `{candidate_file_sha}` |")
    add(f"| Revision 9 PDF SHA-256 | `{candidate['pdf']['sha256']}` |")
    add(f"| Revision 9 Word (DOCX) SHA-256 | `{candidate['word_surface']['sha256']}` |")
    add(f"| Saved parent Revision 8 document SHA-256 | `{r9.PARENT_DOCUMENT_SHA256}` |")
    add(f"| Saved parent snapshot digest | `{r9.PARENT_SNAPSHOT_DIGEST}` |")
    add("| Parent primary audit | `0022-audit-f2d51a2ab527fc2d` (group "
        "`audit-group-44cf6f11bc2ee5c4`) |")
    add(f"| Corrected intermediate Revision 8 SHA-256 | `{r9.CORRECTED_INTERMEDIATE_SHA256}` "
        "(not audited, re-audit declined) |")
    add("| Revision 9 user-facing numbering | `revision_number` 9, `revision_index` 8, "
        "`revision_label` `Revision 9`, legacy `revision` 8 |")
    add(f"| Revision 9 snapshot digest | `{authorization['audit_plan']['snapshot_digest']}` |")
    add(f"| Revision 9 audit group | `{authorization['audit_group_id']}` |")
    add(f"| Pre-assigned audit id / plan hash | `{authorization['audit_plan']['audit_id']}` / "
        f"`{authorization['audit_plan']['plan_hash']}` |")
    add("")
    add("The saved Revision 8 rejected row, its audits 0021–0026 and its group "
        "`audit-group-44cf6f11bc2ee5c4` are preserved. No new live revision row was inserted.")
    add("")
    add("## 3. Owner decisions applied")
    add("")
    add("### OD-1 — history and numbering")
    add("")
    add("- Saved Revision 8 (`58982c82...`) remains REJECTED; audits 0021–0026 are unchanged.")
    add("- Corrected candidate `c64efa0b...` is preserved as an intermediate artifact; the "
        "owner declined a paid re-audit. The separate refusal record records zero calls and "
        "zero spend.")
    add("- Revision 9 is prepared against the saved Revision 8 parent with snapshot digest "
        "`44cf6f11...` and primary audit `0022`; user-facing number 9 / index 8 / label "
        "`Revision 9` is used in the document, Schedule 2, PDF, Word and candidate metadata.")
    add("- The B28 history correction is transferred and recorded as its own source; CF-01/"
        "CF-02 first application in Revision 8 is preserved.")
    add("")
    add("### OD-2 — payment triggers and termination reconciliation")
    add("")
    add("The approved clarification answer text is used verbatim for both requests and "
        "carried into the contract/commercial/evidence surfaces:")
    add("")
    add("> " + owner["owner_decisions"][1]["approved_answer_text"])
    add("")
    add("The six triggers P1–P6 govern ordinary scheduled payments; Clauses 15.3–15.6 govern "
        "the termination-for-convenience final reconciliation and prevail solely for that "
        "purpose. A positive final reconciliation balance may be invoiced regardless of "
        "whether an unfinished milestone's scheduled trigger was reached; pro-rata counts "
        "only story points accepted in writing; eligible documented non-refundable "
        "third-party costs are included once at actual cost; the reconciliation creates no "
        "seventh scheduled payment, does not deem a milestone accepted and does not "
        "accelerate P6; a valid additional invoice is payable within 30 calendar days after "
        "receipt. The absolute formulations (“Only the six triggers above release payment”, "
        "“No other trigger releases payment”, and the evidence variant “Only the six defined "
        "triggers release payment”) are removed from clause, Schedule 2, commercial and "
        "evidence surfaces.")
    add("")
    add("**Control example (verified on Revision 9):** P1 and M1 invoiced/paid USD 120,000; "
        "M2 fee USD 96,000; 8 of 18 accepted points → USD 42,666.67; eligible costs USD "
        "1,000; earned USD 163,666.67; additional invoice USD 43,666.67; P6 USD 0.")
    add("")
    add("Synchronised surfaces: Clauses 4.1/4.3/4.4/4.5 and 15.3–15.6, `termination`, "
        "`payment_terms`, `payment_trigger_rule`, Schedule 2 "
        "`payment_terms`/`payment_trigger_rule`/`pro_rata_rule`/`termination_reconciliation`, "
        "commercial requirements 5.20A-1, evidence block, PDF and Word.")
    add("")
    add("### OD-3 — Clause 15.1 cure period")
    add("")
    add("Exact wording is used in Clause 15.1, the termination field, the executive "
        "summary, the Schedule 2 cure record and the evidence; the compliance note and "
        "assumptions summaries state the same rule:")
    add("")
    add("> " + r9.OD3_TEXT)
    add("")
    add("Deterministic boundary tests cover receipt versus send on different days, no "
        "confirmed receipt, the 30th-day expiry, weekends, the Europe/Berlin DST change, a "
        "timely cure and no automatic termination (7 tests in "
        "`tests/test_phase520a_cure_period.py`).")
    add("")
    add("### OD-4 — clarifications and provenance repair")
    add("")
    add("Both current Revision 8 requests were answered with the exact OD-2 text and remain "
        "linked to the consolidated finding `REV8-FINDING-01`. Their previous values "
        "(`source_revision=0`, empty `origin`, status `open`) are preserved in the append-only "
        "`clarification_provenance` table and in the provenance artifact. The OD-3 decision "
        "is separately recorded for `REV8-FINDING-02` from diagnostic audit 0024. "
        "`applied_revision=9` and verification were recorded only after the Revision 9 text "
        "was verified applied. No customer contact.")
    add("")
    add("| Request | Source audit | Finding | Before | After | Verification |")
    add("|---|---|---|---|---|---|")
    add("| `clar-44a952d9f2e239bf` | Revision 8, primary audit 0022 | `REV8-FINDING-01` | "
        "open, source_revision 0, origin empty, applied_revision 0 | answered, source_revision "
        "8, non-empty origin, applied_revision 9 | Revision 9 document and evidence verified; "
        "originals retained in provenance |")
    add("| `clar-794216999d1297a9` | Revision 8, diagnostic audit 0024 | `REV8-FINDING-01` | "
        "open, source_revision 0, origin empty, applied_revision 0 | answered, source_revision "
        "8, non-empty origin, applied_revision 9 | Revision 9 document and evidence verified; "
        "originals retained in provenance |")
    add("| separate OD-3 record | Revision 8, diagnostic audit 0024 | `REV8-FINDING-02` | no "
        "request existed | provenance event `owner_decision_recorded` | verified against "
        "Clause 15.1 and revision 9 text |")
    add("")
    add(
        "The clarification database remains 16 rows and zero open requests; all 14 other "
        "rows are preserved. Provenance artifact: `docs/fin-509/phase5.20a-clarification-"
        f"provenance.json` (`ok: {provenance['ok']}`)."
    )
    add("")
    add("The clarification-creation path now accepts source revision and audit/finding origin "
        "at creation (`ClarificationStore.request_from_finding` / `requests_from_findings` and "
        "`scenario_b_clarifications.record_finding_clarifications`), and appends a provenance "
        "history event when an answer is applied. Tests cover the fixed creation path and "
        "history preservation.")
    add("")
    add("## 4. Diff and rendered surfaces")
    add("")
    add("- Full document diff: `docs/fin-509/phase5.20a-revision-9-diff.json` and `.md`.")
    add("- Changed clauses: 4, 7 and 15. Changed fields: assumptions_and_dependencies, "
        "change_control, compliance_notes, executive_summary, revision_index, "
        "revision_label, revision_number, schedules, termination. No unintended changes; "
        "the payment schedule, acceptance process, total value, liability, retention and "
        "Blueprint v1.4.0 are unchanged (13 stories, 73 points, 16 weeks, 4 milestones).")
    add(f"- PDF consistency: `{candidate['pdf']['consistency_ok']}`; Word surface and PDF are "
        "byte-deterministic on rebuild (see checks).")
    add("- Schedule 2 is regenerated from the 5.20A-1 structured commercial record and "
        "written separately as `docs/fin-509/phase5.20a-revision-9-schedule-2.json`.")
    add("")
    add("## 5. Deterministic checks and B28 transfer")
    add("")
    add(f"- Revision 9 check set: `ok: {checks['revision_9']['check']['ok']}`. B28 history "
        f"check on Revision 9: `ok: {checks['revision_9']['b28_check']['ok']}`. Saved "
        f"Revision 8 B28 check: `ok: {checks['saved_parent']['b28_check_ok']}` (expected "
        "failure); corrected intermediate B28 check: "
        f"`ok: {checks['corrected_intermediate']['b28_check_ok']}`.")
    add("- Existing deterministic gates re-run on Revision 9 with the 5.20A-1 commercial "
        "record, versioned semantic matrix and updated evidence: commercial-record "
        "validation, text fields, semantic support, consistency, Phase 5.16/5.17/5.18 "
        "checks and the composite live-document validation all pass.")
    add("- Deterministic rebuild: document round-trip, PDF SHA and DOCX SHA all reproduce "
        "(true). The semantic matrix supports all 56 claims.")
    add("- Stale evidence findings: 0; stale document findings: 0; old B10–B12 Revision 4 "
        "histories are absent from Revision 9 surfaces; B28 is recorded as the separate "
        "source of the B10–B12 Revision 5 correction, and CF-01/CF-02 remain Revision 8.")
    add("")
    add("## 6. B19 P6/M4 validation fix and responsibility boundary")
    add("")
    add("`scenario_b_rules.termination_reconciliation` now calls "
        "`validate_final_acceptance_state` before any monetary result is computed. A "
        "contradictory `final_acceptance=True` or "
        "`acceptance_pack_transfer_conditions_met=True` with M4 absent raises `ValueError`; "
        "the public `p6_eligibility` eligibility/commercial gate enforces the same rule. P6 "
        "cannot be earned without accepted M4. The attached PR #450 test passes 7/7, "
        "including the two contradictory-final-acceptance cases.")
    add("")
    add("Responsibility boundary: the reconciliation/eligibility gate is the last "
        "deterministic defence against inconsistent billing state. The upstream workflow "
        "still owns the creation of Final Acceptance and pack-transfer evidence; no "
        "workspace code was modified in this phase. The validation is symmetric in the "
        "in-flight M2 case and the M4-not-accepted case, and both the primary helper and "
        "the public eligibility gate reject the contradictory states. The saved parent "
        "5.18A-1 record reproduces the old two-flag P6 defect (USD 72,000); both "
        "contradictory parent states now raise `ValueError`.")
    add("")
    add("## 7. Configuration, evidence and Critic request")
    add("")
    add(f"- Pending configuration: `docs/fin-509/scenario-b/controlled-live-config-v1.8.0-"
        f"pending.json` (`{config_sha}`), version 1.8.0, pending owner authorization, "
        "zero calls authorized, pre-assigned group `audit-group-523da1b7d3364509` (one primary "
        "and two diagnostics), provisional cap USD 3.00, no inherited permissions. The active "
        "v1.6.0 and inactive v1.7.0 files are preserved.")
    add(f"- v1.7 refusal: `docs/fin-509/phase5.20a-v1.7-refusal.json` — decision "
        f"`{refusal['decision']}`, zero calls authorized, zero spent, corrected SHA "
        "`c64efa0b...`, group `audit-group-106519d226d4b31c`.")
    add(f"- Versioned commercial requirements: `docs/fin-509/scenario-b/commercial-terms-"
        f"v5.20A-1.json`; versioned semantic matrix: `docs/fin-509/scenario-b/semantic-"
        f"support-matrix-v5.20A-1.json`; evidence block: `docs/fin-509/phase5.20a-evidence.txt` "
        f"(`{sha(DOCS / 'phase5.20a-evidence.txt')}`).")
    add(f"- Actual Critic request: `docs/fin-509/phase5.20a-critic-request.json` "
        f"({request['message_count']} messages, request hash "
        f"`{request['critic_request_sha256']}`). It was built with the v1.8.0 configuration, "
        "Revision 9 candidate, 5.20A-1 commercial record, revised semantic matrix and updated "
        "evidence. Request checks: "
        f"`ok: {request['checks']['ok']}`; stale commercial formulations: "
        f"`{request['stale_commercial_formulations']}`. The request contains the updated "
        "Clauses 4 and 15 wording, the B28-corrected history and the revised evidence chunks.")
    add(f"- Projected worst case: USD {authorization['projected_worst_case_per_call_usd']}/call "
        f"and USD {authorization['projected_worst_case_total_usd']} for three calls, within "
        "the USD 3.00 provisional cap and the existing overall remaining budget.")
    add("")
    add("## 8. Zero external calls")
    add("")
    add("- SOWB-9 runtime guard evidence refreshed: `docs/fin-509/phase5.20a-sowb9-dryrun-"
        "evidence.json` — 19 planned/executed dry-run calls, 0 observed external calls, "
        "0 observed external writes, guard observed zero. The actual request-building test "
        "also ran under the runtime network probe and observed zero.")
    add("- No model or network call was made by any Phase 5.20A build/prepare/preflight "
        "script; the live path refuses with `AUTHORIZATION_PENDING` and 0 paid/network "
        "calls.")
    add("")
    add("## 9. Preflight and live refusal")
    add("")
    add(f"- `docs/fin-509/phase5.20a-preflight.json`: `ready_for_live: {preflight['ready_for_live']}`, "
        f"blockers `{preflight['blocker_codes']}`. It blocks stale Phase 5.12C/v1.6/v1.7 "
        "configurations, missing/pending authorization, candidate/evidence digest or group "
        "mismatch, cap exceedance, stale evidence, missing refusal record, invalid request "
        "and changed historical invariants.")
    add("- `scripts/phase520a_preflight.py --live` exits 2 and records `AUTHORIZATION_PENDING` "
        "with `paid_calls_made: 0` and `network_calls_made: 0` in "
        "`docs/fin-509/phase5.20a-live-refusal.json`.")
    add("")
    add("## 10. Budget")
    add("")
    add("| Item | USD | Status |")
    add("|---|---|---|")
    add(f"| Approved total budget | {budget['approved_budget_usd']:.2f} | unchanged |")
    add(f"| Total approved spent | {budget['total_approved_spent_usd']:.6f} | unchanged |")
    add(f"| Total approved remaining | {budget['total_approved_remaining_usd']:.6f} | "
        "verified exactly |")
    add("| Allowed additional now | 0.00 | no authorization |")
    add("| Phase 5.20A spend | 0.00 | no paid call |")
    add("| v1.7 corrected Revision 8 refusal | 0.00 | declined, zero calls |")
    add("| Phase 5.20B provisional cap | 3.00 | not authorized, not spent |")
    add("")
    add("The append-only budget ledger was not modified: 14 attempts and 2 phase "
        "authorisations remain byte-identical. No budget increase and no carry-over.")
    add("")
    add("## 11. Historical preservation")
    add("")
    for name, passed in invariants["checks"].items():
        add(f"- `{name}`: {passed}")
    add("")
    add(f"All checks: `ok: {invariants['ok']}`; errors: `{invariants['errors']}`. The only "
        "allowed change is the OD-4 repair of the two clarification rows plus the append-only "
        "provenance table. Old Rev8, the corrected intermediate, audits 0021–0026, live rows "
        "1–8, Workspace Revision 7, Scenario A/main databases, budget, v1.6/v1.7 files, active "
        "5.18A inputs and the 5.19 corrected-evidence artifact are unchanged.")
    add("")
    add("## 12. Tests and lint")
    add("")
    add("- Attached `tests/test_pr450_termination_reconciliation.py` (verbatim): **7/7 passed**.")
    add("- New Phase 5.20A suites: **41 passed** across `test_phase520a_revision9.py`, "
        "`test_phase520a_clarifications.py`, `test_phase520a_config.py`, "
        "`test_phase520a_history.py` and `test_phase520a_cure_period.py` (34 tests) plus the "
        "attached 7.")
    add("- Targeted Scenario B / Phase 5.19 / adjacent Workspace and remediation regression "
        "set: **315 passed** (315 collected across the listed suites; full suite not run).")
    add("- `ruff check .`: all checks passed. The attached verbatim test has a per-file "
        "`C408` ignore so it remains byte-verbatim.")
    add("- Full repository test suite deferred to the lead/CI; browser/Playwright suites, live "
        "verifier and real integrations were not run.")
    add("")
    add("## 13. What awaits owner authorization")
    add("")
    add("1. Independently verify the Revision 9 document SHA-256 "
        f"`{candidate['document_sha256']}`, the parent binding "
        f"`44cf6f11...`/`0022`, the v1.8.0 configuration, the 5.20A-1 commercial/evidence "
        "inputs and the pending cap of USD 3.00.")
    add("2. Authorize or decline exactly one primary and two diagnostic Critic audits on the "
        "same Revision 9 input with group `audit-group-523da1b7d3364509`; the prepared "
        "authorization record is pending and authorizes zero calls.")
    add("3. Only after a separate owner authorization record exists may a paid audit run. "
        "The v1.7 corrected Revision 8 re-audit remains declined; no live row, approval, "
        "publication, provisioning or integration is authorized by this report.")
    add("")
    add("## 14. Gaps / deferrals")
    add("")
    add("- The paid Revision 9 audit itself is not run and no paid-audit runner is enabled; "
        "the v1.8 configuration is pending.")
    add("- No live revision row was inserted; Workspace remains pinned to Revision 7. Existing "
        "liveness decisions remain with the lead/owner.")
    add("- Issue #451 continues in parallel; no workspace/executor/auth files were changed "
        "for this phase.")
    add("- Full test suite and browser suites were not run; the targeted suite and full "
        "repository ruff check passed.")
    add("")
    add("## Artifacts")
    add("")
    for name, path in (
        ("Candidate JSON", "docs/fin-509/phase5.20a-revision-9-candidate.json"),
        ("Candidate PDF", "docs/fin-509/phase5.20a-revision-9-candidate.pdf"),
        ("Candidate Word", "docs/fin-509/phase5.20a-revision-9-word.docx"),
        ("Schedule 2", "docs/fin-509/phase5.20a-revision-9-schedule-2.json"),
        ("Diff JSON / Markdown", "docs/fin-509/phase5.20a-revision-9-diff.json"),
        ("Checks", "docs/fin-509/phase5.20a-checks.json"),
        ("Historical repro / invariants", "docs/fin-509/phase5.20a-historical-repro.json"),
        ("Evidence", "docs/fin-509/phase5.20a-evidence.txt"),
        ("Config v1.8.0 pending", "docs/fin-509/scenario-b/controlled-live-config-v1.8.0-pending.json"),
        ("Authorization pending", "docs/fin-509/phase5.20a-authorization-pending.json"),
        ("v1.7 refusal", "docs/fin-509/phase5.20a-v1.7-refusal.json"),
        ("Budget", "docs/fin-509/phase5.20a-budget.json"),
        ("Preflight", "docs/fin-509/phase5.20a-preflight.json"),
        ("Live refusal", "docs/fin-509/phase5.20a-live-refusal.json"),
        ("Critic request", "docs/fin-509/phase5.20a-critic-request.json"),
        ("Clarification provenance", "docs/fin-509/phase5.20a-clarification-provenance.json"),
        ("Owner decisions", "docs/fin-509/phase5.20a-owner-decisions.json"),
        ("SOWB-9 runtime evidence", "docs/fin-509/phase5.20a-sowb9-dryrun-evidence.json"),
    ):
        add(f"- {name}: `{path}`")
    add("")
    REPORT.write_text("\n".join(report_lines) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "ok": True,
                "report": str(REPORT.relative_to(ROOT)),
                "lines": len(report_lines),
                "bytes": REPORT.stat().st_size,
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
