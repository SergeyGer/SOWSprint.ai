# Evidence export and API contract

RAG-106 (#71).

---

## Why a schema and not a shape in code

The evidence report is consumed by the interface, the CLI and — later — by agent hosts through MCP.
Each will be written at a different time by a different person, and a Python dataclass is not a
contract they can read.

**A published JSON Schema is:**

```
schemas/evidence-report-v1.json
$id: https://sowsprint.ai/schemas/evidence-report/v1
```

It is committed, versioned, and a test asserts that the file on disk **matches the validator in
code** — a published schema that drifts from the implementation is worse than no schema.

```bash
python scripts/export_evidence.py --validate report.json
python scripts/export_evidence.py --reproduce report.json      # byte-identical check
python scripts/export_evidence.py --fixture out.json --actor anna
```

## The three acceptance criteria

### It validates against the schema

`additionalProperties: false` throughout, so the schema is a contract rather than a suggestion. An
unknown field is a rejection, not a silent pass.

### It reproduces byte-identically from its snapshot

A report is rendered from a `Snapshot` — the claims, verdicts, corpus references and limitations.
**Nothing outside the snapshot is consulted**, which is what makes reproduction possible rather than
merely likely:

* claims keep their arrival order; nothing is sorted by a value a set iteration could reorder;
* JSON is canonical — sorted keys, fixed separators, `ensure_ascii=False`;
* there is no clock in the renderer.

`--reproduce` rebuilds the report from the snapshot inside the file and compares the bytes. A file
that cannot reproduce from its own snapshot is a screenshot, not an export.

### No keys, no raw traces

The scan runs on the **rendered payload**, at every depth, so a field added later cannot bypass it:

| Checked | Catches |
| :-- | :-- |
| field names | `api_key`, `token`, `password`, `authorization`, `private_key`, `raw_trace` |
| value shapes | `sk-`, `Bearer `, `ghp_`, PEM private keys, `raw_trace`, Python tracebacks |

The second row is the one that matters in practice: a credential pasted into a rationale is caught
even under a field called `rationale`.

## The redacted profile

An evidence report quotes the contract. Sharing it outside the engagement shares the contract text
with it.

| Profile | Carries | For |
| :-- | :-- | :-- |
| `full` | excerpts **and** their digests | the engagement |
| `redacted` | digests only, texts replaced by empty strings | wider circulation |

The digest is kept in both, so a reader can verify that an excerpt existed without seeing it.

Writing a `full` export requires `--actor`: an export that quotes the contract without an
attributable reader is a leak with no trail.

## Separate artefacts

The original contract and the report are **different files**. The report references the contract by
`run_id`, `revision` and `snapshot_hash`; it never embeds the document it is about. That keeps the two
governed by different retention rules — the report outlives the contract.

## No provisioning side effects

Tested by import analysis, not by convention: the evidence module imports `csv`, `hashlib`, `io`,
`json` and `dataclasses`, and cannot reach the tool layer.

## Compatibility

| Property | Guarantee |
| :-- | :-- |
| An older report opens | `schema_version` is checked; unknown claim fields are ignored on reproduce |
| A newer report is refused | `verify_integrity` reports the version mismatch rather than misreading fields |
| The summary is stable | counts by status, computed from the claims rather than passed in |

## Reproducible fixture

`data/eval/evidence-report.fixture.json` and its CSV are committed and used by the tests:

```
✓ evidence-report.fixture.json validates against https://sowsprint.ai/schemas/evidence-report/v1
✓ evidence-report.fixture.json reproduces byte-identically from its snapshot
```

## Not done, stated

| Missing | Consequence |
| :-- | :-- |
| An HTTP API serving the report | the schema and CLI exist; no endpoint |
| MCP tool exposure | the schema is designed for it; no tool is registered |
| Signing | the integrity digest detects editing, it does not prove who wrote the file |
| Prose examples in the Wiki | the fixture and this page are the examples |
