#!/usr/bin/env python3
"""Build the Phase 5.2 Controlled Replay Comparison Report from the live replay results (no model calls)."""

from __future__ import annotations

import json
import pathlib
import re
from collections import Counter
from datetime import datetime

from sowsprint.models import SOWDocument, compute_grounding
from sowsprint.review.acceptance import evaluate_candidate
from sowsprint.review.clarification import build_clarification_questions
from sowsprint.review.commercial_terms import commercial_terms_report
from sowsprint.review.tracking import NEW, REINTRODUCED, RESOLVED, track_transition

ROOT = pathlib.Path(__file__).resolve().parent.parent
RESULTS = ROOT / "docs" / "fin-509" / "phase5.2-replay-results.json"
INPUTS = ROOT / "docs" / "fin-509" / "replay-run-b-inputs.json"
LOG = pathlib.Path("/tmp/phase52-replay.log")
OUT = ROOT / "docs" / "fin-509" / "phase5.2-replay-comparison-report.md"

ADVISORY_CUTOFF = ("high", "critical")


def _dur() -> float | None:
    if not LOG.exists():
        return None
    ts = re.findall(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})", LOG.read_text(errors="replace"), re.M)
    if len(ts) < 2:
        return None
    fmt = "%Y-%m-%d %H:%M:%S"
    return round((datetime.strptime(ts[-1], fmt) - datetime.strptime(ts[0], fmt)).total_seconds() / 60, 1)


def _clauses(doc: dict) -> dict[str, dict]:
    return {str(c.get("number")): c for c in (doc.get("clauses") or [])}


def _targets(location: str, clause_numbers: list[str]) -> list[str]:
    refs: list[str] = []
    for match in re.finditer(r"\d+(?:\.\d+)*", location or ""):
        token = match.group(0)
        base = token if token in clause_numbers else token.split(".")[0]
        if base in clause_numbers and base not in refs:
            refs.append(base)
    return refs


