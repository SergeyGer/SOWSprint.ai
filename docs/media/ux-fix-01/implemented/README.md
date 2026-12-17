# Implemented-UI evidence — audit review page

Captured 2026-12-17 from the running `demo/audit_contract_app.py` at 1440, 1024 and 390 px (full-page).

| File | View |
| :-- | :-- |
| `overview-1440.png`, `overview-1024.png`, `overview-390.png` | Overview: disclosure, automated assessment counters, review workflow counters, export buttons |
| `findings-1440.png`, `findings-1024.png`, `findings-390.png` | Findings view with per-finding assessment and next action |

Measured horizontal overflow: **0 px** at all three widths in both views.

Automated browser tests: `SOWSPRINT_AUDIT_URL=http://127.0.0.1:8502/ pytest tests/test_audit_page.py -q` — 5 passed
(rendering at all widths, manual-review state, evidence panel opens, Back returns to the workspace, and the
operational-error view).
