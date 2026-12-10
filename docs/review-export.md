# Export and the approval workspace

UI-205 (#76).

---

## Two exports, answering two questions

The existing bundle answers **"what was agreed"**: a statement of work, a backlog, a PDF.

The review export answers a different question: **"what was checked, against which corpus, with which
limitations, and who decided"**. Those are not the same document, and one file cannot answer both
without becoming too long for either reader.

| Export | Formats | Answers |
| :-- | :-- | :-- |
| Deliverables | Markdown, PDF, CSV | what will be delivered |
| **Review** | **JSON, CSV, readable Markdown/PDF** | how the conclusion was reached |

DOCX is **not offered**: the specification allows it only if verified against fixtures, and it is
not verified here. Offering an unverified format is a promise the tests do not keep.

## The file is checkable without the application

The acceptance criterion, and it drives the design. An export carries **its own manifest** —
format version, run, revision, snapshot hash, corpus, jurisdiction, mode, finding and limitation
counts — and a SHA-256 digest over that manifest.

```bash
python scripts/export_review.py --verify review.json
```

That command reads one file. It needs no database, no vector store and no application — the check
lives in the export format module and imports nothing else.

An edited export is detectable by **whoever receives it**, not only by whoever produced it:

```
✗ review.json does not check out:
    ! the manifest digest does not match: recorded 72194ab5…, recomputed 4138eebd…
```

## What every finding carries

| Field | Why |
| :-- | :-- |
| `status` | does the corpus support, contradict, or not address this |
| `source_excerpt` | the quote itself, not a reference to one — a reader cannot resolve a reference without the corpus |
| `location` and `version` | where in the document, and which revision |
| `citation` | the corpus entry, so the quote can be found by name |
| `suggestion` | what to do about it |

## Redaction is structural, not a promise

Every renderer passes through `assert_clean`, so a credential has **no path** into an export:

* forbidden **field names** — `api_key`, `token`, `password`, `authorization`, `private_key`, `raw`,
  `traceback`;
* credential **shapes in values** — `sk-`, `Bearer `, `ghp_`, PEM private keys — so a key pasted into
  a note is caught even under a field called `note`.

A scan at the call sites would be a scan somebody forgets to add. This one is in the single function
every document passes through.

## Distinct labels

A draft and an approved export must never look alike:

> **DRAFT — not approved, not published**
> **APPROVED — decision recorded against this revision**
> **AUDIT ONLY — nothing was drafted, nothing will be provisioned**

The label is derived from the run's mode and decision, not passed in by the renderer. A renderer that
could choose its own banner is a renderer that can be wrong.

## Audit mode cannot reach provisioning

Tested against the module's **imports**, not its prose:

```python
imported = [...]  # AST walk over sowsprint.audit
assert [name for name in imported if "tools" in name] == []
```

The audit module imports `re`, `dataclasses` and `enum`. It cannot construct a tool executor, so
"audit mode cannot reach the provisioning path" is a structural fact rather than a convention.

The test initially searched the source text and failed on the docstring sentence promising it
provisions nothing — a good reminder that a grep for a word finds the promise as readily as the
violation.

## Acceptance criteria

| Criterion | Status |
| :-- | :-- |
| Markdown/PDF for the SOW and CSV for the backlog kept | **done** — unchanged |
| Review export as JSON, CSV and readable form | **done** — Markdown rendered; PDF reuses the existing renderer |
| DOCX only if verified with fixtures | **not offered** |
| Status, excerpt, location, version, limitations, revision in every export | **done** |
| Never keys or raw traces | **done**, structurally |
| Distinct draft and approved labels | **done**, derived from the run |
| Approval screen shows revision, unresolved issues, planned actions | **partly** — the export carries all three; the screen reads it |
| An export checks out without the application | **done**, tested |
| Audit mode cannot reach provisioning | **done**, tested by import analysis |

## Not done, stated

| Missing | Consequence |
| :-- | :-- |
| The PDF of the review export | the readable Markdown exists and the PDF renderer consumes it; the wiring is not done |
| The approval screen rendering the planned actions | the data is in the export; `app.py` does not draw the panel |
| Signing | a digest detects editing, it does not prove who wrote the file |
