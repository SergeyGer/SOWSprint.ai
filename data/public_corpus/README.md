# SOWSprint.ai public corpus acquisition kit v1.0

**No external dataset bytes are included.** Network DNS/download restrictions prevented retrieval in the authoring environment. The eight entries are acquisition targets, not downloaded assets. This kit contains a source registry, downloader and a tiny synthetic smoke fixture. It does not claim to contain the complete CUAD release or any private customer documents.

## Acquire on a network-enabled VPS or NUC
Python 3.11+ (standard library only). Run from this directory:

```bash
python fetch_public_corpus.py --list
python fetch_public_corpus.py --fetch --out ./raw_review
python fetch_public_corpus.py --verify --out ./raw_review
```

All downloads are placed in a review directory, never automatically indexed or published. `download_report.json` records each attempt, final URL, timestamp, byte count, SHA-256 and state. Failure produces nonzero exit. An expected CUAD SHA-256 is copied from the publisher file page; mismatch must be investigated, not silently accepted. Other hashes are computed locally, not publisher attestations. Re-run verification before use. For a changed source, update the registry in a reviewed commit and freeze the resulting file hash. Do not overwrite a released snapshot.

The original CUAD page is https://www.atticusprojectai.org/cuad/ ; datasheet: https://huggingface.co/datasets/theatticusproject/cuad/tree/main/CUAD_v1 . The 40.1 MB JSON is the selected machine-readable annotated corpus; original PDFs and other formats are optional follow-up. NIST structured Core: https://csrc.nist.gov/projects/cybersecurity-framework/filters — export JSON or Excel without filters and register it as a new artifact after license review. UK Front Sheet (optional): https://www.gov.uk/government/publications/the-model-services-contract-front-sheet-england-wales .

## Licensing and source scope
See manifest.json for each source, rights reference and review condition. Public access is not unrestricted reuse. GitLab Handbook CC BY-SA 4.0: https://creativecommons.org/licenses/by-sa/4.0/ ; CUAD CC BY 4.0: https://creativecommons.org/licenses/by/4.0/ ; GOV.UK terms: https://www.gov.uk/help/terms-conditions . NIST FAQ discusses reuse outside the US. Keep upstream notices, retain separate license domains, do not relicense third-party text as MIT. Review individual documents and attachments before redistribution; do not commit raw_review or private files to GitHub. Public sources are examples/guidance/templates, not automatically binding customer policies or law.

The smoke fixture is original synthetic material and is not an independent benchmark. It demonstrates exact evidence locators and customer isolation. Follow the companion technical specification for production-size synthetic data, held-out labels and migration.
