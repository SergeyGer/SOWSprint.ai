# The public demo

UI-206 (#77).

---

## It declares what it is

A visitor arriving with a clean browser profile has no credentials. An interface that silently
degrades to an offline engine while its labels still say "GPT" is **a lie the visitor cannot check**.

So the demo says what it is, on the first screen:

> This is a **sample**, not a live system.
>
> - Synthetic sources only — no customer data, no private corpus.
> - Deterministic engine — **no cloud model is called**, and no API key is needed.
> - 2 cases: draft and audit.
> - Every figure on these screens is computed from the checked-in sample (digest `cf0a56e4da17c3d8`).

## Two cases

| Case | Shows |
| :-- | :-- |
| **Draft** | triage → clarification → statement of work → blueprint → backlog |
| **Audit** | a contract checked against the customer's own retention policy |

The audit case is deliberately **not a success story**. It contains all three verdicts:

| Claim | Verdict |
| :-- | :-- |
| Records are deleted within 12 months | **supported** — the policy says so |
| Records are deleted within 24 months | **contradicted** — the policy in force says 12 |
| The Supplier holds ISO 27001 certification | **missing evidence** — absent from the snapshot |

A demo that only shows findings being confirmed teaches the visitor nothing about what the tool is
for.

## Every figure is reproducible

`figures()` computes the counts and a digest from `DRAFT_CASE` and `AUDIT_CASE` at render time. The
test recomputes them independently, so a figure that drifts from the sample **fails a test** rather
than misleading a visitor.

```
cases: 2 · audit claims: 3 · supported: 1 · contradicted: 1 · missing: 1
sample digest: cf0a56e4da17c3d8
```

## Screenshots are tested, not merely taken

`scripts/demo_screenshots.py` renders the demo in headless Chromium at **desktop (1280×900)** and
**mobile (390×844)** and asserts what a visitor would actually see:

| Check | Why |
| :-- | :-- |
| No sideways scroll | the failure mode of every fixed-width layout on a phone |
| No literal `**` or backticks | unrendered Markdown is a visual defect, not a formatting preference |
| Body does not collapse | a layout that renders "correctly" at 0 px wide |
| Required text present | the home screen declares the sample; the audit screen shows three verdicts |

### What the screenshots caught

Two real defects, neither visible from the code:

1. **Literal asterisks on every screen.** The `render_*` functions return Markdown because Streamlit
   renders it natively; a raw HTML page does not. The screenshot showed `**Records are deleted…**`
   and backticks verbatim.
2. **160 px of horizontal scroll on mobile.** A long unbroken token — the sample digest inside inline
   code — pushed the page sideways.

Both are now regression-tested.

## What the demo cannot do

| Missing | Consequence |
| :-- | :-- |
| **A narrated 60–90 s video** | not produced: there is no recording of a human narration in this environment, and a silent screen capture would not be the deliverable the issue asks for |
| Wiki screenshots | the PNGs exist in `docs/demo-screenshots/` and the README links them; the Wiki pages are not yet updated |
| Streamlit wiring | `src/sowsprint/ui/demo.py` is the content; `app.py` does not yet render it |
| Retrieval diagnostics beyond the sample | the Technical details block reports the sample, not a live retriever |

## Reproducing it

```bash
python -m playwright install chromium
PLAYWRIGHT_BROWSERS_PATH=$PWD/.cache/ms-playwright \
  python scripts/demo_screenshots.py
```

```
✓ 2 screen(s) × 2 viewport(s) render correctly, screenshots in docs/demo-screenshots
  figures: 3 claims — supported 1, contradicted 1, missing 1
```
