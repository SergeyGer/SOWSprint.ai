"""Phase 5.10A evidence preparation for the Revision 5 audit.

This module adds the verified official sources for the remaining evidence gaps to the
local approved corpus and deterministically binds them to Revision 5.  It does not
change the commercial terms, the Phase 5.8B severity rules, the grounding formula or
Candidate Acceptance.  The original Phase 5.9 artifact is read-only.

Sources added (all official, provenance recorded in the corpus JSON):

* German Betriebsverfassungsgesetz § 87 (in particular § 87 Abs. 1 Nr. 6), from
  gesetze-im-internet.de;
* GDPR Article 30 (records of processing activities), official consolidated English
  text from the EU Publications Office;
* GDPR Article 5(1)(e) and 5(2) (storage limitation and accountability), same source;
* Rome I Article 3 (freedom of choice of law), official consolidated English text.

Financial-reporting (HGB §§ 238, 257) and warranty (BGB §§ 434, 437, 634, 634a)
sources were checked but not added: the former do not support the platform's
reconciliation controls, and the latter require a qualified legal assessment of the
contractual 90-day period and statutory limitation.  Those gaps remain explicit.
"""

from __future__ import annotations

import copy
import hashlib
import json
from collections.abc import Mapping, Sequence
from functools import lru_cache
from typing import Any

from ..config import CORPUS_DIR
from ..rag.ingest import build_payloads
from ..review.citations import parse_evidence
from .clause_templates import AI_ACT_SOURCE_GROUPS, LIABILITY_CONFIRMATION_MARKER
from .phase59 import build_owner_decision_ledger

PHASE510_RULES_VERSION = "5.10A-E-1"
OFFICIAL_SOURCES_FILE = CORPUS_DIR / "phase510_official_sources.json"
OFFICIAL_SOURCE_ENTRY_IDS = (
    "de-betrvg-87-works-council",
    "eu-gdpr-article-30-records-of-processing",
    "eu-gdpr-article-5-storage-limitation",
    "eu-rome-i-article-3-freedom-of-choice",
)

#: Sources checked for the remaining gaps and deliberately not added.  The hashes are
#: of the official page bytes retrieved on 2026-12-25.
CHECKED_NOT_ADDED: tuple[dict[str, Any], ...] = (
    {
        "citation": "HGB § 238 (Buchführungspflicht)",
        "url": "https://www.gesetze-im-internet.de/hgb/__238.html",
        "official_document_sha256": "8bc0cbb5876ed83351502f0179867740ba99fcae8b6cbbe64a759c6c3683e1ad",
        "applicability": (
            "A merchant's bookkeeping duty. It does not prescribe the platform's monthly reconciliation, "
            "variance reporting, audit trail or export reproducibility. Not added; financial-reporting "
            "controls remain an explicit evidence gap."
        ),
    },
    {
        "citation": "HGB § 257 (Aufbewahrung von Unterlagen)",
        "url": "https://www.gesetze-im-internet.de/hgb/__257.html",
        "official_document_sha256": "87f4548609435a1a91dbe5ed5537ff7ca23e13a11d2d6b139a2896f55ee6703e",
        "applicability": (
            "Retention of a merchant's accounting records, not a technical retention schedule for the "
            "personal-data categories in Clause 14.3. Not added."
        ),
    },
    {
        "citation": "BGB § 434 (Sachmangel) and § 437 (Rechte des Käufers bei Mängeln)",
        "url": "https://www.gesetze-im-internet.de/bgb/__434.html",
        "official_document_sha256": "faad0a4fe9416ebe152f8b74275873a0471d31d238cdd4a8b827713546e60e40",
        "related_document_sha256": {
            "BGB § 437": "8d49d308e182750f1d3063e0c238931cdb5924b1b8925ea705b2df6447e983a6"
        },
        "applicability": (
            "Statutory sale-law defect provisions. Clause 21 is a contractual services warranty with a "
            "90-day period and bespoke remedy times; its relationship to statutory rules requires qualified "
            "legal review. Not added; warranty gap remains."
        ),
    },
    {
        "citation": "BGB §§ 634, 634a (Rechte des Bestellers bei Mängeln; Verjährung)",
        "url": "https://www.gesetze-im-internet.de/bgb/__634.html",
        "official_document_sha256": "3f1fe1c2460bd76c30a84ddc0ba1dc9c026adf3f4f05ac5213d0e5d589c0b742",
        "related_document_sha256": {
            "BGB § 634a": "0e15305bfb2b14fb87b0b21766d58a7612ee1322de2f25a951d1ba24c274aa32"
        },
        "applicability": (
            "Work-contract defect rights and limitation periods. Whether the delivered software is a Werk and "
            "whether the 90-day period is enforceable against the statutory period is a legal question; no "
            "citation was added to avoid asserting an unverified legal conclusion."
        ),
    },
)


