# Auditing a contract somebody else wrote

Read-only review mode. #27.

The pipeline drafts and audits its own output. This reads a contract that already exists — from
another party, in their structure, with their numbering — and reports what is wrong with the text.

---

## Why it cannot reuse the existing Critic

The Critic compares headings against the template the Architect produced. A clause the template
expects but the draft omits is a finding.

Handed somebody else's contract — which has its own structure and no relationship to our template —
it reports **every clause as missing** and scores the document zero. That is a failure of the audit,
not of the contract.

So this module uses no template at all. Every check reads the document's own text:

| Check | Question it asks | Severity |
| :-- | :-- | :-- |
| Ambiguous language | can this obligation be enforced as written? | blocking |
| Unquantified obligation | can compliance with this be tested? | advisory |
| Empty clause | does this numbered section say anything? | blocking |
| Numbering | do two clauses share a number, so a cross-reference is ambiguous? | blocking |
| Missing category | does the contract address payment, termination, liability, confidentiality, data protection, governing law? | blocking |

The categories are detected **by subject matter, not by heading**. A contract may call the payment
section "Fees", "Consideration", "Charges" or "Commercial Terms"; all four satisfy it.

## The three exit states

| Code | Meaning |
| --: | :-- |
| 0 | clean |
| 1 | blocking findings |
| 2 | the document could not be read, or the format is not supported |

`clean` and `could not read it` returning the same code is how a broken pipeline reports success.
The third state exists so a caller can tell them apart without parsing stderr.

## Formats

`.md`, `.markdown`, `.txt` and `.docx`.

**PDF is refused, deliberately.** Extracting text from a PDF loses the clause structure the audit
depends on — numbering, headings and section boundaries are visual rather than semantic. A silently
degraded parse would produce confident findings about a document the parser never really saw, which
is worse than declining.

For DOCX the limitations are reported rather than hidden: tables, embedded objects, headers, footers,
comments and tracked changes are not read, and the output says how many tables were skipped.

## What it does not do

* **It never modifies the source.** Suggestions are text, not patches. There is no write path.
* **It never generates a delivery plan and never provisions anything.** An audit is read-only; the
  approval gate and the tool executor are not reachable from here.
* **It does not decide whether the deal is fair.** That is a judgement about commercial intent, and
  the text alone cannot supply it. A clean audit means the document is internally sound, not that
  signing it is a good idea.

## Usage

```bash
python scripts/audit_document.py contract.md
python scripts/audit_document.py contract.docx --json review.json
python scripts/audit_document.py contract.md --strict    # advisories also fail the run
```

## Defects found while building it

All three were false negatives or false positives that a template-based check would have hidden,
and each is now covered by a test:

| Symptom | Cause |
| :-- | :-- |
| Every Word document parsed as one clause | the heading pattern required `1.2 Fees` and never matched `1. Fees`, which is what Word produces |
| An "empty clause" reported on every Word document | the document title, which carries no obligation, was checked as a clause |
| Duplicate clause numbers never detected | the numbering check had the same `1.2`-only pattern as the heading detector |

The first one is the instructive one: the Markdown tests all passed because they used `##` headings,
which take a different branch. The untested branch was the broken one.
