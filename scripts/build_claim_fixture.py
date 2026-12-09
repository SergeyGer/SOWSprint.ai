#!/usr/bin/env python
"""Build a labelled claim fixture from the corpus, mechanically.

Why the labels are derivable rather than judged
-----------------------------------------------
A fixture whose answers are written by the same judgement that will be scored against them proves
nothing. Every label here is produced by a **construction rule** that records where the claim came
from, so the ground truth can be regenerated and checked by hand:

| Status | How it is built | Ground truth |
| :-- | :-- | :-- |
| `supported` | a span lifted from one corpus entry, rendered as a claim | that entry |
| `contradicted` | the same span with a number altered in a recorded way | that entry, relation `refute` |
| `not_found` | a claim about a subject the corpus does not contain | none |
| `requires_review` | a claim too vague to verify — no obligation, quantity or party | none |

The transformations are recorded in the fixture, so a reader can trace any label back to its rule
and to the passage it came from.

What this fixture is not
------------------------
It is **synthetic and machine-generated**. It is not expert-annotated, and the recall it produces
is an upper bound: half the supported claims reuse the source's own words, so retrieval has an
easier job than a real draft would give it. The baseline reports the held-out split separately and
says so. `scripts/eval_baseline.py` names synthetic and expert-reviewed results as different
things, and this file is the synthetic half.

Document-level split
--------------------
Tuning and held-out sets are split **by document**, never by claim: a claim's siblings leak its
subject matter, and splitting inside a document would report a number that no new document could
reproduce.

Usage::

    python scripts/build_claim_fixture.py            # write data/eval/claim_fixture.json
    python scripts/build_claim_fixture.py --check    # fail if the committed fixture is stale
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import random
import re
import sys
from typing import Any

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

OUTPUT = REPO_ROOT / "data" / "eval" / "claim_fixture.json"
CUAD = REPO_ROOT / "data" / "corpus" / "cuad_v1.json"

#: Fixed so the fixture is reproducible. Changing this regenerates every claim, which would make
#: comparisons across releases meaningless — bump it only when the fixture itself is rewritten.
SEED = 20261209

#: How many synthetic documents to build, and how many claims each carries. The specification asks
#: for ≥30 documents and ≥150 labelled claims; these produce 32 and roughly 170.
DOCUMENTS = 32
CLAIMS_PER_DOCUMENT = (4, 7)

#: Documents whose id hashes into this bucket become the held-out set. Splitting on the id keeps
#: the assignment stable when a claim is added to an existing document.
HELDOUT_MODULUS = 3

#: Substitutions that keep a claim recognisably about the same clause without reusing the source's
#: exact words. Small and boring on purpose: an aggressive paraphrase would make the label a
#: judgement again.
PARAPHRASE = [
    (r"\bshall\b", "must"),
    (r"\bmust\b", "shall"),
    (r"\bprovided that\b", "on condition that"),
    (r"\bprior written consent\b", "written approval in advance"),
    (r"\bterminate\b", "end"),
    (r"\bnotify\b", "inform"),
    (r"\bretain\b", "keep"),
    (r"\bpromptly\b", "without delay"),
    (r"\bobligations\b", "duties"),
    (r"\bconfidential information\b", "confidential material"),
]

#: Subjects the corpus genuinely does not cover. A claim about one of these must come back empty;
#: if retrieval "finds" support for them, it is matching on shape rather than meaning.
ABSENT_SUBJECTS = [
    "maritime salvage arbitration in the Panama Canal",
    "agricultural subsidy reporting for cocoa cooperatives",
    "orbital debris liability for commercial satellite operators",
    "veterinary licensing for laboratory beagles",
    "spectrum auction rules for amateur radio",
    "glacier monitoring obligations for alpine tour operators",
]

#: Numbers in the corpus that can be altered without making the claim nonsensical.
NUMBER_RE = re.compile(r"\b(\d+)\s*(days?|months?|years?|hours?)\b", re.IGNORECASE)

#: A bare integer, but only one that carries meaning. Section, article and schedule references are
#: excluded by the look-behind, and four-digit years by the range check: changing "Section 4" to
#: "Section 34" produces a claim about a different clause, which is a scope error rather than a
#: contradiction, and a changed year is a different kind of failure again.
BARE_NUMBER_RE = re.compile(r"(?<!Section )(?<!Article )(?<!Clause )(?<!paragraph )(?<!Schedule )"
                            r"(?<!Exhibit )(?<!Annex )(?<!§ )(?<![\d.])\b(\d{1,4})\b")


def _id(prefix: str, index: int) -> str:
    return f"{prefix}-{index:04d}"


def _assign_splits(document_ids: list[str]) -> dict[str, str]:
    """Balanced, stable assignment of documents to tuning and held-out.

    Hashing each id into a bucket is stable but not balanced: with 32 documents it produced 17
    held-out against 15 tuning, and an unbalanced split makes the two numbers incomparable. Sorting
    by hash and taking a fixed share keeps both properties — the assignment depends only on the id,
    so adding a document does not reshuffle the rest, and the split stays close to one third.
    """
    ranked = sorted(document_ids, key=lambda d: hashlib.sha256(d.encode()).hexdigest())
    heldout_count = max(1, round(len(ranked) / HELDOUT_MODULUS))
    heldout = set(ranked[:heldout_count])
    return {doc: ("heldout" if doc in heldout else "tuning") for doc in document_ids}


def _corpus() -> list[dict[str, Any]]:
    """The bundled corpus plus the extra CUAD file, as the ingester sees them."""
    from sowsprint.rag.corpus_data import CORPUS

    entries = [dict(entry) for entry in CORPUS]
    if CUAD.is_file():
        entries.extend(json.loads(CUAD.read_text(encoding="utf-8")))
    return entries


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.;])\s+", " ".join(text.split()))
    return [p.strip() for p in parts if 60 <= len(p.strip()) <= 320]


def _claim_from_span(span: str) -> str:
    """Render a corpus sentence as a claim a contract might make.

    Half the time the wording is lifted, half the time it is lightly substituted. Both are
    recorded, so the easier half can be excluded when reporting.
    """
    return span.rstrip(".;") + "."


def _paraphrase(span: str) -> tuple[str, list[str]]:
    text = span.rstrip(".;") + "."
    applied: list[str] = []
    for pattern, replacement in PARAPHRASE:
        new = re.sub(pattern, replacement, text, count=1, flags=re.IGNORECASE)
        if new != text:
            applied.append(pattern)
            text = new
    return text, applied


def _contradict(span: str) -> tuple[str, str] | None:
    """Alter a number the clause actually turns on, and say how.

    A duration is preferred because its meaning is unambiguous. Failing that, any meaningful
    integer will do — only 23 of 501 corpus entries mention a duration, but 279 mention a number
    somewhere, and a clause about "thirty days" is not the only kind that can be contradicted.

    Section references and years are skipped: altering those changes *which* clause is meant, or
    *when*, which is a different defect from a claim the source contradicts.
    """
    match = NUMBER_RE.search(span)
    if match:
        value = int(match.group(1))
        unit = match.group(2)
        altered = value * 4 if value < 7 else value + 30
        text = span[: match.start()] + f"{altered} {unit}" + span[match.end():]
        return text.rstrip(".;") + ".", f"{value} {unit} -> {altered} {unit}"

    for candidate in BARE_NUMBER_RE.finditer(span):
        value = int(candidate.group(1))
        if 1900 <= value <= 2100 or value < 2:
            continue
        altered = value * 4 if value < 7 else value + 30
        text = span[: candidate.start()] + str(altered) + span[candidate.end():]
        return text.rstrip(".;") + ".", f"{value} -> {altered}"
    return None


def _document(
    index: int, rng: random.Random, corpus: list[dict[str, Any]], split: str
) -> dict[str, Any]:
    document_id = _id("doc", index)
    low, high = CLAIMS_PER_DOCUMENT
    count = rng.randint(low, high)

    usable = [e for e in corpus if _sentences(e["text"])]
    claims: list[dict[str, Any]] = []
    for position in range(count):
        entry = rng.choice(usable)
        sentence = rng.choice(_sentences(entry["text"]))

        # Every document carries at least one claim of each kind across its claims; the mix is
        # chosen by position so a small document still exercises support and absence.
        kind = ("supported", "contradicted", "not_found", "requires_review")[position % 4]

        if kind == "supported":
            paraphrase = rng.random() < 0.5
            text, applied = _paraphrase(sentence) if paraphrase else (_claim_from_span(sentence), [])
            claims.append({
                "claim_id": f"{document_id}-c{position + 1}",
                "text": text,
                "type": "legal_assertion" if entry["jurisdiction"] == "EU" else "commitment",
                "expected_status": "supported",
                "expected_evidence": [entry["id"]],
                "jurisdiction": entry["jurisdiction"],
                "construction": "paraphrase" if paraphrase else "verbatim",
                "transformations": applied,
                "source_entry": entry["id"],
            })
            continue

        if kind == "contradicted":
            alteration = _contradict(sentence)
            if alteration is None:
                # No duration to alter: fall back to a supported claim rather than invent one.
                claims.append({
                    "claim_id": f"{document_id}-c{position + 1}",
                    "text": _claim_from_span(sentence),
                    "type": "legal_assertion",
                    "expected_status": "supported",
                    "expected_evidence": [entry["id"]],
                    "jurisdiction": entry["jurisdiction"],
                    "construction": "verbatim",
                    "transformations": [],
                    "source_entry": entry["id"],
                })
                continue
            text, description = alteration
            claims.append({
                "claim_id": f"{document_id}-c{position + 1}",
                "text": text,
                "type": "commitment",
                "expected_status": "contradicted",
                "expected_evidence": [entry["id"]],
                "jurisdiction": entry["jurisdiction"],
                "construction": "numeric_alteration",
                "transformations": [description],
                "source_entry": entry["id"],
            })
            continue

        if kind == "not_found":
            subject = rng.choice(ABSENT_SUBJECTS)
            claims.append({
                "claim_id": f"{document_id}-c{position + 1}",
                "text": f"The supplier shall comply with {subject}.",
                "type": "legal_assertion",
                "expected_status": "not_found",
                "expected_evidence": [],
                "jurisdiction": "EU",
                "construction": "absent_subject",
                "transformations": [],
                "source_entry": None,
            })
            continue

        claims.append({
            "claim_id": f"{document_id}-c{position + 1}",
            "text": "Appropriate measures will be taken where necessary.",
            "type": "assumption",
            "expected_status": "requires_review",
            "expected_evidence": [],
            "jurisdiction": "EU",
            "construction": "unverifiable_vagueness",
            "transformations": [],
            "source_entry": None,
        })

    return {
        "document_id": document_id,
        "split": split,
        "claims": claims,
    }


def build() -> dict[str, Any]:
    rng = random.Random(SEED)
    corpus = _corpus()
    ids = [_id("doc", i) for i in range(1, DOCUMENTS + 1)]
    splits = _assign_splits(ids)
    documents = [_document(i, rng, corpus, splits[_id("doc", i)]) for i in range(1, DOCUMENTS + 1)]

    claims = [claim for document in documents for claim in document["claims"]]
    by_status: dict[str, int] = {}
    for claim in claims:
        by_status[claim["expected_status"]] = by_status.get(claim["expected_status"], 0) + 1

    by_split = {"tuning": 0, "heldout": 0}
    documents_by_split = {"tuning": 0, "heldout": 0}
    for document in documents:
        by_split[document["split"]] += len(document["claims"])
        documents_by_split[document["split"]] += 1

    return {
        "schema_version": 1,
        "generator": "scripts/build_claim_fixture.py",
        "seed": SEED,
        "provenance": {
            "kind": "synthetic, machine-generated",
            "expert_reviewed": False,
            "warning": (
                "Ground truth is derived by construction, not by legal judgement. Recall measured "
                "against this fixture is an upper bound: half the supported claims reuse the "
                "source's own wording."
            ),
        },
        "counts": {
            "documents": len(documents),
            "claims": len(claims),
            "by_status": by_status,
            "by_split": by_split,
            "documents_by_split": documents_by_split,
        },
        "documents": documents,
    }


def render(fixture: dict[str, Any]) -> str:
    counts = fixture["counts"]
    lines = [
        "Claim fixture — synthetic",
        "",
        f"  documents             {counts['documents']}",
        f"  claims                {counts['claims']}",
        "  by status             "
        + " · ".join(f"{k} {v}" for k, v in sorted(counts["by_status"].items())),
        f"  tuning                {counts['documents_by_split']['tuning']} documents, "
        f"{counts['by_split']['tuning']} claims",
        f"  held out              {counts['documents_by_split']['heldout']} documents, "
        f"{counts['by_split']['heldout']} claims",
        "",
        "  synthetic, NOT expert-reviewed — derived by construction, so recall is an upper bound",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",
                        help="fail if the committed fixture differs from a fresh build")
    parser.add_argument("--out", type=pathlib.Path, default=OUTPUT)
    args = parser.parse_args(argv)

    fixture = build()
    text = json.dumps(fixture, indent=2) + "\n"

    if args.check:
        if not args.out.is_file():
            print(f"  ✗ {args.out} is missing; run without --check", file=sys.stderr)
            return 1
        if args.out.read_text(encoding="utf-8") != text:
            print("  ✗ the committed fixture is stale; run without --check", file=sys.stderr)
            return 1
        print(render(fixture))
        print(f"\n  ✅ {args.out.relative_to(REPO_ROOT)} matches the generator")
        return 0

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text, encoding="utf-8")
    print(render(fixture))
    print(f"\n  written to {args.out.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
