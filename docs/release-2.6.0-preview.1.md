# Release notes — v2.6.0-preview.1 (experimental preview, not stable)

**Status: prepared, not published.** This is an experimental reviewer-assistance preview. It is **not** a
production-qualified release and **not** a legally validated autonomous contract auditor. The mandatory
verification acceptance criteria **have not been satisfied**, and the preview must not be presented as if
they had.

The stable release remains **v2.5.0**.

---

## What this preview adds

### Reviewer Assistance Mode (product-facing five-class view)

The six-class internal verdict model is preserved unchanged. What a reviewer sees is mapped:

| Internal | User-facing |
| :-- | :-- |
| SUPPORTED / CONTRADICTED / CONFLICTING_EVIDENCE / NOT_APPLICABLE | unchanged |
| NOT_FOUND, REQUIRES_REVIEW | **Manual review required** |

Operational states (retrieval failure, unavailable service, invalid assessment) are a **non-verdict** state —
they are never shown as a missing-evidence finding. **Manual review required is never approval and never
authorisation for live provisioning.**

### Journey B — audit an existing contract

`demo/audit_contract_app.py` (and the public Streamlit sidebar entry): pick or upload a contract, choose the
**authorised customer corpus**, run the audit, read findings with evidence and limitations, export JSON.
`audit_contract(..., customer=)` cites only that customer's corpus. **4 browser tests pass** at 1440/1024/390.

### Live Journey A with real provisioning

Executed with live credentials: audit passed (score 0.8, `degraded: false`), approval gate clicked, **34 calls
succeeded — Jira project NWLANA, issues NWLANA-1…32, one Notion page.** Requires owners' credentials.

### Verification improvements (internal)

* absence asked as its own question; conflicts decided before absence; shortened customer names recognised;
  `percent`/`degrees`/`calendar days` parsed as measures; conflict precedence;
* identifier-based semantic-assessment contract (7b: 0.762, **32b: 0.821** development macro-F1 on the
  independent dev split), **behind a disabled-by-default flag**;
* reproducible acceptance outcomes preserved: **independent acceptance FAIL, macro-F1 0.643**.

---

## What is NOT in this preview, stated plainly

| Not included / not established | Why |
| :-- | :-- |
| The original six-class acceptance | **NOT ACCEPTED** — macro-F1 gate missed; held-out acceptance run failed |
| The Reviewer Assistance acceptance | **FAIL on macro-F1 0.643**; five of six numeric criteria passed |
| Reliable CONFLICTING_EVIDENCE detection | **0 of 5** on the frozen acceptance split; deferred research item |
| Live Qdrant/PostgreSQL in the live journey | the live journey used the memory/hash store |
| Journey B inside the Chainlit app | currently a Streamlit page only |
| FIN-508 public audit run | visible in the public sidebar; public run not verified automatically |
| FIN-506 fully local NUC deployment | awaits a WSL2 maintenance window |
| FIN-509 film | not recorded from the accepted release candidate |
| Quality reproducible on every draft | the live run passed at 0.8; earlier drafts failed with blocking findings |

No threshold was lowered, no verdict class removed or merged, and the frozen acceptance dataset was not tuned
against.

---

## Verified evidence index

| Evidence | File |
| :-- | :-- |
| Independent acceptance (FAIL 0.643) | `docs/acceptance-reviewer-assistance.md` |
| Experimental A–D results | `docs/experiments-a-d.md`, `docs/experiment-assessors.md` |
| Live provisioning | `docs/fin-501-live-provisioning.md` |
| Public demo evidence & limitation | `docs/fin-508-public-demo.md` |
| Acceptance matrix | `docs/acceptance-matrix.md` |
| Calibration / held-out | `docs/calibration.md` |