def _sha(value: object) -> str:
    if isinstance(value, str):
        material = value
    else:
        material = json.dumps(
            value, sort_keys=True, separators=(",", ":"), default=str, ensure_ascii=False
        )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


@lru_cache(maxsize=1)
def official_source_entries() -> tuple[dict[str, Any], ...]:
    if not OFFICIAL_SOURCES_FILE.is_file():
        raise FileNotFoundError(
            f"Phase 5.10 official source file is missing: {OFFICIAL_SOURCES_FILE}"
        )
    payload = json.loads(OFFICIAL_SOURCES_FILE.read_text(encoding="utf-8"))
    if not isinstance(payload, list):
        raise ValueError("Phase 5.10 official source file must contain a list")
    entries = tuple(dict(item) for item in payload if isinstance(item, dict))
    ids = {str(item.get("id")) for item in entries}
    missing = set(OFFICIAL_SOURCE_ENTRY_IDS) - ids
    if missing:
        raise ValueError(
            "Phase 5.10 official source entries missing: " + ", ".join(sorted(missing))
        )
    return entries


@lru_cache(maxsize=1)
def official_payloads() -> tuple[Any, ...]:
    built = build_payloads(entries=list(official_source_entries()))
    return tuple(payload for payload, _chunk in built)


def _payloads_for(entry_id: str) -> list[Any]:
    return [payload for payload in official_payloads() if payload.parent_id == entry_id]


def _find_chunk(entry_id: str, *phrases: str) -> str:
    matches = [
        payload.chunk_id
        for payload in _payloads_for(entry_id)
        if all(phrase.casefold() in payload.text.casefold() for phrase in phrases)
    ]
    if len(matches) != 1:
        raise ValueError(
            f"expected exactly one chunk for {entry_id!r} containing {phrases!r}; found {matches!r}"
        )
    return matches[0]


