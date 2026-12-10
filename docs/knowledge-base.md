# The private customer corpus: lifecycle and knowledge base

RAG-105 (#70) and UI-204 (#75).

---

## Why the security work lives in the ingestion path

A customer corpus is the first time this system holds text the customer did not write for publication.
Three properties follow, and all three belong to ingestion rather than to the interface:

| Property | Where it is enforced |
| :-- | :-- |
| An uploaded document is an input to a model | `scan()` runs before the text reaches an index |
| A document belongs to a scope, and the scope decides who reads it | every read path checks it; a missing identity fails closed |
| Deletion means deletion | `DeletionImpact` names vectors, cache, blobs, reports, backups and audit records |

## Nothing is defaulted

Scope, owner, authority type, jurisdiction and effective date are **required**.

A silent EU default is the most dangerous convenience in a compliance product: it produces a plausible
jurisdiction nobody chose, and **every later answer inherits it**.

```
✗ MissingFieldError: an upload must state jurisdiction — none of these is defaulted
```

## Content is scanned, with two different outcomes

| Outcome | Cause | What happens |
| :-- | :-- | :-- |
| **Rejected** | active content, wrong format, oversized, empty | refused; review cannot make it safe |
| **Quarantined** | a prompt-injection phrase | admitted as `pending`, not searchable, reason recorded |

The distinction matters: a policy document may legitimately **discuss** prompt injection, so a hit is a
review item rather than a refusal. What it is never is invisible — a quarantined document cannot reach
the index without someone recording that they looked.

## Scope fails closed

| Case | Behaviour |
| :-- | :-- |
| Direct read of another scope's document | `ScopeViolationError` |
| List/search from another scope | empty — no leakage, not even of existence |
| Operation with no identified actor | refused |

**Duplicate detection is scoped too.** Two customers may legitimately hold identical text — both
adopting the same template is normal — and a global digest map would silently drop one customer's
document.

## The lifecycle

```
pending ──approve──▶ ready ──retire──▶ retired
   │                   │                  │
   │                   └──reindex─────────┘
   └──reject──▶ failed ──retry──▶ ready
```

**Replace keeps the old version.** The previous version is retired, not deleted, because a report
written last month cites it and a citation that silently changes meaning is worse than a stale one.

## Snapshots are pinned per run

A pin records the searchable documents and their content digests. A report that does not name its
snapshot cannot be reproduced after the corpus changes.

## The knowledge base screen

Every field the issue asks for: source type, version, jurisdiction, owner, status, last indexed, scope.
**Attention first** — failed and pending rows sort above ready ones, because a screen that hides a
failed upload below thirty ready ones is a screen where the failure is not seen.

### The delete confirmation

"Are you sure?" tells the reader nothing. This screen says what will go, what will survive, and which
reviews cited the document:

```
- removes 1 vector(s), 1 cache entr(ies), 1 source blob(s), 0 report(s);
  1 backup(s) are retained until their retention date; 1 audit record(s) are kept
- This cannot be undone: no.
- These reviews cited it and will no longer be reproducible from the corpus: run-2026-12-01
```

And a role that may not write sees **Not permitted**, not a disabled button.

### No private upload in the public demo

`render_public_demo_block()` returns the screen. It is a rendered fact rather than a deployment note.

## The acceptance criterion, proven

> A source can be added, approved, used in an audit, retired and deleted **without an operator
> touching the database**.

```bash
python scripts/kb.py add --file retention.md --owner anna --jurisdiction EU \
    --authority policy --effective 2026-01-01 --scope acme/DEMO-FIN
python scripts/kb.py approve --id DEMO-FIN-doc-001 --reviewer reviewer-1 --scope acme/DEMO-FIN
python scripts/kb.py audit --run run-2026-12-10 --scope acme/DEMO-FIN
python scripts/kb.py retire --id DEMO-FIN-doc-001 --scope acme/DEMO-FIN
python scripts/kb.py delete --id DEMO-FIN-doc-001 --scope acme/DEMO-FIN \
    --role corpus-owner --confirm DEMO-FIN-doc-001
```

```
✓ added DEMO-FIN-doc-001 (pending)
✓ DEMO-FIN-doc-001 is ready, indexed 2026-12-10T12:00:00Z
✓ run run-2026-12-10 pinned 1 source(s), digest e3908aa8c99f59cc41c630747513874a
✓ DEMO-FIN-doc-001 is retired
✓ deleted DEMO-FIN-doc-001
```

The script's only storage is a JSON state file; the application's database is never opened.

## What is not done

| Missing | Consequence |
| :-- | :-- |
| Wiring the lifecycle into the running pipeline | the retriever still reads the bundled corpus; this is the store, not the connection |
| Actual DOCX text extraction | format is validated, text is not parsed |
| Network egress verification | the scan covers content, not outbound calls |
| Role model beyond `WRITE_ROLES` | two roles, no per-document permissions |
| Multi-tenancy | explicitly out of scope — see #26 |