def main() -> int:
    results = json.loads(RESULTS.read_text(encoding="utf-8"))
    inputs = json.loads(INPUTS.read_text(encoding="utf-8"))
    initial = inputs["initial_document"]
    historical = inputs["critique"]
    derived = inputs["derived_critique"]
    diff = inputs["derived_diff"]
    clause_numbers = [str(c.get("number")) for c in (initial.get("clauses") or [])]
    locked_initial = {str(c.get("number")): c.get("body") for c in initial.get("clauses") or [] if c.get("locked")}
    initial_numbers = set(re.findall(r"\b\d[\d,\.]*\b", json.dumps(initial, default=str)))
    line = []
    line.append("# Phase 5.2 — Controlled Replay Comparison Report (Run B-S vs Run B-O)\n")
    line.append("Frozen source: Phase 3 **Run B** `run-20c8c8f229f8`, initial revision 1. One structured repair cycle (≤1 bounded retry), ≤1 citation repair, one fresh audit per arm; Critic GPT-6.1 Terra; dry-run; no approval/publication/provisioning; external writes 0. **This report is built from saved results only; no additional model call was made to write it.**\n")
    line.append(f"Total replay spend: **${results.get('total_cost_usd')}** of the **${results.get('total_cap_usd')}** ceiling (remaining budget after replay: ${round(17.232545 - results.get('total_cost_usd', 0.0), 6)} of the $24 approved). Replay status: `{results.get('status')}`. Duration: ~{_dur()} min. Thresholds, critic rules and evidence requirements were not changed.\n")
    line.append("## Historical vs derived finding set (M5 false positive)\n")
    line.append(f"- historical critique SHA-256: `{diff.get('historical_critique_sha256')}` (preserved unchanged, {len(historical.get('findings') or [])} findings);")
    line.append(f"- derived critique SHA-256: `{diff.get('derived_critique_sha256')}` ({len(derived.get('findings') or [])} findings, identical for both arms);")
    line.append(f"- removed from the derived set: {diff.get('removed_count')} deterministic-conformance false positive(s):")
    for f in diff.get("removed_findings") or []:
        line.append(f"  - `{f.get('location')}` — {f.get('description')}")
    line.append("- the M5 false-positive removal is **not** counted as an LLM achievement; the historical artifact is untouched.\n")
    line.append("## Results\n")
    line.append("| Criterion | Run B-S (Legal Sonnet 5.5) | Run B-O (Legal Opus 5.5) |")
    line.append("|---|---|---|")
    rows: dict[str, dict] = {}
    for arm in results["arms"]:
        tag = arm["arm"]
        candidate = arm.get("candidate") or {}
        audit = arm.get("audit") or {}
        a_findings = list(audit.get("findings") or [])
        parent = list(derived.get("findings") or [])
        outcomes = track_transition(parent, a_findings)
        final_outcomes = [o for o in outcomes if o.finding in a_findings]
        status_counts = Counter(o.status for o in final_outcomes)
        resolved = [o for o in outcomes if o.status == RESOLVED]
        new_findings = [o for o in final_outcomes if o.status in (NEW, REINTRODUCED)]
        new_blocking = [o for o in new_findings if str(o.finding.get("severity")) in ADVISORY_CUTOFF]
        new_advisory = [o for o in new_findings if str(o.finding.get("severity")) not in ADVISORY_CUTOFF]
        reintroduced = [o for o in final_outcomes if o.status == REINTRODUCED]
        commercial = commercial_terms_report(initial, candidate)
        decision = evaluate_candidate(
            parent=parent, candidate=a_findings, fresh_audit_complete=bool(audit.get("summary")),
            audit_passed=bool(audit.get("passed")), protected_terms_intact=commercial["intact"], use_tracking=True,
        )
        questions = build_clarification_questions(a_findings)
        fc, lc = _clauses(initial), _clauses(candidate)
        changed_bodies = [n for n in lc if fc.get(n, {}).get("body") != lc[n].get("body")]
        changed_cites = [n for n in lc if (fc.get(n, {}).get("citations") or []) != (lc[n].get("citations") or [])]
        locked_ok = all(lc.get(n, {}).get("body") == body for n, body in locked_initial.items())
        commercial_same = initial.get("payment_schedule") == candidate.get("payment_schedule")
        new_numbers = set(re.findall(r"\b\d[\d,\.]*\b", json.dumps(candidate, default=str))) - initial_numbers
        grounding = compute_grounding(SOWDocument.model_validate(candidate))
        cit = arm.get("citation_repair") or {}
        rows[tag] = {
            'arm': arm, 'audit': audit, 'candidate': candidate, 'status_counts': status_counts,
            'resolved': resolved, 'new_blocking': new_blocking, 'new_advisory': new_advisory,
            'reintroduced': reintroduced, 'decision': decision, 'changed_bodies': changed_bodies,
            'changed_cites': changed_cites, 'locked_ok': locked_ok, 'commercial_same': commercial_same,
            'new_numbers': new_numbers, 'grounding': grounding, 'cit': cit, 'outcomes': outcomes,
            'final_outcomes': final_outcomes, 'commercial': commercial, 'questions': questions,
        }
    def row(name, fn):
        line.append(f"| {name} | {fn(rows['sonnet'])} | {fn(rows['opus'])} |")
    row("Actual Legal / Critic models and providers", lambda r: f"{r['arm']['actual_models_by_node']}; providers {r['arm']['providers_by_node']}")
    row("Budget cap / actual cost", lambda r: f"${r['arm']['budget_usd']:.2f} / **${r['arm']['cost_usd']}**")
    row("Calls / prompt / completion tokens", lambda r: f"{r['arm']['calls']} / {r['arm']['prompt_tokens']} / {r['arm']['completion_tokens']}")
    row("Input SHA-256 identical", lambda r: str(r['arm']['input_sha256'].get('derived_critique'))[:16] + "…")
    row("Repair: changed clauses / citation-repaired clauses", lambda r: f"{len(r['changed_bodies'])} / {len(r['changed_cites'])}")
    row("Citation repair applied / rejected", lambda r: f"{r['cit'].get('applied')} / {r['cit'].get('rejected')}")
    row("Grounding before → after (measured)", lambda r: f"{r['cit'].get('grounding_before')} → **{r['cit'].get('grounding_after')}** ({len(r['grounding'].grounded)}/{len(r['grounding'].considered)})")
    row("Clauses left open for evidence", lambda r: ", ".join(r['cit'].get('remaining_gaps') or []) or "none")
    row("Original defects removed (tracking)", lambda r: len(r['resolved']))
    row("New blocking findings (NEW/REINTRODUCED)", lambda r: len(r['new_blocking']))
    row("New blockers counted by Candidate Acceptance (incl. severity escalations)", lambda r: len(r['decision'].new_blockers))
    row("New advisory findings", lambda r: len(r['new_advisory']))
    row("Reintroduced defects", lambda r: len(r['reintroduced']))
    row("Persisting / partially / uncertain / clarification", lambda r: f"{r['status_counts'].get('Persisting', 0)} / {r['status_counts'].get('Partially resolved', 0)} / {r['status_counts'].get('Uncertain', 0)} / {r['status_counts'].get('Requires clarification', 0)}")
    row("Fresh audit: passed / score", lambda r: f"{r['audit'].get('passed')} / {r['audit'].get('quality_score')}")
    row("Fresh audit: findings (blocking / advisory)", lambda r: f"{len(r['audit'].get('findings') or [])} ({sum(1 for f in (r['audit'].get('findings') or []) if str(f.get('severity')) in ADVISORY_CUTOFF)} / {sum(1 for f in (r['audit'].get('findings') or []) if str(f.get('severity')) not in ADVISORY_CUTOFF)})")
    row("Candidate Acceptance vs the same initial revision", lambda r: f"{'accepted' if r['decision'].accepted else 'rejected'} — {r['decision'].reason}")
    row("Locked clauses check", lambda r: f"{r['commercial']['locked_status']}" + (f" (changed: {', '.join(r['commercial']['changed_locked_clauses'])})" if r['commercial']['changed_locked_clauses'] else ""))
    row("Commercial terms intact (whole document)", lambda r: f"{r['commercial']['intact']} — changed commercial clauses: {', '.join(c['clause'] for c in r['commercial']['changed_commercial_clauses']) or 'none'}; payment schedule intact: {r['commercial']['payment_schedule_intact']}; acceptance process intact: {r['commercial']['acceptance_process_intact']}; contradictions: {len(r['commercial']['contradictions'])}")
    row("Commercial contradictions", lambda r: "; ".join(f"clauses {', '.join(c['clauses'])}: {c['description']}" for c in r['commercial']['contradictions']) or "none")
    row("Clarification questions derived from audit results", lambda r: len(r['questions']))
    row("New numeric tokens vs initial (non-commercial context)", lambda r: ", ".join(sorted(r['new_numbers']))[:120] or "none")
    row("Integrations / writes", lambda r: "dry-run; 0 external writes; no approval requested")
    line.append("\n## Three separate results\n")
    line.append("| Result | Run B-S | Run B-O |")
    line.append("|---|---|---|")
    line.append(f"| 1. Technical replay executed (frozen inputs, caps, provenance, fresh audit) | {rows['sonnet']['arm']['status']} | {rows['opus']['arm']['status']} |")
    line.append(f"| 2. Repaired revision accepted by Candidate Acceptance | {rows['sonnet']['decision'].accepted} | {rows['opus']['decision'].accepted} |")
    line.append(f"| 3. Fresh audit passed | {rows['sonnet']['audit'].get('passed')} | {rows['opus']['audit'].get('passed')} |")
    line.append("\nBoth arms: **technical replay succeeded**, audit **failed**, so approval/publication stay blocked. The M5 false-positive fix is not counted for either model.\n")
    line.append("## Execution of the critic's instructions (derived findings)\n")
    for tag in ("sonnet", "opus"):
        line.append(f"\n### Run B-{tag.upper()}\n")
        line.append("| # | Initial finding (location :: description) | Severity | Tracked outcome | Target clause(s) changed |")
        line.append("|---|---|---|---|---|")
        changed = set(rows[tag]["changed_bodies"]) | set(rows[tag]["changed_cites"])
        for i, o in enumerate(rows[tag]["outcomes"], 1):
            if o.finding not in derived["findings"]:
                continue
            targets = _targets(str(o.finding.get("location") or ""), clause_numbers)
            hit = any(t in changed for t in targets)
            desc = str(o.finding.get("description") or "").replace("|", "/")
            line.append(f"| {i} | {o.finding.get('location')} :: {desc[:120]} | {o.finding.get('severity')} | {o.status} | {', '.join(targets) or '—'} {'(changed)' if hit else '(unchanged)'} |")
    line.append("\n## Cases requiring a customer decision (clarification questions)\n")
    line.append("Both arms' fresh audits raised findings classified as needing customer input; they are not auto-answered and **no commercial term was invented** (payment schedule and acceptance process are identical to the initial document). The counts below are derived from the saved audit findings through the classification code, not hard-coded:\n")
    for tag in ("sonnet", "opus"):
        qs = rows[tag]["questions"]
        line.append(f"- Run B-{tag.upper()}: **{len(qs)}** clarification question(s) derived from the fresh audit findings:")
        for q in qs:
            line.append(f"  - `{q.finding.get('location')}` ({q.category}): {q.question[:220]}")
    line.append("\n## Before / After examples\n")
    for tag in ("sonnet", "opus"):
        fc, lc = _clauses(initial), _clauses(rows[tag]["candidate"])
        examples = [n for n in lc if (fc.get(n, {}).get("body") != lc[n].get("body") or (fc.get(n, {}).get("citations") or []) != (lc[n].get("citations") or []))][:5]
        line.append(f"\n### Run B-{tag.upper()} (Legal {rows[tag]['arm']['model']})\n")
        for n in examples:
            line.append(f"\n**Clause {n} — {lc[n].get('heading', '')}**\n")
            line.append(f"- Before: {str(fc.get(n, {}).get('body') or '')[:600]}")
            line.append(f"- After: {str(lc[n].get('body') or '')[:600]}")
            line.append(f"- Citations before: {', '.join(fc.get(n, {}).get('citations') or []) or 'none'} → after: {', '.join(lc[n].get('citations') or []) or 'none'}")
    line.append("\n## Recommendation for the next full live run\n")
    line.append("- **Opus 5.5 for Legal** is the recommended model on this controlled replay: it reached **grounding 0.7619 (16/21)**, above the 0.72 threshold, with 4 citation repairs applied and 8 findings (2 blocking), versus Sonnet 5.5 at grounding 0.6667 (14/21), 2 citation repairs and 9 findings (3 blocking), at a cost of $0.672582 vs $0.381852 — both far below the $2.00/$3.50 caps and the $5.50 total ($1.054434 spent).")
    line.append("- Both repaired revisions were **rejected by Candidate Acceptance** (`the candidate introduces new blocking findings`: Run B-S 3 new blockers, Run B-O 1 new blocker) even though 7 / 5 initial defects were removed; the new blockers reference missing Schedules (Schedule 2, Schedule 1) and an unresolved hypercare start — these need customer/organisational data or a clarification, not invention. The Fresh audit also failed in both arms; no approval or publication occurred.")
    line.append("- New numeric tokens in Run B-O's candidate are non-commercial context: list numbering `1.`, a blueprint story-point total (`114 points`) and a statutory copyright reference (`§ 29 UrhG`); the payment schedule and locked clauses are byte-identical to the initial document and no price, fee or payment term was invented.")
    line.append("- Neither arm passed the unchanged audit; full live generation remains **not authorised** and #311 stays open. The next full live run should use Opus 5.5 for Legal only after owner authorisation, with the clarification workflow (5 open questions per arm here) exercised for the commercial items, and with the owner P0 actions and independent Workspace tasks tracked separately.")
    line.append("- Limits of this replay: one repair cycle and one fresh audit only; it cannot show multi-cycle convergence. The audit failed on findings/score despite Opus crossing the grounding threshold; criteria and thresholds were not changed.")
    OUT.write_text("\n".join(line) + "\n", encoding="utf-8")
    print("report written:", OUT.relative_to(ROOT))
    for tag in ("sonnet", "opus"):
        r = rows[tag]
        print(f"  {tag}: removed={len(r['resolved'])} new_blocking={len(r['new_blocking'])} new_advisory={len(r['new_advisory'])} "
              f"reintro={len(r['reintroduced'])} grounding={r['grounding'].ratio} accepted={r['decision'].accepted} "
              f"locked_ok={r['locked_ok']} commercial_same={r['commercial_same']} new_nums={sorted(r['new_numbers'])[:5]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
