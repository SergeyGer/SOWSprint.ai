# The synthetic customer corpus

DATA-402 (#126). 30 documents and 15 contracts across three fictional customers.

---

## Why generated and not written by hand

The benchmark needs documents whose answers are **known** — where a claim about a retention period is
supported by one policy, contradicted by a contract, and absent from a third document by design.

Real customer documents cannot be committed. Hand-written ones drift: a value changed in one place
and not another turns a labelled case into a mystery.

So the corpus is generated from a **parameter matrix**, and the labels are derived from the same
matrix.

## The three customers

From the specification's illustrative matrix — "invented fixtures, not industry standards":

| Rule | DEMO-FIN | DEMO-IND | DEMO-CLOUD |
| :-- | :-- | :-- | :-- |
| Retention after termination | 12 months | 24 months | 6 months |
| RTO / RPO | 4 h / 60 min | 8 h / 120 min | 2 h / 15 min |
| Availability target | 99.9% | 99.5% | 99.95% |
| External LLM | Prohibited | Approved, non-confidential only | Approved with redaction |
| Termination notice | 30 days | 60 days | 14 days |
| Liability cap | £500,000 | £250,000 | £1,000,000 |

Three customers, deliberately different enough that a cross-customer leak is **visible rather than
subtle**.

## What is generated

**10 documents per customer × 3 = 30:**

| Document | Covers |
| :-- | :-- |
| Data Classification Policy | information security |
| Records Retention Policy | data retention, legal hold, supersession |
| Security Logging Standard | information security |
| Acceptable Use Policy | information security |
| Access Control Policy | information security |
| Incident Response Policy | disaster recovery |
| Supplier Code of Conduct | vendor management |
| Business Continuity Policy | disaster recovery, RTO/RPO, availability |
| AI Usage Governance Standard | AI governance |
| Change Management Policy | software lifecycle |

**5 contracts per customer × 3 = 15:**

| Contract | State |
| :-- | :-- |
| Master Services Agreement | **clean** — agrees with the policy matrix |
| Data Processing Agreement | **clean** |
| Support Schedule | **defective** — availability contradicts the policy |
| Hosting Terms | **defective** — no liability cap at all |
| Professional Services Schedule | **defective** — obligation with no measure |

## Defects are declared, not emerged

A contract is defective because a **fault manifest** lists the claim, the expected verdict and the
reason — not because a generator made a typo.

| Fault | Verdict | Why |
| :-- | :-- | :-- |
| Support Schedule | `CONTRADICTED` | states 99.80% where the policy says 99.9% |
| Hosting Terms | `NOT_FOUND` | the document contains no limitation of liability, so the claim is unsupported *here* |
| Professional Services | `REQUIRES_REVIEW` | "as appropriate" carries no deadline, threshold or measure |

**An unlabelled defect is a benchmark failure counted as a corpus success.** That is why
`faults.json` is a **separate artefact** from `manifest.json`: a defective document must not be
mistaken for a broken generator, and a generator bug must not be mistaken for a declared defect.

## Every document says it is synthetic

The label appears in the title block, in the body, and in the manifest:

> SYNTHETIC TEST DATA — fictional customer, not a real policy or contract

A corpus that reads like a real customer's policy will eventually be mistaken for one.

## Spans are computed, not assumed

Every section records its exact character range in the rendered document. Spans are calculated from
the output as it is written, so a section that moves when the parameter matrix changes takes its
citation with it.

The build script **re-reads what it wrote** and checks every span extracts non-empty text inside its
own document — a generator that cannot verify its own output is a generator whose labels nobody can
trust.

```bash
python scripts/build_synthetic_corpus.py          # write
python scripts/build_synthetic_corpus.py --check  # verify only
```

```
✓ corpus verifies: 30 documents, 15 contracts, 9 declared faults, every span inside its document
```

## Layout

```
data/customer_corpus/synthetic/
├── manifest.json          every document, its hash, version, owner and section spans
├── faults.json            the declared defects, separate from the documents
└── DEMO-FIN|DEMO-IND|DEMO-CLOUD/
    ├── documents/         10 policy and standard documents
    └── contracts/         5 contracts
```

## What is not done

| Missing | Consequence |
| :-- | :-- |
| DOCX and PDF renderings | Markdown only; the parser is not exercised on the other formats |
| The 240-claim golden dataset | the faults are 9 labels, not a benchmark — DATA-404 |
| Version 2 documents | the schema supports supersession and the policy text describes it, but no second version is generated |
| Cross-document `references` | contracts mention policies by title, but no machine-readable reference edge exists yet |
