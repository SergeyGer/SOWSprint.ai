# Public reference corpus: acquisition report

DATA-401 (#125). Executed on the deployment host, 10 December 2026.

---

## What was fetched

Eight registered sources, all **DOWNLOADED and format-valid**, verified on the host that fetched them.

| ID | Source | Bytes | Format |
| :-- | :-- | --: | :-- |
| GL-01 | GitLab: Data Classification Standard | 2.20 MB | HTML |
| GL-02 | GitLab: Security Logging Standards | 2.19 MB | HTML |
| GL-03 | GitLab: Records Retention & Disposal | 2.19 MB | HTML |
| GL-04 | GitLab: Internal Acceptable Use Policy | 2.20 MB | HTML |
| UK-01 | UK Model Services Contract: consolidated schedules | 1.07 MB | DOCX |
| UK-02 | UK Model Services Contract: core terms | 0.17 MB | DOCX |
| CUAD-01 | CUAD v1 annotated contracts | **38.27 MB** | JSON |
| NIST-01 | NIST CSF 2.0 white paper | 1.45 MB | PDF |

Total ~49 MB. Every file passed the kit's format validation — HTML has a doctype, the DOCX files
contain `word/document.xml`, the PDF starts with `%PDF-`, and the CUAD JSON has the expected
top-level shape.

## The verification that matters

`--verify` re-reads each file and checks three things in order:

1. the state recorded at download is `DOWNLOADED`;
2. the SHA-256 still matches the byte count and hash in `download_report.json`;
3. where the registry carries a **publisher-attested** hash — CUAD — the file matches **that** too.

The distinction is worth keeping: a hash computed locally proves the file has not changed since it
was written. A hash from the publisher proves the file is the file. Only CUAD has the second, and
the kit records the difference rather than blurring it.

```
OK GL-01   OK GL-02   OK GL-03   OK GL-04
OK UK-01   OK UK-02   OK CUAD-01  OK NIST-01
```

## What is committed, and what is not

| Committed | Not committed |
| :-- | :-- |
| the acquisition kit — registry, downloader, checksums | the downloaded bytes |
| this report: ids, hashes, byte counts, licences | `raw_review/`, 50 MB, gitignored |
| the smoke fixture (original synthetic material) | the specification .docx (private repository) |

**Decisions with reasons:**

* **Third-party text is not committed.** Public access is not unrestricted reuse, and a 38 MB CUAD
  JSON under CC BY 4.0 has no business in a repository under a different licence.
* **The specification .docx stays in the private repository** — the standing rule for documents that
  assign work.
* **The kit is committed** because it is ours: a registry with verified addresses, a downloader and a
  checksum list is what makes the acquisition reproducible rather than a claim.

## Licensing, kept separate from the data

| Source | Rights |
| :-- | :-- |
| GitLab handbook | CC BY-SA 4.0 |
| UK Model Services Contract | OGL v3.0 generally; individual documents inspected |
| CUAD | CC BY 4.0 |
| NIST CSF 2.0 | US public domain generally |

**The assets are not all MIT**, and the registry keeps them in separate licence domains. Public
access is not unrestricted reuse: upstream notices stay, and the third-party text is never relicensed
under the project's own terms.

## Re-running it

```bash
python data/public_corpus/fetch_public_corpus.py --list
python data/public_corpus/fetch_public_corpus.py --fetch --out ./raw_review
python data/public_corpus/fetch_public_corpus.py --verify --out ./raw_review
```

The kit refuses to overwrite an existing acquisition: a second run needs a new `--out` folder,
because **a released snapshot is not replaced**. That is the same rule the corpus schema enforces for
document versions.

## What this does not give us

| Missing | Consequence |
| :-- | :-- |
| Indexing | the bytes are on disk and nothing has parsed them — DATA-403 |
| The synthetic customer corpus | DATA-402 — the public sources are examples and guidance, **not customer policies** |
| A golden dataset | DATA-404; there is nothing to annotate until DATA-402 exists |
| NIST structured Core export | the registry names it as a follow-up artifact requiring licence review |

The public sources are reference material. They are not binding on any customer, and the corpus does
not treat them as such.