@lru_cache(maxsize=1)
def phase510_source_chunks() -> dict[str, dict[str, Any]]:
    """Resolve the relevant citation chunks for the four official sources by content."""
    works_german = _find_chunk(
        "de-betrvg-87-works-council",
        "Einführung und Anwendung von technischen Einrichtungen",
        "überwachen",
    )
    works_english = _find_chunk(
        "de-betrvg-87-works-council", "Unofficial English working translation"
    )
    works_intro = _find_chunk(
        "de-betrvg-87-works-council", "Betriebsverfassungsgesetz (BetrVG) § 87"
    )
    art30_controller = _find_chunk(
        "eu-gdpr-article-30-records-of-processing",
        "Each controller",
        "record of processing activities",
    )
    art30_processor = _find_chunk(
        "eu-gdpr-article-30-records-of-processing", "Each processor", "record of all categories"
    )
    art30_erasure = _find_chunk(
        "eu-gdpr-article-30-records-of-processing", "envisaged time limits for erasure"
    )
    art30_writing = _find_chunk(
        "eu-gdpr-article-30-records-of-processing", "in writing, including in electronic form"
    )
    art5_storage = _find_chunk(
        "eu-gdpr-article-5-storage-limitation", "no longer than is necessary", "storage limitation"
    )
    art5_accountability = _find_chunk("eu-gdpr-article-5-storage-limitation", "accountability")
    rome_choice = _find_chunk(
        "eu-rome-i-article-3-freedom-of-choice",
        "A contract shall be governed by the law chosen by the parties",
    )
    rome_mandatory = _find_chunk(
        "eu-rome-i-article-3-freedom-of-choice",
        "cannot be derogated from by agreement",
        "provisions of the law of that other country",
    )
    rome_community = _find_chunk(
        "eu-rome-i-article-3-freedom-of-choice", "provisions of Community law"
    )
    return {
        "german_works_council": {
            "entry_id": "de-betrvg-87-works-council",
            "all_ids": [works_intro, works_german, works_english],
            "citation_ids": [works_german, works_english],
            "clauses": ["13"],
            "official_url": "https://www.gesetze-im-internet.de/betrvg/__87.html",
            "official_document_sha256": "ef85be7c7beeba19973df99c888fca70ade1fb511f3d4e900c31304ebaf3ec8d",
            "official_citation": "BetrVG § 87 Abs. 1 Nr. 6",
        },
        "gdpr_article_30": {
            "entry_id": "eu-gdpr-article-30-records-of-processing",
            "all_ids": [art30_controller, art30_processor, art30_erasure, art30_writing],
            "citation_ids": [art30_controller, art30_processor],
            "clauses": ["14"],
            "official_url": "https://eur-lex.europa.eu/eli/reg/2016/679",
            "official_document_sha256": "a681ff22f32f125749af6e96947224369efc132edb8a95b12637e357df1056de",
            "official_citation": "Regulation (EU) 2016/679, Article 30",
        },
        "gdpr_article_5_retention": {
            "entry_id": "eu-gdpr-article-5-storage-limitation",
            "all_ids": [art5_storage, art5_accountability],
            "citation_ids": [art5_storage, art5_accountability],
            "clauses": ["14"],
            "official_url": "https://eur-lex.europa.eu/eli/reg/2016/679",
            "official_document_sha256": "a681ff22f32f125749af6e96947224369efc132edb8a95b12637e357df1056de",
            "official_citation": "Regulation (EU) 2016/679, Article 5(1)(e) and 5(2)",
        },
        "rome_i_article_3": {
            "entry_id": "eu-rome-i-article-3-freedom-of-choice",
            "all_ids": [rome_choice, rome_mandatory, rome_community],
            "citation_ids": [rome_choice],
            "clauses": ["24"],
            "official_url": "https://eur-lex.europa.eu/eli/reg/2008/593",
            "official_document_sha256": "2fdf7b5c9b395a358b6cfa7e64ec336a3601d6cf3906ff23bb68e6f0f9784872",
            "official_citation": "Regulation (EC) No 593/2008, Article 3",
        },
    }


def phase510_evidence_ids() -> list[str]:
    ids: list[str] = []
    for group in phase510_source_chunks().values():
        for source_id in group["all_ids"]:
            if source_id not in ids:
                ids.append(source_id)
    return ids


# ---------------------------------------------------------------------------
# Deterministic candidate edits
# ---------------------------------------------------------------------------


def _replace_once(text: str, old: str, new: str, *, label: str) -> str:
    if text.count(old) != 1:
        raise ValueError(f"{label}: expected exactly one occurrence, found {text.count(old)}")
    return text.replace(old, new)


def _clause_map(document: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(clause.get("number")): dict(clause)
        for clause in document.get("clauses") or []
        if isinstance(clause, Mapping)
    }


def _append_citations(clause: dict[str, Any], ids: Sequence[str]) -> None:
    citations = [str(item) for item in clause.get("citations") or []]
    for source_id in ids:
        if source_id not in citations:
            citations.append(source_id)
    clause["citations"] = citations


