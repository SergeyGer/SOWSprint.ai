# Automated UI quality and the harness dispatcher

INFRA-305 (#82).

---

## What this is, and what it is not

The specification asks for browser suites with screenshots and traces on failure, results uploaded as
CI artefacts, and a dispatcher for remote execution with known pass/fail, timeout and cancellation.

**The dispatcher is real. The quality suite is static, not a browser suite.** Driving a browser needs
a browser, a served application and a network, and none of those exist in the job that runs on every
push. What does exist is the interface's own rendering, as strings.

That is not a downgrade disguised as a plan — the properties that go wrong when nobody is looking
are decidable from those strings, and they are cheap enough to check on every commit. The browser
suite remains open, and is recorded as open.

## Contrast, measured rather than eyeballed

Every text colour is measured against the page and against both surfaces it can appear on. The first
run of this check **failed the palette that had just shipped**:

| Role | Measured | Required |
| :-- | --: | --: |
| `accent` on the strong surface | 4.43 | 4.5 |
| `danger` on the strong surface | 4.33 | 4.5 |
| `neutral` on the strong surface | 2.94 | 4.5 |

Those are not stylistic quibbles. `neutral` at 2.94 is unreadable for anybody with reduced contrast
sensitivity, and it was the colour used for "unrecognised status" — precisely the state a reader most
needs to notice.

The palette now clears AA everywhere, and the check runs on every push so it cannot drift back.

### Compositing is not optional

Semi-transparent surfaces are composited over the page **before** anything is measured against them.
The first version took their channels at face value, which turned a 10%-opacity surface into solid
mid-grey and reported every text colour as failing. An accessibility check that cries wolf is worse
than none: it teaches everybody to ignore the output.

## The other checks

| Check | What it catches |
| :-- | :-- |
| Escaping | user text rendered as live markup — the injection point Chainlit opens by rendering HTML |
| Labels | an interactive element with no accessible text, unusable to anybody not looking at it |
| Hardcoded colours | a hex outside the palette, which drifts from it the first time the palette moves |
| Determinism | the same input rendering differently — if that is false, no rendering test means anything |

## The dispatcher

Every scenario runs in its own process group, is killed as a group on timeout or cancellation, and
reports its exit code, duration and output tail.

| Outcome | Meaning |
| :-- | :-- |
| `passed` | exit 0 |
| `failed` | ran, exit non-zero |
| `timed_out` | exceeded its budget and was killed |
| `cancelled` | never started, or the run was cancelled |
| `errored` | could not start at all |

**`errored` is separate from `failed` on purpose**: "could not start" and "ran and failed" need
different responses, and an exit code cannot distinguish them.

Container scenarios register their container name and remove it in a `finally` that runs even when
the run is interrupted — a cancelled job that leaves a container holding a port is the failure this
exists to prevent.

**It does not retry.** A flaky test that passes on the second attempt is a test whose failure nobody
investigates, and this harness exists to make failures investigable.

## The acceptance criterion, tested

A deliberately broken interface must fail the job. That is asserted directly:

* a low-contrast colour fails with the measured ratio and the required one;
* unescaped user text fails;
* a hardcoded colour fails;
* an unlabelled button fails;
* a non-deterministic render fails.

## What is still not done

| Missing | Consequence |
| :-- | :-- |
| Browser suites with screenshots and traces | the checks above prove properties of the markup, not that a page loads or a click works |
| A remote execution target | the dispatcher runs locally; running on another host is a transport concern it does not implement |
| Interactive accessibility audit | focus order, keyboard traps and screen-reader behaviour need a browser |
