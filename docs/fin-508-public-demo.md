# FIN-508 — public Streamlit demonstration

Public URL: **https://sowsprintai-tr52wy95c3da5fg2ewqwj3.streamlit.app/**

---

## What is published

Two journeys in the sidebar of one Streamlit app, both running the offline engine on the bundled synthetic
corpus (Indexed passages: 615):

| Page | Journey |
| :-- | :-- |
| `streamlit app` | **Draft a Statement of Work** — client brief in, SOW + backlog + compliance audit out |
| `Audit an Existing Contract` | **Contract audit** — pick/upload a contract, choose the authorised customer corpus, run the audit, read findings with evidence and limitations, export JSON |

The audit page is `demo/audit_contract_app.py`, reached through a thin wrapper `demo/pages/2_Audit_an_Existing_Contract.py`
so the published page and the browser-tested page are one implementation.

## What is verified, and how

| Evidence | Status |
| :-- | :-- |
| Both pages listed in the public sidebar; SOW form and **Generate** render | **observed in the owner's browser** on the public URL (screenshot reviewed 2026-12-15) |
| Audit page behaviour: findings, evidence, limitations, **Manual review required**, customer-scoped corpus | **4 browser tests pass locally** (`tests/test_audit_page.py`, 1440/1024/390) |
| The public app serves both pages to a headless browser | **NOT VERIFIED** |

## The limitation, stated plainly

Automated verification against the public URL **did not succeed**. Repeated headless Chromium sessions returned an
empty document body after waiting for the Streamlit client to render — the demo loaded once (screenshot of the
main page captured) and then consistently returned nothing. It is not known whether this is a Streamlit
Community Cloud cold start, a bot- limiting path, or a step problem in the check.

**Consequences:**

* the audit journey on the **public** URL has not been exercised by the browser tests — only locally;
* the public demo's SOW journey was likewise not re-verified beyond the rendered main page;
* the screenshot of the public sidebar was reviewed from the owner's browser and is not committed to this
  repository — it contains the owner's personal browser chrome.

## To finish FIN-508

1. open the public URL and run **Audit an Existing Contract** once in a normal browser;
2. record the findings and the `Manual review required` line — that is the missing public evidence;
3. if automated access is wanted, run the check when Streamlit is warm, or use the deployed page's
   health-check endpoint before starting the journey.
