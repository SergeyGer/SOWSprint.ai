# The versioned payload schema, and migrating to it

RAG-102 (#65).

---

## Why a payload schema is not a detail

A stored payload is a claim about how to read a report that cited it: which document version the
text came from, where in that document it sat, what was said about it. Changing the shape of that
claim is a migration, and a migration done in place on the only copy is how a corpus gets lost.

## What v2 adds

| Field | Why it has to be stored |
| :-- | :-- |
| `corpus_id` | two corpora can hold the same chunk id; an unscoped id is a coincidence, not an identity |
| `document_version_id` | a finding produced against an older version must resolve **that** version |
| `source_start` / `source_end` | a citation can be quoted and verified |
| `source_hash` | a report can prove the text has not changed underneath it |
| `section_path`, `parent_section_id` | a result can be reported at the right level of the tree |
| `paragraph_ids` | two clauses inside one paragraph are distinguishable |
| `discourse_roles` | what kind of statement it is; empty means **not known**, which is a valid answer |
| `argument_chain_id`, `related_chunk_ids` | only stated relationships, never inferred |
| `schema_version` | read this before trusting any other field |

**Scoped point identity.** `point_id_for` now takes the corpus and version. Called with the
defaults it returns exactly what it returned before, so existing indexes keep their point ids —
the scoping only separates things that were previously colliding silently.

## The rules the migration enforces

1. **Never recreate the only copy.** A destructive path requires a backup path.
2. **Dry run first.** Planning is read-only and reports exactly what applying would do.
3. **Validate before switching.** The new collection is built beside the old one and checked —
   counts, schema version, surviving chunk ids — while the old one still serves queries.
4. **Keep the previous collection.** Switching is an alias change; the old data stays addressable.
5. **Repeatable.** Running twice is a no-op, not a second migration.

## How the switch works

Qdrant cannot rename a collection, and a name cannot be both a collection and an alias. So the
first migration copies the current data to `<name>__prev_<date>`, frees `<name>`, and points an
alias at the new collection. A rollback is then a second alias move:

```
--apply     corpus ──alias──▶ corpus__v2_<date>
            corpus__prev_<date>        (kept, old schema)

--rollback  corpus ──alias──▶ corpus__prev_<date>
```

## Commands

```bash
python scripts/migrate_corpus.py --dry-run
python scripts/migrate_corpus.py --apply --backup data/backups/corpus-before-v2.json
python scripts/migrate_corpus.py --rollback --previous corpus__prev_20261209
python scripts/migrate_corpus.py --restore data/backups/corpus-before-v2.json
```

Exit codes: `0` success or nothing to do, `1` refused or failed validation, `2` the store does not
answer.

## A defect the validation caught

The first version appended to an existing target collection instead of replacing it. Running the
same migration twice on one day produced **ten points from five**, and the only reason it was seen
is that the count is checked before the switch.

Repeatability has to be built in, not verified afterwards: a target collection is scratch space,
never the only copy, so an existing one is discarded rather than appended to.

The same test run also exposed a rollback path that tried to *copy* rather than re-point. Rolling
back now detects that the current name is an alias and moves the alias, leaving both real
collections intact.

## Sparse statistics belong to the snapshot

BM25 statistics are corpus properties: document frequency and average length are computed over the
documents that exist. A statistics file fitted on a previous corpus produces scores that look
plausible and a ranking that is wrong — the worst shape of defect, because nothing fails.

So the statistics carry a **fingerprint** of the texts they were fitted on. It is order-independent
(the same documents ingested in a different order force no refit), and `load_or_refit_bm25` now
refits and rewrites the file when the fingerprint does not match the collection.

### And the vectors depend on the statistics

The second half is less obvious and was missing entirely. Document weights are normalised by the
average length:

```
norm = k1 * (1 - b + b * length / avg_length)
```

so a refit invalidates **every stored sparse vector**, even though the text did not change. A refit
that updates only the statistics file leaves the index internally inconsistent: queries are encoded
with the new IDF, documents with the old lengths.

`recompute_sparse_vectors` refits, saves, and rewrites every sparse vector. Dense vectors are left
alone — re-embedding would cost money to reproduce identical numbers, because the text is the same.

The migration plan reports `sparse stats stale` so an operator sees the refit coming rather than
discovering it in a retrieval quality report.

## Old reports resolve old versions

A payload upgrade is not the only thing that changes text under a citation: a document can be
revised and re-indexed. The chunk id stays the same, because it is derived from the document and the
span.

**A chunk id alone is not an identity across versions.** Two versions of the same clause share it,
and a store keyed by the id alone can hold only one — the older one disappears, and every report
citing it resolves to text it was never written about. Points are now keyed by
`corpus | document version | chunk id`, so both versions coexist.

`rag.resolve` turns a citation into one of four states:

| Status | Meaning |
| :-- | :-- |
| `exact` | the cited version was found and its text still hashes to what the report recorded |
| `changed` | the version exists but the text no longer matches the recorded hash |
| `superseded` | that version is gone; the chunk exists at other versions, named in the note |
| `missing` | nothing matching the citation is in the store |

Only `exact` is usable as evidence. Unversioned citations — everything written before this existed —
still resolve, and say that they carry no version.

## What is still not done

| Missing | Consequence |
| :-- | :-- |
| Re-embedding on text change | a payload upgrade does not change text, so vectors stay valid; a corpus whose *documents* changed needs re-indexing, which this does not do |
| Multicorpus query routing | the filter supports `corpus_id`; no code chooses a corpus yet |

These are recorded rather than implied to exist.
