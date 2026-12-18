# Workspace — Quick Start (primary interface)

The **Workspace** is the primary product interface of SOWSprint.ai. It covers SOW drafting, delivery planning,
contract audit with evidence, finding resolution and reviewer decisions, revision-bound approval, and export.
**Chainlit is a legacy conversational interface** and is not required to install, launch or evaluate the product.

## Run the Workspace (public demo)

```bash
pip install -r requirements-dev.txt
streamlit run demo/streamlit_app.py --server.port 8503
```

Then open http://127.0.0.1:8503/Contract_Workspace (or the root URL). The sidebar links every primary screen:

| Page | What it is for |
| :-- | :-- |
| Contract Workspace | Home: two primary paths, management summary from real case records, recent cases |
| Cases | Case list with workflow status, automated findings and outstanding actions |
| Delivery plan | Twelve-week milestone timeline; owners, dependencies, acceptance criteria |
| Review & approval | Findings, reviewer decisions, correction outcomes, revision-bound approval |
| Run approvals | Runs waiting at the approval gate (revision saved before the interrupt): decisions, approval, publication eligibility, PDF/Word export |
| Draft a SOW | Deterministic offline pipeline: brief in, SOW + delivery plan + compliance audit out |
| Audit a contract | Audit a sample contract against the customer's approved reference documents; evidence, decisions, export |

The demo runs offline on synthetic data — no credentials, no network calls, nothing provisioned.

## Workspace flow for a generated Statement of Work

1. Draft a SOW; the run stops at the approval gate. The revision is saved **before** the approval interrupt.
2. Open **Run approvals**; the run is listed with its snapshot digest and findings.
3. Record a decision for every finding (a correction stays open until verified or covered by an authorised exception).
4. **Approve this revision**; the approval is bound to that digest only. A changed document invalidates it.
5. Publication becomes **eligible** only when every finding is resolved and this exact revision is approved; export
   the review as PDF or editable Word.

## Chainlit — legacy conversational interface

Chainlit remains for existing functionality and optional conversational interactions. It keeps the audit gate,
allows drafting, automated assessment and draft export, and directs reviewers to the Workspace for formal
decisions and approval. **Legacy approval does not grant publication or provisioning authority:** the publication
policy reads the review state recorded in the Workspace (`review_outstanding`), and a missing or stale state blocks.

## What the product does not claim

* Verification acceptance remains **FAIL 0.643** (five-class macro-F1 0.643 vs 0.80); no threshold was lowered.
* Conflict detection is experimental and may miss incompatible requirements.
* Automated findings assist human review; **Manual review required** is never approval.
* This preview is not a legally validated autonomous auditor.
