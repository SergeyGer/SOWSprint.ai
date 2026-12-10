#!/usr/bin/env python
"""Manage a customer corpus from the command line, without touching the database.

The acceptance criterion for UI-204 is that a source can be **added, approved, used in an audit,
retired and deleted without an operator touching the database**. This script is the proof: it drives
the lifecycle through its public operations and never reaches into storage.

    python scripts/kb.py add --file retention.md --owner anna --jurisdiction EU \
        --authority policy --effective 2026-01-01 --scope acme/DEMO-FIN
    python scripts/kb.py approve --id DEMO-FIN-doc-001 --reviewer reviewer-1
    python scripts/kb.py audit --run run-2026-12-10 --scope acme/DEMO-FIN
    python scripts/kb.py retire --id DEMO-FIN-doc-001
    python scripts/kb.py delete --id DEMO-FIN-doc-001 --role corpus-owner --confirm DEMO-FIN-doc-001

The corpus is held in a JSON state file so a sequence of commands behaves like a session. That file is
the only storage this script knows about; the application's database is never opened.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from sowsprint.corpus.lifecycle import (
    AuthorityType,
    ContentRejectedError,
    CorpusLifecycle,
    DocumentScope,
    DocumentState,
    DuplicateDocumentError,
    LifecycleError,
    MissingFieldError,
    ScopeViolationError,
    UploadRequest,
)
from sowsprint.ui.knowledge import (
    STEPS,
    DeleteConfirmation,
    render_document_table,
    render_upload_wizard,
)

ROOT = pathlib.Path(__file__).resolve().parent.parent
STATE = ROOT / "data" / "knowledge_base" / "state.json"


def _load(path: pathlib.Path) -> CorpusLifecycle:
    lifecycle = CorpusLifecycle()
    if not path.is_file():
        return lifecycle
    payload = json.loads(path.read_text(encoding="utf-8"))
    for record in payload.get("documents", []):
        from sowsprint.corpus.lifecycle import CorpusDocument

        scope = DocumentScope(record["workspace"], record["customer_id"])
        document = CorpusDocument(
            document_id=record["document_id"],
            filename=record["filename"],
            scope=scope,
            owner_id=record["owner_id"],
            authority_type=AuthorityType(record["authority_type"]),
            jurisdiction=record["jurisdiction"],
            effective_from=record["effective_from"],
            effective_to=record.get("effective_to", ""),
            state=DocumentState(record["state"]),
            content_sha256=record["content_sha256"],
            bytes=record.get("bytes", 0),
            version=record.get("version", 1),
            last_indexed=record.get("last_indexed", ""),
            review_note=record.get("review_note", ""),
            quarantine=tuple(record.get("quarantine", [])),
        )
        lifecycle.documents[document.document_id] = document
        lifecycle.duplicates[(scope, document.content_sha256)] = document.document_id
    lifecycle._counter = int(payload.get("counter", len(lifecycle.documents)))
    return lifecycle


def _save(lifecycle: CorpusLifecycle, path: pathlib.Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "counter": lifecycle._counter,
        "documents": [
            {
                "document_id": document.document_id,
                "filename": document.filename,
                "workspace": document.scope.workspace,
                "customer_id": document.scope.customer_id,
                "owner_id": document.owner_id,
                "authority_type": document.authority_type.value,
                "jurisdiction": document.jurisdiction,
                "effective_from": document.effective_from,
                "effective_to": document.effective_to,
                "state": document.state.value,
                "content_sha256": document.content_sha256,
                "bytes": document.bytes,
                "version": document.version,
                "last_indexed": document.last_indexed,
                "review_note": document.review_note,
                "quarantine": list(document.quarantine),
            }
            for document in lifecycle.documents.values()
        ],
    }
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--state", type=pathlib.Path, default=STATE)
    sub = parser.add_subparsers(dest="command", required=True)

    add = sub.add_parser("add", help="upload a document")
    add.add_argument("--file", type=pathlib.Path, required=True)
    add.add_argument("--owner", required=True)
    add.add_argument("--jurisdiction", required=True)
    add.add_argument("--authority", required=True, choices=[item.value for item in AuthorityType])
    add.add_argument("--effective", required=True)
    add.add_argument("--scope", required=True, help="workspace/customer")
    add.add_argument("--actor", default="cli")

    approve = sub.add_parser("approve", help="approve and index")
    approve.add_argument("--id", required=True)
    approve.add_argument("--reviewer", required=True)
    approve.add_argument("--scope", required=True)
    approve.add_argument("--at", default="2026-12-10T12:00:00Z")

    retire = sub.add_parser("retire", help="retire a source")
    retire.add_argument("--id", required=True)
    retire.add_argument("--scope", required=True)
    retire.add_argument("--reason", default="retired by operator")

    delete = sub.add_parser("delete", help="delete a source and report the impact")
    delete.add_argument("--id", required=True)
    delete.add_argument("--scope", required=True)
    delete.add_argument("--role", required=True)
    delete.add_argument("--confirm", required=True)

    audit = sub.add_parser("audit", help="pin a snapshot for a run")
    audit.add_argument("--run", required=True)
    audit.add_argument("--scope", required=True)

    listing = sub.add_parser("list", help="list sources")
    listing.add_argument("--scope", required=True)

    retry = sub.add_parser("retry", help="retry a failed source")
    retry.add_argument("--id", required=True)
    retry.add_argument("--scope", required=True)

    wizard = sub.add_parser("wizard", help="show the upload wizard steps")
    wizard.add_argument("--step", default=STEPS[0].value)

    args = parser.parse_args(argv)
    lifecycle = _load(args.state)

    def scope_of(text: str) -> DocumentScope:
        workspace, _, customer = text.partition("/")
        return DocumentScope(workspace, customer)

    try:
        if args.command == "wizard":
            step = next((item for item in STEPS if item.value == args.step), STEPS[0])
            print(render_upload_wizard(step))
            return 0

        scope = scope_of(args.scope)

        if args.command == "add":
            request = UploadRequest(
                filename=args.file.name,
                content=args.file.read_bytes(),
                scope=scope,
                owner_id=args.owner,
                authority_type=AuthorityType(args.authority),
                jurisdiction=args.jurisdiction,
                effective_from=args.effective,
            )
            document = lifecycle.upload(request, actor=args.actor)
            _save(lifecycle, args.state)
            print(f"  ✓ added {document.document_id} ({document.state.value})")
            if document.quarantine:
                print(f"    quarantined: {document.review_note}")
            return 0

        if args.command == "approve":
            document = lifecycle.approve(args.id, actor=args.reviewer, scope=scope, indexed_at=args.at)
            _save(lifecycle, args.state)
            print(f"  ✓ {document.document_id} is {document.state.value}, indexed {document.last_indexed}")
            return 0

        if args.command == "retry":
            document = lifecycle.retry(args.id, actor="cli", scope=scope, indexed_at="2026-12-10T12:00:00Z")
            _save(lifecycle, args.state)
            print(f"  ✓ {document.document_id} is {document.state.value}")
            return 0

        if args.command == "retire":
            document = lifecycle.retire(args.id, actor="cli", scope=scope, reason=args.reason)
            _save(lifecycle, args.state)
            print(f"  ✓ {document.document_id} is {document.state.value}")
            return 0

        if args.command == "delete":
            if args.confirm != args.id:
                print("  ✗ the confirmation does not match the document id", file=sys.stderr)
                return 2
            document = lifecycle.preview(args.id, actor="cli", scope=scope)
            impact = lifecycle.delete(args.id, actor="cli", scope=scope)
            _save(lifecycle, args.state)
            confirmation = DeleteConfirmation(
                document_id=document.document_id,
                filename=document.filename,
                role=args.role,
                impact=impact.describe(),
            )
            print(confirmation.render())
            print(f"\n  ✓ deleted {document.document_id}")
            return 0

        if args.command == "audit":
            pin = lifecycle.pin(args.run, scope=scope, actor="cli")
            _save(lifecycle, args.state)
            print(f"  ✓ run {args.run} pinned {len(pin.document_ids)} source(s), digest {pin.digest}")
            for document_id, digest in zip(pin.document_ids, pin.digests, strict=True):
                print(f"    {document_id} {digest[:16]}")
            return 0

        if args.command == "list":
            rows = lifecycle.listing(actor="cli", scope=scope)
            print(render_document_table(rows))
            return 0

    except (MissingFieldError, ContentRejectedError, DuplicateDocumentError, ScopeViolationError, LifecycleError) as exc:
        print(f"  ✗ {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
