#!/usr/bin/env python
"""Write the synthetic customer corpus to disk, and check it against its own manifest.

The corpus is generated, not authored: every number comes from one parameter matrix, and every
declared defect comes from a fault manifest. This script renders it, writes it, and then **re-reads
what it wrote** — a generator that cannot verify its own output is a generator whose labels nobody
can trust.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from sowsprint.corpus.synthetic import (
    CUSTOMERS,
    SYNTHETIC_LABEL,
    generate,
    manifest,
)

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_OUT = ROOT / "data" / "customer_corpus" / "synthetic"


def write(out: pathlib.Path) -> dict:
    """Render the corpus and write documents, manifest and faults."""
    documents, faults = generate()
    for customer in CUSTOMERS:
        (out / customer.customer_id / "documents").mkdir(parents=True, exist_ok=True)
        (out / customer.customer_id / "contracts").mkdir(parents=True, exist_ok=True)

    for document in documents:
        folder = "contracts" if document.kind == "contract" else "documents"
        target = out / document.customer_id / folder / f"{document.document_id}.md"
        target.write_text(document.text, encoding="utf-8")

    payload = manifest(documents, faults)
    (out / "manifest.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    # The fault manifest is a **separate artefact**: a defective document must not be mistaken for a
    # broken generator, and a generator bug must not be mistaken for a declared defect.
    (out / "faults.json").write_text(
        json.dumps(
            {
                "synthetic": True,
                "note": "Declared defects. Every one has an expected verdict and a stated reason.",
                "faults": payload["faults"],
            },
            indent=2,
            sort_keys=True,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    return payload


def verify(out: pathlib.Path, payload: dict) -> list[str]:
    """Re-read what was written and check every claim the manifest makes."""
    problems: list[str] = []
    for record in payload["documents"]:
        folder = "contracts" if record["kind"] == "contract" else "documents"
        path = out / record["customer_id"] / folder / f"{record['document_id']}.md"
        if not path.is_file():
            problems.append(f"{record['document_id']}: file is missing")
            continue
        text = path.read_text(encoding="utf-8")
        if SYNTHETIC_LABEL not in text:
            problems.append(f"{record['document_id']}: the synthetic label is missing")
        for section in record["sections"]:
            start, end = section["span"]
            if not (0 <= start < end <= len(text)):
                problems.append(f"{record['document_id']} §{section['number']}: span is outside the document")
                continue
            if not text[start:end].strip():
                problems.append(f"{record['document_id']} §{section['number']}: the span is empty")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=pathlib.Path, default=DEFAULT_OUT)
    parser.add_argument("--check", action="store_true", help="verify an existing corpus, write nothing")
    args = parser.parse_args(argv)

    if args.check:
        manifest_path = args.out / "manifest.json"
        if not manifest_path.is_file():
            print(f"  ✗ no manifest at {manifest_path}", file=sys.stderr)
            return 2
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    else:
        payload = write(args.out)
        counts = payload["counts"]
        print(f"  wrote {counts['documents']} document(s), {counts['contracts']} contract(s), "
              f"{counts['faults']} declared fault(s) to {args.out}")

    problems = verify(args.out, payload)
    if problems:
        print(f"  ✗ {len(problems)} problem(s):")
        for problem in problems:
            print(f"    ! {problem}")
        return 1

    counts = payload["counts"]
    print(f"  ✓ corpus verifies: {counts['documents']} documents, {counts['contracts']} contracts, "
          f"{counts['faults']} declared faults, every span inside its document")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