def apply_phase510_evidence_edits(document: Mapping[str, Any]) -> dict[str, Any]:
    """Bind the verified official sources to Revision 5 without touching commercial terms."""
    candidate = copy.deepcopy(dict(document))
    clauses = {
        str(item.get("number")): item
        for item in candidate.get("clauses") or []
        if isinstance(item, dict)
    }
    groups = phase510_source_chunks()

    # Clause 13.5 — works-council gate.  The statute explains the co-determination right;
    # the Customer-specific evidence/decision remains a gate (LG-4 stays open).
    body13 = str(clauses["13"].get("body") or "")
    marker13 = "13.5 Works council gate. The Vendor shall not enable the collection of usage analytics in production until the Customer provides either:"
    replacement13 = (
        "13.5 Works council gate. Section 87(1) No. 6 of the German Works Constitution Act (BetrVG) provides for "
        "works-council co-determination in the introduction and use of technical devices intended to monitor "
        "employee behaviour or performance. This clause records the gate; it does not determine whether the Customer "
        "has a works council or whether consultation is required. The Vendor shall not enable the collection of "
        "usage analytics in production until the Customer provides either:"
    )
    body13 = _replace_once(body13, marker13, replacement13, label="clause 13.5 works-council gate")
    clauses["13"]["body"] = body13
    _append_citations(clauses["13"], groups["german_works_council"]["citation_ids"])

    # Clause 14.1 — Article 30 register.
    body14 = str(clauses["14"].get("body") or "")
    marker141 = "The Vendor shall deliver the register. It shall cover each of the following processing activities:"
    replacement141 = (
        "The Vendor shall deliver the register. The register shall contain the information required by Article 30 "
        "GDPR for a record of processing activities, including, where applicable, the processor's record under "
        "Article 30(2). It shall cover each of the following processing activities:"
    )
    body14 = _replace_once(
        body14, marker141, replacement141, label="clause 14.1 Article 30 register"
    )
    # Clause 14.3 — storage limitation.
    marker143 = "14.3 Retention (story GDPR-3). The Vendor shall deliver a retention schedule. It shall state a retention period, rationale and deletion method for each of the following data categories:"
    replacement143 = (
        "14.3 Retention (story GDPR-3). The Vendor shall deliver a retention schedule. The schedule shall implement "
        "the storage-limitation principle in Article 5(1)(e) GDPR, and the Vendor shall be able to demonstrate "
        "compliance as required by Article 5(2). It shall state a retention period, rationale and deletion method for "
        "each of the following data categories:"
    )
    body14 = _replace_once(
        body14, marker143, replacement143, label="clause 14.3 storage limitation"
    )
    clauses["14"]["body"] = body14
    _append_citations(clauses["14"], groups["gdpr_article_30"]["citation_ids"])
    _append_citations(clauses["14"], groups["gdpr_article_5_retention"]["citation_ids"])

    # Clause 24.1 — Rome I freedom of choice.
    body24 = str(clauses["24"].get("body") or "")
    marker241 = "24.1 Governing law. This SOW and any non-contractual obligations arising from it are governed by the laws of the Federal Republic of Germany."
    replacement241 = (
        "24.1 Governing law. This SOW and any non-contractual obligations arising from it are governed by the laws of "
        "the Federal Republic of Germany. The choice is made under Article 3 of Regulation (EC) No 593/2008 (Rome I), "
        "subject to its mandatory-law provisions."
    )
    body24 = _replace_once(body24, marker241, replacement241, label="clause 24.1 governing law")
    clauses["24"]["body"] = body24
    _append_citations(clauses["24"], groups["rome_i_article_3"]["citation_ids"])

    evidence_ids = [str(item) for item in candidate.get("retrieved_evidence_ids") or []]
    for source_id in phase510_evidence_ids():
        if source_id not in evidence_ids:
            evidence_ids.append(source_id)
    candidate["retrieved_evidence_ids"] = evidence_ids
    candidate["compliance_notes"] = render_phase510_compliance_notes(candidate)
    return candidate


