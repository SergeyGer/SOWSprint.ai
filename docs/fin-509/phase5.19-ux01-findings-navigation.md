# Phase 5.19 — UX-01 one-click jump to Consolidated findings

**Baseline:** `05b3d3f` (PR #448), Scenario B **Revision 7**.
**Date:** 2026-12-28.
**Status:** complete; changes left uncommitted; **no commit, paid call, approval, publication,
provisioning, Jira/Notion/Film action, verifier/customer contact or external write** was performed.
This workstream did not touch the audit agent's Revision 8 files (`data/scenario_b_live`,
`scenario_b*`, `phase519*` audit trail); that agent concurrently wrote its own new audit entries
during this work. The real Workspace remains Revision 7.

## 1. Defect (independent PR #448 UAT, UX-01)

On Revision 7 the next-action area rendered **two duplicate controls**, `Open consolidated
findings` and `Jump to consolidated findings`, both only toggling a flag/rerendering. The
`Consolidated findings` heading was appended below `At a glance`: measured Y = **1591 px** on
390×844 and **1291 px** on 1440×1000, visibility 0%. The first screen also showed the long
technical gate reason. The independent reproduction is `tests/test_pr448_findings_navigation.py`.

## 2. Fix

* **No duplicate actions.** Removed the second `Jump to consolidated findings` button. Each place
  that offers the shortcut now renders exactly one explicit `Open consolidated findings — 2 unique`
  control (the attached test accepts `Open|Jump to|View|Review ... findings`; only `Open` remains).
* **Findings at the top after one click.** When the flag/query focus is active, the
  consolidated-findings panel is rendered **before** the headline, Next step and At a glance blocks,
  at the top of the main content, in a keyed container (`workspace_findings_top`). The heading is
  therefore rendered in the first screen content on the same rerun. A `Close consolidated findings`
  button above the heading clears the flag/query focus and returns to the normal summary.
* **Deterministic reveal + focus.** A tiny same-origin component script (progressive enhancement)
  polls for the rendered panel, scrolls its keyed container into view inside Streamlit's inner main
  scroll container with room for the fixed header, and focuses the heading (`tabindex="-1"`). It
  contains no user data, changes no server state, and is only a scroll/focus convenience. The
  server-side render-at-top path remains authoritative if JavaScript is unavailable.
* **Register of controls.** Every shortcut calls the same `_jump_to_findings_button` helper, which
  now emits one button. The always-visible second full tab `Consolidated findings` remains read-only
  for browsing, and `Close consolidated findings` is the way back from the top panel.
* **Short user hint on the first screen.** The first screen no longer prints
  `Blocked now: <technical gate reason>`. It now says: “Approval is unavailable until every gate
  check passes. Expand the Approval gate checks section for the detailed checks and their
  results.” The detailed checks remain in the Approval gate checks expander, the mandatory-checks
  dashboard (`Checks & dry-run plan` tab) and the server-side gate/status reasons in reports.
* **Preserved:** Revision 7 status, unique-findings count (2, CF-01/CF-02), next available action,
  compact mode marker (`REAL SCENARIO B REVIEW CONTOUR (mode: real)`), 390 px layout and the
  no-horizontal-overflow invariant.

Code: `demo/pages/6_Run_Approval.py`.

## 3. Test evidence

### Attached navigation test (copied verbatim)

`tests/test_pr448_findings_navigation.py` is the attached file copied byte-for-byte
(SHA-256 `04cc711e5d00c2b2f6254e996af4e657dc34730579153e12d0cdd9db2c8b8e9c`); its assertions were
not modified. It imports the helpers/fixtures from `tests/test_phase517f_workspace_browser.py`
(`browser`, `rev7_running`, `VIEWPORTS`, `_new_page`, `_login`, `_wait_text`,
`_assert_no_horizontal_overflow`), which were kept compatible.

