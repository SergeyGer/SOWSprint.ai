# FIN-510 — public claims reconciliation

Working checklist for aligning README, Wiki and preview notes with the measured state. The design review requires
that public materials **not** claim an "enforceable" or "legally validated" contract, not present illustrative
figures as measured ones, and preserve the failed acceptance.

## Stale or unsupported claims found (2026-12-16)

| Where | Claim | Required treatment |
| :-- | :-- | :-- |
| `README.md:9` | "produces an **enforceable**, jurisdiction-aware ..." | Replace: a **reviewed** draft / reviewer assistance; no enforceability claim. |
| `README.md:16` | tests badge `tests-626 passing` | Regenerate from the current test run; badge is generated, never hand-edited. |
| `README.md:233` | "Time to first draft **90–210 seconds**" | Keep only if sourced from the offline demo; label as demo measurement, not production SLA. |
| `README.md:235` | "Cost of the drafting itself **$0.05–0.20**" | Label as simulated/offline estimate; live cost depends on provider pricing. |
| `README.md:300` | "... it is **unenforceable** in ..." (about single-regime contracts) | Legal claim; move to a scoped statement about dual-regime obligations, no enforceability assertion. |
| `README.md:395` | "**626 tests** need no network" | Regenerate the count; keep the "no credentials" statement. |
| `README.md:490` | "**626 tests**" footer | Regenerate. |
| `docs/wiki/*` | "483 tests", "90–210 s", cost claims (review finding) | Re-derive from the same sources as the README; remove where no measurement exists. |

## Rules

* one source of truth per figure (test count from the badge generator; acceptance figures from
  `docs/acceptance-reviewer-assistance.md`);
* the original six-class protocol stays **NOT ACCEPTED**, five-class acceptance **FAIL 0.643**; the development
  32b figure is labelled development, never acceptance;
* Reviewer Assistance Mode and the experimental-preview status are stated; conflict detection is experimental;
* no Office documents, no private addresses, English only.

## Status

README edits applied: 'enforceable' and 'unenforceable' wording removed, test counts replaced by the
current badge (1478 passed / 24 skipped), the 90-210 s and $0.05-0.20 figures labelled as offline/demo
measurements. Wiki mirror edits remain.