def render_phase510_compliance_notes(document: Mapping[str, Any]) -> list[str]:
    """Rewrite only the notes affected by the Phase 5.10 evidence, preserving the others."""
    clauses = _clause_map(document)
    groups = phase510_source_chunks()
    ai_summary = "; ".join(
        f"{group['title']} ({', '.join(group['ids'])})"
        for group in AI_ACT_SOURCE_GROUPS
        if group.get("ids")
    )

    def cites(number: str) -> str:
        return (
            ", ".join(str(item) for item in clauses[number].get("citations") or []) or "no citation"
        )

    works = ", ".join(groups["german_works_council"]["citation_ids"])
    art30 = ", ".join(groups["gdpr_article_30"]["citation_ids"])
    art5 = ", ".join(groups["gdpr_article_5_retention"]["citation_ids"])
    rome = ", ".join(groups["rome_i_article_3"]["citation_ids"])
    notes = [str(note) for note in document.get("compliance_notes") or []]
    updated: list[str] = []
    for note in notes:
        if note.startswith("Personal data (GDPR) flag:"):
            updated.append(
                "Personal data (GDPR) flag: addressed in Clauses 10 (cites "
                f"{cites('10')}), 11 (cites {cites('11')}), 12 (cites {cites('12')}) and 14 (cites "
                f"{cites('14')}), and in Schedule 3. The Clause 14 register and retention obligations are "
                f"supported by Article 30 GDPR ({art30}) and Article 5(1)(e)/(2) GDPR ({art5}); the actual "
                "register, retention schedule and Customer DPO approval remain deliverable gates."
            )
        elif note.startswith("Employment data flag:"):
            updated.append(
                "Employment data flag: addressed in Clause 13 through aggregate-only reporting, the deny-list "
                "scan, small-cell suppression, pseudonymous usage identifiers and the works council gate. The "
                f"works-council co-determination right is supported by BetrVG § 87(1) No. 6 ({works}); Clause 13.5 "
                "retains the Customer-specific evidence or recorded-decision gate (LG-4 open). The aggregate-only, "
                "small-cell-suppression and pseudonymisation elements remain drafting terms; no citation is claimed "
                "for them."
            )
        elif note.startswith("EU AI Act flag:"):
            updated.append(
                "EU AI Act flag: addressed in Clause 15. Clause 15 cites "
                f"{cites('15')}. The approved corpus also contains available EU AI Act passages: {ai_summary}. "
                "These passages are available for the Clause 15 assessment; they do not all support every statement "
                "in Clause 15 and are not all cited by it. The risk classification remains undetermined until story "
                "AI-1 is complete. The German works-council source BetrVG § 87 is in the approved corpus and is "
                "cited in Clause 13.5 for LG-4; the Customer-specific works-council evidence or recorded decision "
                "remains a Customer gate (LG-4 open)."
            )
        elif note.startswith("Financial reporting flag:"):
            updated.append(
                "Financial reporting flag: addressed in Clause 16. EVIDENCE GAP REMAINS: HGB §§ 238 and 257 were "
                "checked and concern a merchant's bookkeeping and record-retention duties, not the platform's monthly "
                "reconciliation, variance reporting, audit trail or export reproducibility. Clause 16 has no citation."
            )
        elif note.startswith("EVIDENCE GAP for Clause 14 (GDPR Documentation):"):
            updated.append(
                "EVIDENCE GAP for Clause 14 (GDPR Documentation): Clause 14 cites "
                f"{cites('14')}. The one-month response deadline and the two-month extension for complex requests "
                "with notice to the data subject are supported by 44eac8566c68. The Article 30 records-of-processing "
                f"requirement is supported by {art30}; the storage-limitation and accountability duties are supported "
                f"by {art5}. The Customer DPO's written approval of the register and retention schedule remains a "
                "deliverable gate; no Customer approval is simulated."
            )
        elif note.startswith("EVIDENCE GAP for Clause 21 (Warranty):"):
            updated.append(
                "EVIDENCE GAP for Clause 21 (Warranty): BGB §§ 434, 437, 634 and 634a were checked. The 90-day "
                "period, severity-specific fix times and exclusions are contractual terms; their interaction with "
                "statutory limitation requires qualified legal review. No warranty citation was added; the gap "
                "remains explicit."
            )
        elif note.startswith("EVIDENCE GAP for Clause 24 (Governing Law):"):
            updated.append(
                f"Governing-law basis (Clause 24): Clause 24 cites {rome} (Rome I Article 3 freedom of choice). "
                "The Customer must still confirm the choice of law in writing under Clause 24.4, and mandatory-law "
                "questions under Article 3(3)-(4) remain for qualified legal review. No Customer confirmation is "
                "simulated."
            )
        else:
            updated.append(note)
    return updated


# ---------------------------------------------------------------------------
# Evidence checks and reporting
# ---------------------------------------------------------------------------


def _evidence_block_ids(evidence: str) -> set[str]:
    import re

    return set(re.findall(r"\bid=([0-9a-f]{12})\b", evidence))


