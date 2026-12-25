"""Phase 5.9C4 evidence-completeness checks and the offline audit-cost estimate.

All corpus access is local: the bundled corpus and ``data/corpus/*.json`` are read
from disk, chunked deterministically and never embedded or sent to a provider.
The search for EU AI Act and German works-council sources is reported explicitly,
including what is absent.
"""

from __future__ import annotations

import copy
from collections.abc import Mapping, Sequence
from functools import lru_cache
from typing import Any

from ..models import RetrievedChunk
from .citations import CitationEdit, parse_evidence, validate_citation_edit
from .clause_templates import AI_ACT_SOURCE_GROUPS

APPROVED_BUDGET_USD = 24.0
APPROVED_SPENT_USD = 13.567257
APPROVED_REMAINING_USD = 10.432743
BUDGET_BASIS = (
    "Approved budget $24.00; prior spend $6.767455 (Phase 3/4 Run C+D) + $1.054434 (Phase 5.2 replay) + "
    "$1.997427 (Phase 5.4 initial run) + $2.025243 (Phase 5.5B) + $0.862066 (Phase 5.6B) + $0.860632 (Phase 5.7B)."
)
REFERENCE_CRITIC_PROMPT_TOKENS = 36_196
REFERENCE_CRITIC_COMPLETION_TOKENS = 2_542
CRITIC_MAX_TOKENS = 12_000
CRITIC_MODEL = "gpt-6.1-terra"

WORKS_COUNCIL_TERMS = (
    "works council",
    "works-council",
    "betriebsrat",
    "co-determination",
    "employee monitoring",
    "small-cell",
)


@lru_cache(maxsize=1)
def _cached_entries() -> tuple[dict[str, Any], ...]:
    from ..rag.corpus_data import CORPUS
    from ..rag.ingest import load_corpus_from_directory

    return (*CORPUS, *load_corpus_from_directory())


@lru_cache(maxsize=1)
def _cached_payloads() -> tuple[Any, ...]:
    from ..rag.ingest import build_payloads

    built = build_payloads(entries=list(_cached_entries()))
    return tuple(payload for payload, _chunk in built)


def local_corpus_entries() -> list[dict[str, Any]]:
    return [dict(entry) for entry in _cached_entries()]


def local_payloads() -> list[Any]:
    return list(_cached_payloads())


def payload_map() -> dict[str, Any]:
    return {payload.chunk_id: payload for payload in _cached_payloads()}


def build_evidence_block(ids: Sequence[str], *, payloads: Mapping[str, Any] | None = None) -> str:
    """Render the retrieved chunks in the exact block format used by the Critic prompt."""
    mapping = payloads or payload_map()
    blocks: list[str] = []
    for index, source_id in enumerate(ids, start=1):
        payload = mapping.get(str(source_id))
        if payload is None:
            raise ValueError(f"retrieved evidence id {source_id!r} is not present in the local corpus chunks")
        chunk = RetrievedChunk(
            chunk_id=payload.chunk_id,
            text=payload.text,
            source=payload.source,
            jurisdiction=payload.jurisdiction,
            citation=payload.citation,
        )
        blocks.append(chunk.to_context_block(index))
    return "\n\n".join(blocks)


def ai_act_groups(entries: Sequence[Mapping[str, Any]] | None = None) -> list[dict[str, Any]]:
    """Group the locally bundled EU AI Act chunks by source entry title."""
    from ..rag.ingest import build_payloads

    selected = [
        dict(entry)
        for entry in (entries or local_corpus_entries())
        if str(entry.get("id") or "").startswith("eu-ai-act")
    ]
    built = build_payloads(entries=selected)
    grouped: dict[str, list[str]] = {}
    for payload, _chunk in built:
        grouped.setdefault(str(payload.title), []).append(str(payload.chunk_id))
    return [{"title": title, "ids": ids} for title, ids in grouped.items()]


def works_council_search(entries: Sequence[Mapping[str, Any]] | None = None) -> dict[str, Any]:
    all_entries = list(entries or local_corpus_entries())
    hits: list[dict[str, Any]] = []
    for entry in all_entries:
        text = f"{entry.get('title', '')} {entry.get('text', '')}".lower()
        matched = [term for term in WORKS_COUNCIL_TERMS if term in text]
        if matched:
            hits.append({"id": entry.get("id"), "title": entry.get("title"), "terms": matched})
    return {
        "available": bool(hits),
        "searched_terms": list(WORKS_COUNCIL_TERMS),
        "hits": hits,
        "gap": (
            "No German works-council (Betriebsrat), co-determination, employee-monitoring or small-cell "
            "suppression source exists in the local corpus. Clause 13.5 therefore relies on Customer-supplied "
            "evidence or a recorded decision; no citation is invented."
            if not hits
            else "Related source(s) found; applicability still requires review."
        ),
    }


