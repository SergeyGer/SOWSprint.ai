#!/usr/bin/env python
"""Audit a contract somebody else wrote, read-only.

This is the entry point the specification asks for: an audit mode alongside generation, which
never produces a delivery plan and never provisions anything.

Exit codes are part of the interface, because this is meant to run in somebody's pipeline:

| Code | Meaning |
| --: | :-- |
| 0 | clean — no blocking findings |
| 1 | blocking findings |
| 2 | the document could not be read, or the format is not supported |

A caller cannot tell "clean" from "failed to parse" if both return zero, which is why 2 exists as
a separate state rather than an exception trace nobody branches on.

Usage::

    python scripts/audit_document.py contract.md
    python scripts/audit_document.py contract.docx --json out.json
    python scripts/audit_document.py contract.md --strict     # advisories also fail the run
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from sowsprint.audit import DocumentAudit, audit_file

EXIT_CLEAN = 0
EXIT_BLOCKING = 1
EXIT_UNREADABLE = 2


def render(audit: DocumentAudit, path: pathlib.Path) -> str:
    lines = [
        f"Document audit — {path.name}",
        "",
        f"  format          {audit.source_format}",
        f"  clauses read    {len(audit.clauses)}",
        f"  blocking        {len(audit.blocking)}",
        f"  advisory        {len(audit.advisory)}",
        f"  verdict         {audit.verdict}",
    ]

    if audit.limitations:
        lines += ["", "  what this audit could not see"]
        lines += [f"    · {note}" for note in audit.limitations]

    if audit.findings:
        lines += ["", "  findings"]
        for finding in audit.findings:
            lines.append(
                f"    [{finding.severity.value:8}] {finding.clause_id:6} "
                f"{finding.kind.value:22} {finding.detail}"
            )
            if finding.suggestion:
                lines.append(f"               → {finding.suggestion}")

    if audit.verdict == "clean":
        lines += ["", "  No blocking findings. This is a read of the text, not a legal opinion."]

    lines += [
        "",
        "  This audit reads the document's own text. It does not compare it against a template,",
        "  it does not decide whether the commercial terms are fair, and it never modifies the",
        "  file or provisions anything anywhere.",
    ]
    return "\n".join(lines)


def to_json(audit: DocumentAudit, path: pathlib.Path) -> dict:
    return {
        "source": path.name,
        "format": audit.source_format,
        "verdict": audit.verdict,
        "clauses": len(audit.clauses),
        "limitations": audit.limitations,
        "findings": [
            {
                "clause_id": finding.clause_id,
                "kind": finding.kind.value,
                "severity": finding.severity.value,
                "detail": finding.detail,
                "suggestion": finding.suggestion,
            }
            for finding in audit.findings
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("document", type=pathlib.Path, help="contract to audit (.md, .txt, .docx)")
    parser.add_argument("--json", type=pathlib.Path, help="also write the result as JSON")
    parser.add_argument(
        "--strict", action="store_true", help="treat advisory findings as failures too"
    )
    args = parser.parse_args(argv)

    if not args.document.is_file():
        print(f"  ✗ {args.document} does not exist", file=sys.stderr)
        return EXIT_UNREADABLE

    try:
        audit = audit_file(args.document)
    except (ValueError, RuntimeError, UnicodeDecodeError, OSError) as exc:
        print(f"  ✗ cannot read {args.document.name}: {exc}", file=sys.stderr)
        return EXIT_UNREADABLE

    print(render(audit, args.document))

    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(to_json(audit, args.document), indent=2) + "\n")
        print(f"\n  written to {args.json}")

    if audit.verdict == "incomplete":
        # Parsed to nothing: a document that produced no clauses cannot be called clean.
        print("\n  ✗ no clauses were recognised; this is not a clean result", file=sys.stderr)
        return EXIT_UNREADABLE
    if audit.blocking:
        return EXIT_BLOCKING
    if args.strict and audit.advisory:
        return EXIT_BLOCKING
    return EXIT_CLEAN


if __name__ == "__main__":
    raise SystemExit(main())
