#!/usr/bin/env python3
"""Evaluate the Phase 5.20A1 corrected-Revision-9 preflight gate.

Offline only. The corrected build is pending owner authorization and must refuse
the live path. ``--live`` never calls a model; it records the refusal with zero
paid/network calls.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sys
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.review import scenario_b_clause_uniqueness as numbering  # noqa: E402
from sowsprint.review import scenario_b_correction as correction  # noqa: E402
from sowsprint.review import scenario_b_revision9_a1 as a1  # noqa: E402
from sowsprint.review import scenario_b_revision9_a1_preflight as preflight_mod  # noqa: E402
from sowsprint.review.scenario_b_fixtures import canonical_digest  # noqa: E402

DOCS = ROOT / "docs" / "fin-509"
FIXTURES = DOCS / "scenario-b"
CANDIDATE = DOCS / "phase5.20a1-revision-9-candidate.json"
EVIDENCE = DOCS / "phase5.20a1-evidence.txt"
CHECKS = DOCS / "phase5.20a1-checks.json"
HISTORICAL = DOCS / "phase5.20a1-historical-repro.json"
REQUEST = DOCS / "phase5.20a1-critic-request.json"
AUTH = DOCS / "phase5.20a1-authorization-pending.json"
CONFIG = FIXTURES / "controlled-live-config-v1.9.0-pending.json"
LEDGER = DOCS / "phase5.12b-budget.json"
PREFLIGHT = DOCS / "phase5.20a1-preflight.json"
LIVE_REFUSAL = DOCS / "phase5.20a1-live-refusal.json"


def read(path: pathlib.Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def sha_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _artifact_consistency(
    candidate: dict[str, Any], request_artifact: dict[str, Any]
) -> dict[str, Any]:
    document = candidate["document"]
    pdf_path = ROOT / candidate["pdf"]["path"]
    word_path = ROOT / candidate["word_surface"]["path"]
    pdf_sha_ok = sha_file(pdf_path) == candidate["pdf"]["sha256"]
    word_sha_ok = sha_file(word_path) == candidate["word_surface"]["sha256"]
    document_sha_ok = canonical_digest(document) == candidate["document_sha256"]
    try:
        from pypdf import PdfReader
    except ImportError:
        pdf_text = str(candidate["pdf"].get("text") or "")
        pdf_extracted = False
    else:
        pdf_text = " ".join(
            page.extract_text() or "" for page in PdfReader(pdf_path).pages
        )
        pdf_extracted = True
    try:
        word_text = correction.read_docx_text(word_path)
        word_read = True
    except Exception:
        word_text = ""
        word_read = False
    request_text = "\n".join(
        str(message.get("content") or "")
        for message in (request_artifact.get("request") or {}).get("messages") or []
    )
    pdf_numbering = numbering.check_rendered_numbering(document, pdf_text, label="pdf")
    word_numbering = numbering.check_rendered_numbering(document, word_text, label="docx")
    request_numbering = numbering.check_rendered_numbering(
        document, request_text, label="critic_request"
    )
    pdf_clause5 = numbering.clause_5_consistency(pdf_text)
    word_clause5 = numbering.clause_5_consistency(word_text)
    request_clause5 = numbering.clause_5_consistency(request_text)
    checks = {
        "json_document_sha": document_sha_ok,
        "pdf_file_sha": pdf_sha_ok,
        "word_file_sha": word_sha_ok,
        "pdf_text_extracted": pdf_extracted,
        "word_text_read": word_read,
        "pdf_numbering_unique": pdf_numbering["ok"],
        "word_numbering_unique": word_numbering["ok"],
        "request_numbering_unique": request_numbering["ok"],
        "pdf_clause_5": pdf_clause5["ok"],
        "word_clause_5": word_clause5["ok"],
        "request_clause_5": request_clause5["ok"],
        "request_hash": request_artifact.get("critic_request_sha256")
        == a1.request_sha(request_artifact.get("request") or {}),
    }
    return {
        "ok": all(checks.values()),
        "checks": checks,
        "pdf_numbering": pdf_numbering,
        "word_numbering": word_numbering,
        "request_numbering": request_numbering,
    }


def evaluate() -> tuple[dict[str, Any], dict[str, Any]]:
    config = read(CONFIG)
    authorization = read(AUTH)
    ledger = read(LEDGER)
    candidate = read(CANDIDATE)
    checks = read(CHECKS)
    historical = read(HISTORICAL)
    request_artifact = read(REQUEST)
    inputs = a1.build_inputs(config_path=CONFIG)
    document = candidate["document"]
    evidence = EVIDENCE.read_text(encoding="utf-8")
    _prepared, prepared_request = a1.build_critic_request(inputs, document, evidence)
    snapshot = a1.snapshot_for_current(inputs, document, evidence)
    frozen = request_artifact["critic_request_sha256"]
    hash_check = a1.verify_prepared_request(prepared_request, frozen)
    pre_call = a1.verify_pre_call(prepared_request, frozen, config=config)
    prepared_request_check = {
        **hash_check,
        "pre_call": pre_call,
        "ok": bool(hash_check["ok"] and pre_call["ok"]),
        "request": {
            "ok": bool(hash_check["ok"] and pre_call["ok"]),
            "sha256": frozen,
            "frozen_sha256": frozen,
        },
        "critic_request": {
            "ok": bool(hash_check["ok"] and pre_call["ok"]),
            "sha256": frozen,
            "frozen_sha256": frozen,
        },
    }
    artifact_consistency = _artifact_consistency(candidate, request_artifact)
    result = preflight_mod.evaluate_preflight(
        config=config,
        authorization=authorization,
        ledger=ledger,
        candidate=candidate,
        candidate_document_sha256=candidate["document_sha256"],
        candidate_file_sha256=sha_file(CANDIDATE),
        evidence_sha256=sha_file(EVIDENCE),
        expected_audit_group_id=(config.get("live_authorisation") or {}).get(
            "audit_group_id"
        ),
        snapshot_digest=snapshot.get("digest"),
        checks=checks,
        historical=historical,
        request_artifact=request_artifact,
        request_check=request_artifact.get("checks"),
        prepared_request_check=prepared_request_check,
        artifact_consistency_check=artifact_consistency,
        projected_worst_case_total_usd=authorization.get(
            "projected_worst_case_total_usd"
        ),
        projected_worst_case_per_call_usd=authorization.get(
            "projected_worst_case_per_call_usd"
        ),
    )
    result.update(
        {
            "generated_at_utc": a1.FIXED_GENERATED_AT,
            "build_id": candidate.get("build_id"),
            "document_sha256": candidate["document_sha256"],
            "snapshot_digest": snapshot.get("digest"),
            "audit_group_id": (config.get("live_authorisation") or {}).get(
                "audit_group_id"
            ),
            "candidate_binding": {
                "path": str(CANDIDATE.relative_to(ROOT)),
                "sha256": sha_file(CANDIDATE),
            },
            "config_binding": {
                "path": str(CONFIG.relative_to(ROOT)),
                "sha256": sha_file(CONFIG),
            },
            "evidence_binding": {
                "path": str(EVIDENCE.relative_to(ROOT)),
                "sha256": sha_file(EVIDENCE),
            },
            "request_binding": {
                "path": str(REQUEST.relative_to(ROOT)),
                "sha256": sha_file(REQUEST),
            },
            "prepared_request_check": {
                **prepared_request_check,
                "pre_call": pre_call,
            },
            "note": (
                "No paid call, audit, audit-trail entry, live revision row, approval, "
                "publication, provisioning or external write is made. The configured "
                "group is pre-assigned but zero calls are authorized while pending."
            ),
        }
    )
    return result, prepared_request_check


def write_json(path: pathlib.Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--live",
        action="store_true",
        help="request the paid live path; refused while authorization is pending",
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="refresh phase5.20a1-preflight.json with the evaluated result",
    )
    args = parser.parse_args()
    result, _prepared_check = evaluate()
    if args.write:
        write_json(PREFLIGHT, result)
    if args.live:
        try:
            preflight_mod.assert_live_allowed(result)
        except preflight_mod.LiveCallRefused as exc:
            refusal = {
                "phase": preflight_mod.PHASE,
                "generated_at_utc": a1.FIXED_GENERATED_AT,
                "live_path": "--live",
                "refused": True,
                "ready_for_live": False,
                "build_id": result.get("build_id"),
                "document_sha256": result.get("document_sha256"),
                "snapshot_digest": result.get("snapshot_digest"),
                "audit_group_id": result.get("audit_group_id"),
                "blocker_codes": result["blocker_codes"],
                "blockers": result["blockers"],
                "exception": str(exc),
                "paid_calls_made": 0,
                "network_calls_made": 0,
                "audit_trail_entries_added": 0,
                "live_store_revision_rows_added": 0,
                "note": (
                    "The --live path refuses while the corrected Revision 9 build 5.20A1 "
                    "authorization is pending. No paid or network call is attempted; "
                    "zero calls are authorized now."
                ),
            }
            write_json(LIVE_REFUSAL, refusal)
            print(json.dumps(refusal, indent=2, sort_keys=True))
            return 2
        print(
            json.dumps(
                {
                    "phase": preflight_mod.PHASE,
                    "live_path": "--live",
                    "refused": True,
                    "reason": "no live runner is implemented in Phase 5.20A1",
                },
                indent=2,
                sort_keys=True,
            )
        )
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if not result["blocked"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
