#!/usr/bin/env python
"""Audit and freeze the golden corpus (FIN-503).

What is checked, and why each check can fail
--------------------------------------------
**Metadata completeness.** Every record must carry the contract fields. A record missing its snapshot is
an offset nobody can check later.

**Evidence resolvability.** The stored quote must equal the text at the stored offsets in the named
document. A quote that does not resolve is a fabricated citation in waiting.

**Split leakage.** Families are assigned whole to a split, and **near-duplicates are checked across
families**: a paraphrase that crosses the split boundary makes the test set a memory test.

**Provenance.** Every document the evidence points at must exist and hash to the recorded value.

The freeze writes the hashes, so the corpus a result was measured on cannot change quietly underneath it.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from sowsprint.corpus.synthetic import generate
from sowsprint.eval.golden import TARGETS, build, counts, disclosure, leakage, split_counts

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATASET = ROOT / "data" / "golden" / "claims.jsonl"
FREEZE = ROOT / "data" / "golden" / "FROZEN.json"
REPORT = ROOT / "docs" / "golden-audit.md"

REQUIRED_FIELDS = (
    "case_id",
    "family_id",
    "split",
    "source_snapshot",
    "customer_scope",
    "claim_text",
    "claim_type",
    "expected_status",
    "evidence",
    "reviewer",
)


def _tokens(text: str) -> tuple[str, ...]:
    return tuple(
        token
        for token in re.findall(r"[a-z0-9]+", (text or "").lower())
        if len(token) > 3
    )


def _shingles(text: str, size: int = 6) -> set[tuple[str, ...]]:
    tokens = _tokens(text)
    return {tokens[index : index + size] for index in range(max(0, len(tokens) - size + 1))}


def audit(cases: list[dict]) -> dict:
    documents = {document.document_id: document for document in generate()[0]}
    problems: list[str] = []

    # 1. Metadata completeness.
    for record in cases:
        missing = [field for field in REQUIRED_FIELDS if field not in record or record[field] in ("", None)]
        if missing:
            problems.append(f"{record.get('case_id')}: missing {', '.join(missing)}")

    # 2. Evidence resolvability.
    resolved = 0
    expected = 0
    for record in cases:
        for item in record.get("evidence", []):
            expected += 1
            document = documents.get(item.get("document_id", ""))
            if document is None:
                problems.append(f"{record['case_id']}: unknown document {item.get('document_id')!r}")
                continue
            start, end = int(item.get("start", 0)), int(item.get("end", 0))
            if document.text[start:end] != item.get("quote", ""):
                problems.append(f"{record['case_id']}: quote does not resolve at {start}:{end}")
                continue
            resolved += 1

    # 3. Split leakage: family-in-two-splits, and near-duplicates crossing families.
    family_splits: dict[str, set[str]] = {}
    for record in cases:
        family_splits.setdefault(record["family_id"], set()).add(record["split"])
    for family, splits in family_splits.items():
        if len(splits) > 1:
            problems.append(f"family {family} appears in {sorted(splits)}")

    by_family = {family: [_shingles(record["claim_text"]) for record in cases if record["family_id"] == family]
                 for family in family_splits}
    near_cross = 0
    families = sorted(by_family)
    for left in range(len(families)):
        for right in range(left + 1, len(families)):
            if family_splits[families[left]] == family_splits[families[right]]:
                continue
            for first in by_family[families[left]]:
                for second in by_family[families[right]]:
                    if first and second:
                        overlap = len(first & second) / max(1, len(first | second))
                        if overlap >= 0.8:
                            near_cross += 1
    if near_cross:
        problems.append(f"{near_cross} near-duplicate claim pair(s) cross a split boundary")

    # 4. Provenance: the snapshot every record names must match the corpus as generated.
    snapshots = {record["source_snapshot"] for record in cases}
    material = "|".join(f"{document.document_id}:{document.sha256}" for document in documents.values())
    current = hashlib.sha256(material.encode("utf-8")).hexdigest()[:32]
    if snapshots != {current}:
        problems.append(f"record snapshots {sorted(snapshots)} do not match the corpus {current}")

    tally = counts([type("C", (), {"expected_status": type("S", (), {"value": record["expected_status"]})()})() for record in cases])
    return {
        "cases": len(cases),
        "target_total": sum(TARGETS.values()),
        "targets_met": tally == {verdict.value: target for verdict, target in TARGETS.items()},
        "counts": tally,
        "split": split_counts([type("C", (), {"split": record["split"]})() for record in cases]),
        "evidence_records": expected,
        "evidence_resolved": resolved,
        "snapshot": current,
        "near_duplicates_crossing_splits": near_cross,
        "problems": problems,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--write", action="store_true", help="write the dataset and the freeze file")
    args = parser.parse_args(argv)

    generated = build()
    records = [case.as_dict() for case in generated]

    if args.write:
        DATASET.parent.mkdir(parents=True, exist_ok=True)
        DATASET.write_text("\n".join(json.dumps(record, sort_keys=True, ensure_ascii=False) for record in records) + "\n",
                           encoding="utf-8")

    result = audit(records)

    if args.write and not result["problems"]:
        FREEZE.write_text(
            json.dumps(
                {
                    "frozen": True,
                    "cases": result["cases"],
                    "dataset_sha256": hashlib.sha256(DATASET.read_bytes()).hexdigest(),
                    "source_snapshot": result["snapshot"],
                    "counts": result["counts"],
                    "split": result["split"],
                    "disclosure": disclosure(generated),
                    "leakage": leakage(generated),
                    "frequency": "regenerate only by a versioned change to the generator; never edit in place",
                },
                indent=2,
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )

    lines = [
        "# Golden corpus audit (FIN-503)",
        "",
        f"- Cases: **{result['cases']}** (target {result['target_total']}) — targets met: "
        f"**{result['targets_met']}**",
        f"- Split: {result['split']}",
        f"- Evidence records: **{result['evidence_records']}** — resolved: **{result['evidence_resolved']}**",
        f"- Near-duplicate pairs crossing a split: **{result['near_duplicates_crossing_splits']}**",
        f"- Source snapshot: `{result['snapshot']}`",
        "",
        "## Verdict counts",
        "",
        "| Verdict | Count | Target |",
        "| :-- | --: | --: |",
    ]
    for verdict, target in TARGETS.items():
        lines.append(f"| {verdict.value} | {result['counts'].get(verdict.value, 0)} | {target} |")
    lines += ["", "## Problems", ""]
    lines += [f"- {problem}" for problem in result["problems"]] or ["None."]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")

    for line in lines[:9]:
        print(f"  {line}" if line else "")
    if result["problems"]:
        print(f"  ✗ {len(result['problems'])} problem(s):")
        for problem in result["problems"][:8]:
            print(f"    ! {problem}")
        return 1
    print("  ✓ audit clean")
    if args.write:
        print(f"  frozen to {FREEZE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