def phase510_target_checks(
    *,
    parent_document: Mapping[str, Any],
    candidate_document: Mapping[str, Any],
    evidence: str,
    phase59_artifact: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Explicit checks for the 5.10 evidence additions and the unchanged 5.9 targets."""
    from .phase59 import commercial_integrity_report, validate_phase59_targets

    groups = phase510_source_chunks()
    evidence_ids = set(_evidence_block_ids(evidence))
    clauses = _clause_map(candidate_document)
    targets: list[dict[str, Any]] = []

    def add(target_id: str, purpose: str, ok: bool, detail: str = "") -> None:
        targets.append(
            {"target_id": target_id, "purpose": purpose, "ok": bool(ok), "detail": detail}
        )

    # E51-01: works council official source in corpus, evidence block and clause 13.
    works = groups["german_works_council"]
    add(
        "E51-01",
        "German works-council source § 87 BetrVG (Abs. 1 Nr. 6) in the approved corpus, evidence block and Clause 13",
        all(source_id in evidence_ids for source_id in works["all_ids"])
        and all(
            source_id in [str(item) for item in clauses["13"].get("citations") or []]
            for source_id in works["citation_ids"]
        )
        and "works council" in str(clauses["13"].get("body") or "").lower(),
        "chunks " + ", ".join(works["all_ids"]),
    )
    # E51-02: Article 30 source bound to Clause 14.
    art30 = groups["gdpr_article_30"]
    add(
        "E51-02",
        "GDPR Article 30 (records of processing) in the approved corpus, evidence block and Clause 14",
        all(source_id in evidence_ids for source_id in art30["all_ids"])
        and all(
            source_id in [str(item) for item in clauses["14"].get("citations") or []]
            for source_id in art30["citation_ids"]
        )
        and "article 30" in str(clauses["14"].get("body") or "").lower(),
        "chunks " + ", ".join(art30["all_ids"]),
    )
    # E51-03: retention/storage-limitation source bound to Clause 14.
    art5 = groups["gdpr_article_5_retention"]
    add(
        "E51-03",
        "GDPR Article 5(1)(e)/(2) storage limitation in the approved corpus, evidence block and Clause 14",
        all(source_id in evidence_ids for source_id in art5["all_ids"])
        and all(
            source_id in [str(item) for item in clauses["14"].get("citations") or []]
            for source_id in art5["citation_ids"]
        )
        and "storage-limitation" in str(clauses["14"].get("body") or "").lower(),
        "chunks " + ", ".join(art5["all_ids"]),
    )
    # E51-04: Rome I source bound to Clause 24.
    rome = groups["rome_i_article_3"]
    add(
        "E51-04",
        "Rome I Article 3 governing-law source in the approved corpus, evidence block and Clause 24",
        all(source_id in evidence_ids for source_id in rome["all_ids"])
        and all(
            source_id in [str(item) for item in clauses["24"].get("citations") or []]
            for source_id in rome["citation_ids"]
        )
        and "rome i" in str(clauses["24"].get("body") or "").lower(),
        "chunks " + ", ".join(rome["all_ids"]),
    )
    # E51-05: financial-reporting and warranty gaps explicit, sources not added.
    notes = " ".join(str(note) for note in candidate_document.get("compliance_notes") or [])
    add(
        "E51-05",
        "Financial-reporting and warranty gaps explicitly retained; HGB/BGB sources not added",
        "HGB §§ 238 and 257" in notes
        and "BGB §§ 434, 437, 634 and 634a" in notes
        and "Clause 16 has no citation" in notes
        and "No warranty citation was added" in notes,
    )
    # E51-06: LG-1..LG-4 remain open and no approval is simulated.
    add(
        "E51-06",
        "LG-1..LG-4 remain open; no approval, cap confirmation or production deployment is simulated",
        "TO BE CONFIRMED BY CLIENT" in str(clauses["22"].get("body") or "")
        and LIABILITY_CONFIRMATION_MARKER in str(clauses["22"].get("body") or "")
        and "works council gate" in str(clauses["13"].get("body") or "").lower()
        and "production" in str(clauses["15"].get("body") or "").lower()
        and "no sub-processor is authorised" in str(clauses["10"].get("body") or "").lower(),
    )
    # E51-07: no formal citation-only padding; every added source clause has substantive text.
    add(
        "E51-07",
        "Every added citation is bound to an explanatory clause sentence (not a bare citation)",
        all(
            phrase in str(clauses[number].get("body") or "")
            for number, phrase in (
                ("13", "Section 87(1) No. 6"),
                ("14", "Article 30"),
                ("14", "storage-limitation"),
                ("24", "Regulation (EC) No 593/2008"),
            )
        ),
    )
    # E51-08: all nine stored answers remain applied (the 5.9 answer ledger says so).
    answer_count = 0
    if phase59_artifact:
        ledger = (phase59_artifact.get("ledgers") or {}).get("commercial_decisions") or {}
        answer_count = int(ledger.get("answer_count") or 0)
    add(
        "E51-08",
        "All nine stored answers and six owner decisions remain applied",
        answer_count == 9 and len(build_owner_decision_ledger()) == 6 if phase59_artifact else True,
        f"answers={answer_count}",
    )

    phase59_targets = validate_phase59_targets(parent_document, candidate_document)
    commercial = commercial_integrity_report(parent_document, candidate_document)
    return {
        "rules_version": PHASE510_RULES_VERSION,
        "ok": all(item["ok"] for item in targets) and phase59_targets["ok"] and commercial["ok"],
        "targets": targets,
        "phase59_targets": phase59_targets,
        "commercial_integrity": commercial,
        "evidence_ids_checked": sorted(evidence_ids),
    }


def verify_phase510_sources(evidence: str) -> dict[str, Any]:
    """Provenance/content/applicability verification for the added official sources."""
    entries = {str(item["id"]): item for item in official_source_entries()}
    groups = phase510_source_chunks()
    evidence_ids = _evidence_block_ids(evidence)
    sources = parse_evidence(evidence)
    verification: list[dict[str, Any]] = []
    for key, group in groups.items():
        entry = entries[group["entry_id"]]
        relevant_text = " ".join(
            str(sources.get(source_id, "")) for source_id in group["citation_ids"]
        )
        excerpt_terms = {
            "german_works_council": ("Einführung und Anwendung", "überwachen"),
            "gdpr_article_30": ("Each controller", "record of processing activities"),
            "gdpr_article_5_retention": ("no longer than is necessary", "accountability"),
            "rome_i_article_3": ("governed by the law chosen by the parties",),
        }[key]
        content_ok = all(term.casefold() in relevant_text.casefold() for term in excerpt_terms)
        verification.append(
            {
                "key": key,
                "entry_id": group["entry_id"],
                "title": entry.get("title"),
                "official_url": entry.get("official_url"),
                "official_citation": entry.get("official_citation"),
                "official_document_sha256": entry.get("official_document_sha256"),
                "retrieved_at": entry.get("retrieved_at"),
                "language": entry.get("language"),
                "applicability": entry.get("applicability"),
                "all_chunks": group["all_ids"],
                "citation_chunks": group["citation_ids"],
                "all_chunks_in_evidence_block": all(
                    item in evidence_ids for item in group["all_ids"]
                ),
                "citation_chunks_in_evidence_block": all(
                    item in evidence_ids for item in group["citation_ids"]
                ),
                "content_terms_present": content_ok,
                "verified": bool(
                    all(item in evidence_ids for item in group["all_ids"]) and content_ok
                ),
            }
        )
    return {
        "rules_version": PHASE510_RULES_VERSION,
        "official_sources_file": str(OFFICIAL_SOURCES_FILE.relative_to(CORPUS_DIR.parent.parent)),
        "sources": verification,
        "sources_checked_not_added": [dict(item) for item in CHECKED_NOT_ADDED],
        "all_verified": all(item["verified"] for item in verification),
        "lg_gates": {
            "LG-1": "OPEN — no sub-processor is authorised; prior written Customer approval is required.",
            "LG-2": "OPEN — AI risk classification, responsibility allocation and written Compliance Lead confirmation are outstanding; production remains blocked.",
            "LG-3": "OPEN — liability caps remain proposed (TO BE CONFIRMED BY CLIENT — SUBJECT TO QUALIFIED LEGAL REVIEW); no cap is confirmed.",
            "LG-4": "OPEN — the works-council source is available and cited, but Customer-specific evidence of consultation or a recorded decision is still required.",
        },
    }


__all__ = [
    "CHECKED_NOT_ADDED",
    "OFFICIAL_SOURCES_FILE",
    "OFFICIAL_SOURCE_ENTRY_IDS",
    "PHASE510_RULES_VERSION",
    "apply_phase510_evidence_edits",
    "official_payloads",
    "official_source_entries",
    "phase510_evidence_ids",
    "phase510_source_chunks",
    "phase510_target_checks",
    "render_phase510_compliance_notes",
    "verify_phase510_sources",
]