def _verify_source_support(
    *,
    document: Mapping[str, Any],
    source_id: str,
    clause_number: str,
    claim_text: str,
) -> dict[str, Any]:
    payload = payload_map().get(source_id)
    if payload is None:
        return {"verified": False, "reason": f"source {source_id} is not in the local corpus", "source_id": source_id}
    evidence = build_evidence_block([source_id])
    sources = parse_evidence(evidence)
    candidate = copy.deepcopy(dict(document))
    ids = [str(item) for item in candidate.get("retrieved_evidence_ids") or []]
    if source_id not in ids:
        ids.append(source_id)
    candidate["retrieved_evidence_ids"] = ids
    verdict = validate_citation_edit(
        candidate,
        CitationEdit(
            finding_id=f"phase59-{source_id}",
            target_clause_id=clause_number,
            claim_text=claim_text,
            source_ids=(source_id,),
            support_text="",
        ),
        sources,
    )
    return {
        "source_id": source_id,
        "clause": clause_number,
        "verified": bool(verdict.verified),
        "reason": verdict.reason,
        "source_title": payload.title,
        "source_excerpt": str(payload.text)[:500],
    }


def evidence_completeness_report(
    *,
    parent_document: Mapping[str, Any],
    reference_document: Mapping[str, Any],
    candidate_document: Mapping[str, Any],
    parent_audit: Mapping[str, Any],
    reference_audit: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    groups = ai_act_groups()
    ai_ids = [str(source_id) for group in groups for source_id in group["ids"]]
    rev1_ids = {str(item) for item in parent_document.get("retrieved_evidence_ids") or []}
    rev4_ids = {str(item) for item in reference_document.get("retrieved_evidence_ids") or []}
    rev5_ids = {str(item) for item in candidate_document.get("retrieved_evidence_ids") or []}
    clause15 = next(
        (clause for clause in candidate_document.get("clauses") or [] if str(clause.get("number")) == "15"),
        {},
    )
    clause14 = next(
        (clause for clause in candidate_document.get("clauses") or [] if str(clause.get("number")) == "14"),
        {},
    )
    group_ids = [item["ids"] for item in groups]
    expected_groups = [item["ids"] for item in AI_ACT_SOURCE_GROUPS]
    declared_matches_corpus = group_ids == expected_groups

    clause14_verification = _verify_source_support(
        document=candidate_document,
        source_id="44eac8566c68",
        clause_number="14",
        claim_text=str(clause14.get("body") or ""),
    )
    clause15_verification = _verify_source_support(
        document=candidate_document,
        source_id="259c8c06b6f5",
        clause_number="15",
        claim_text=str(clause15.get("body") or ""),
    )
    works = works_council_search()
    return {
        "rules_version": "5.9C4-1",
        "degraded_revision_1_audit": {
            "degraded": bool(parent_audit.get("degraded")),
            "degradation_reason": str(parent_audit.get("degradation_reason") or ""),
            "reference_audit_degraded": bool((reference_audit or {}).get("degraded")),
        },
        "eu_ai_act": {
            "available_in_local_corpus": bool(groups),
            "entries": groups,
            "chunk_count": len(ai_ids),
            "retrieved_in_revision_1": sorted(set(ai_ids) & rev1_ids),
            "retrieved_in_revision_4": sorted(set(ai_ids) & rev4_ids),
            "retrieved_in_revision_5_candidate": sorted(set(ai_ids) & rev5_ids),
            "cited_by_clause_15_candidate": [str(item) for item in clause15.get("citations") or []],
            "declared_source_groups_match_corpus": declared_matches_corpus,
            "conclusion": (
                "The local corpus contains EU AI Act passages; the degraded Revision 1 audit lacked them because "
                "they were not in that retrieval set, not because the corpus has no EU AI Act source. The candidate "
                "adds the inspected passages to the retrieved set and records the remaining classification gap."
            ),
        },
        "german_works_council": {
            **works,
            "conclusion": (
                "The Revision 1 degradation reason also cited the absence of a German works-council source. That "
                "absence is a genuine corpus gap, not a retrieval omission: no local passage was found and no "
                "citation was invented."
            ),
        },
        "source_verification": {
            "clause_14": clause14_verification,
            "clause_15": clause15_verification,
        },
        "remaining_evidence_gaps": [
            "German works-council consultation / recorded decision under Clause 13.5: no local source.",
            "AI Act risk classification for the planning-prediction use case: story AI-1 assessment outstanding.",
            "AI Act conformity evidence for Articles 9–15 beyond the available corpus passages: provider evidence required.",
            "Article 30 records-of-processing register and retention schedule: no supporting passage.",
            "Financial reporting controls, warranty and governing-law passages: no supporting passage.",
        ],
    }


def estimate_one_fresh_audit(
    *,
    reference_document: Mapping[str, Any],
    reference_evidence_block: str,
    candidate_document: Mapping[str, Any],
    candidate_evidence_block: str,
    blueprint: Mapping[str, Any],
) -> dict[str, Any]:
    """Estimate one Critic call for the candidate using saved actual token usage and max_tokens."""
    from ..agents.nodes import _required_clause_headings
    from ..agents.prompts import build_critic_messages
    from ..telemetry.pricing import lookup
    from ..telemetry.tracker import estimate_tokens

    required = _required_clause_headings("EU")
    reference_messages = build_critic_messages(
        dict(reference_document),
        reference_evidence_block,
        "EU",
        blueprint=dict(blueprint),
        attempt=0,
        required_clauses=required,
    )
    candidate_messages = build_critic_messages(
        dict(candidate_document),
        candidate_evidence_block,
        "EU",
        blueprint=dict(blueprint),
        attempt=0,
        required_clauses=required,
    )
    reference_chars = len("\n".join(message.content for message in reference_messages))
    candidate_chars = len("\n".join(message.content for message in candidate_messages))
    calibrated_prompt_tokens = round(
        REFERENCE_CRITIC_PROMPT_TOKENS * candidate_chars / max(1, reference_chars)
    )
    price = lookup(CRITIC_MODEL)
    worst_case_usd = price.cost(calibrated_prompt_tokens, CRITIC_MAX_TOKENS)
    expected_usd = price.cost(calibrated_prompt_tokens, REFERENCE_CRITIC_COMPLETION_TOKENS)
    return {
        "rules_version": "5.9E-audit-cost-1",
        "scope": "one fresh full Critic audit of prepared Revision 5; no Legal repair/citation-repair call included",
        "live_call_made": False,
        "model": CRITIC_MODEL,
        "provider": price.provider,
        "price_book_usd_per_mtok": {
            "input": price.input_per_mtok,
            "output": price.output_per_mtok,
        },
        "prompt": {
            "anchor_revision": 4,
            "anchor_actual_prompt_tokens": REFERENCE_CRITIC_PROMPT_TOKENS,
            "anchor_actual_completion_tokens": REFERENCE_CRITIC_COMPLETION_TOKENS,
            "reconstructed_anchor_prompt_characters": reference_chars,
            "candidate_prompt_characters": candidate_chars,
            "calibrated_candidate_prompt_tokens": calibrated_prompt_tokens,
            "raw_char_estimator_tokens": estimate_tokens(
                "\n".join(message.content for message in candidate_messages)
            ),
            "method": (
                "Candidate prompt characters are scaled by the saved actual Revision 4 Critic prompt token count; "
                "the Revision 4 prompt is reconstructed from the saved document, retrieved evidence block and "
                "blueprint. The saved Phase 5.7B log records max_tokens=12000 for the Critic."
            ),
        },
        "max_tokens": CRITIC_MAX_TOKENS,
        "expected_completion_tokens": REFERENCE_CRITIC_COMPLETION_TOKENS,
        "estimate_usd": round(expected_usd, 6),
        "worst_case_usd": round(worst_case_usd, 6),
        "budget": {
            "approved_usd": APPROVED_BUDGET_USD,
            "spent_usd": APPROVED_SPENT_USD,
            "remaining_usd": APPROVED_REMAINING_USD,
            "headroom_after_worst_case_usd": round(APPROVED_REMAINING_USD - worst_case_usd, 6),
            "basis": BUDGET_BASIS,
            "phase_5_9_spend_usd": 0.0,
        },
    }


__all__ = [
    "APPROVED_BUDGET_USD",
    "APPROVED_REMAINING_USD",
    "APPROVED_SPENT_USD",
    "ai_act_groups",
    "build_evidence_block",
    "estimate_one_fresh_audit",
    "evidence_completeness_report",
    "local_corpus_entries",
    "local_payloads",
    "payload_map",
    "works_council_search",
]
