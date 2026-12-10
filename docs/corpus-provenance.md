# Corpus provenance

DATA-403 (#127). The foundation the rest of the corpus work depends on.

---

## Why this comes before any corpus

A corpus is a set of claims about where text came from. *"This chunk supports that obligation"* is
only checkable if the chunk knows **which document version** it was cut from, at **which offsets**,
under **which licence**, and whether anything about that document was still under review when it was
indexed.

Building the documents first and the provenance second is how a benchmark ends up unable to say what
its own labels are about.

## The four rules

### Every chunk resolves to a version and a span

Not to a document — a **version**. A clause saying "30 days" and a revision saying "60 days" are the
same document at different points, and evidence that cannot name which one it is cannot be cited.

Spans are offsets into the **original** text, not the normalised one, so a citation is checked
against the file the customer sent rather than against our processing of it. Normalisation is
length-preserving for exactly this reason: collapsing a run of spaces shifts every offset after it.

### Re-ingestion is idempotent

The version id is derived from the normalised text, so re-running an unchanged ingestion produces the
same key and creates nothing:

```
DOC-1@v1-f02162d781f1   ← same text, same id, second ingestion is a no-op
```

Two content hashes are recorded — raw and normalised — because they prove different things: the raw
hash proves the file has not changed, the normalised hash proves the text has not.

### A new version never replaces the old one

Both stay addressable. A report citing version 1 resolves against version 1 after version 2 exists —
which is the property the *citation resolution* module from RAG-102 was built for, and this is the
schema that makes it possible.

### Quarantine is recorded, never silent

| Reason | Meaning |
| :-- | :-- |
| `unknown_licence` | no licence recorded, so reuse cannot be justified |
| `parse_error` | the document could not be parsed into spans |
| `unclear_authority` | it is unclear whose policy this is |
| `checksum_mismatch` | the bytes do not match the recorded hash — **or were never fetched** |
| `no_spans` | the document parsed to nothing citable |

A document silently omitted is a gap nobody knows about.

## Readiness is a decision, not a state

`promote()` returns READY only when `validate()` finds nothing. A corpus with a quarantined document
stays DRAFT — it is *nearly* ready, and the difference is a decision somebody has to record.

A corpus that is "ready with caveats" is a corpus whose caveats nobody reads.

## Licensing is a property of the source

`SourceKind.licensed_for_publication` — synthetic material is ours; **public reference material is
not**. Public access is not unrestricted reuse, and the eight acquired sources carry four different
licences.

The distinction between a locally computed hash and a **publisher-attested** one is kept rather than
blurred: one proves the file has not changed, the other proves it *is* the file. Of the eight
sources, only CUAD has the second.

## Loaded against the real acquisition

```
sources admitted: 8   quarantined: 0
CUAD-01  CC BY 4.0                     38.27 MB  publisher hash: yes
GL-01…04 CC BY-SA 4.0                   2.20 MB  publisher hash: no
UK-01    OGL v3.0                       1.07 MB  publisher hash: no
UK-02    OGL v3.0                       0.17 MB  publisher hash: no
NIST-01  US public domain               1.45 MB  publisher hash: no
```

A registry with no download report quarantines all eight: a source whose bytes nobody fetched cannot
be cited.

## What is not done

| Missing | Consequence |
| :-- | :-- |
| Parsing the acquired bytes into spans | the loader establishes provenance; nothing has parsed the HTML/DOCX/PDF |
| Extending `ChunkPayload` with the new scope fields | the fields exist from RAG-102; the loader does not write them yet |
| Writing the manifest to Qdrant | the manifest is in memory; persistence is the ingestion work |