| Run | Result |
|---|---:|
| `tests/test_pr448_findings_navigation.py` (desktop 1440×1000 + 390×844) | **2/2 passed** |
| `tests/test_phase517f_workspace_browser.py` | **4/4 passed** |
| `tests/test_phase516d_workspace_browser.py` + `tests/test_phase517_uat_remediation_browser.py` | **21 passed** |
| `tests/test_phase517e_workspace_browser.py` + `tests/test_phase515c_workspace_browser.py` | **19 passed** |

The old browser assertion requiring the duplicate `Jump to consolidated findings` button was
replaced with the new contract: no `Jump to` button, at least one explicit findings shortcut, then
one click on the first shortcut. This is stronger than the old check and matches the independent
UX-01 requirement; no other browser assertion was weakened. The Phase 5.17F first-screen test still
checks the multi-viewport, unique-findings, mode-marker, collapsed-prose and CF source conditions.

### Screenshot measurement (real Revision 7 app)

Captured by `scripts/phase519_workspace_nav_screenshots.py` against the restarted real app
(`http://127.0.0.1:8517`, PID **2316473**; synthetic app `http://127.0.0.1:8518`, PID **2316527**;
both loopback-only, started 2026-12-28). Six screenshots + `screenshot-manifest.json` are under
[`docs/fin-509/workspace-5.19-nav/`](workspace-5.19-nav/):

| Viewport | Heading Y after one click | Heading visible ratio | Focus | Horizontal overflow |
|---|---:|---:|---|---|
| 1440×1000 | 152 px | 1.00 (100%) | `Consolidated findings …` heading | none |
| 390×844 | 152 px | 1.00 (100%) | `Consolidated findings …` heading | none |

Files: `01-real-rev7-before-open-{desktop,mobile}.png`,
`02-real-rev7-after-open-{desktop,mobile}.png`,
`03-real-rev7-closed-{desktop,mobile}.png`, plus
[`screenshot-manifest.json`](workspace-5.19-nav/screenshot-manifest.json). The before screenshots
show the compact mode marker, Rev7 status, 2 unique findings, the single Open action and the short
gate hint; the after screenshots show the heading at the top, the Close control and no horizontal
overflow; the closed screenshots show the normal summary restored. The manifest contains no
password, token, API key or external address.

### How to reproduce

```bash
.venv/bin/python -m pytest -q -o addopts="" tests/test_pr448_findings_navigation.py --tb=short
.venv/bin/python -m pytest -q -o addopts="" tests/test_phase517f_workspace_browser.py --tb=short
# after (re)launching the real/synthetic loopback apps:
.venv/bin/python scripts/phase519_workspace_nav_screenshots.py --pid 2316473
```

The navigation test starts its own isolated temporary server from the frozen Revision 7 fixture, so
it is independent of the long-running 8517/8518 apps. If Chromium is unavailable the browser tests
skip (NOT RUN), not pass.

## 4. App processes and URLs

| Contour | URL | PID | Notes |
|---|---|---:|---|
| Real Scenario B, Revision 7 isolated copy | `http://127.0.0.1:8517` | 2316473 | loopback-only, read-only copy; no real decision |
| Synthetic demo | `http://127.0.0.1:8518` | 2316527 | SYNTHETIC TEST STATE; local ledger only |

Both were restarted after the code changes (old PIDs 1870950/1870972 terminated) with
`scripts/phase516d_workspace_launch.py`, `--address 127.0.0.1`, credentials file mode 600. The audit
agent's Phase 5.19 processes/ports and Revision 8 data were not touched. Local credentials were
never printed in the report, screenshots or manifest.

## 5. Remaining gaps

* The script-level scroll/focus is progressive enhancement. If a browser blocks component scripts,
  the heading is still rendered at the top of the main content; a user who activated a shortcut near
  the top will see it, but an arbitrary preserved scroll position may require manual scroll. Browser
  automation in this repository passes with JavaScript enabled.
* No real decision/publication was performed on Revision 7. The real app's blocked state is
  preserved.
* Full-suite execution is deferred to the lead/CI because the parallel audit agent owns the
  Scenario B Revision 8 tests/processes; all targeted workspace browser suites and the attached
  navigation test were run.
