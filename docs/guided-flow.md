# The guided flow

Two journeys, four stages, and a no-evidence state that is a result. UI-202 (#73).

---

## Why a wizard and not a prompt box

The prompt box is the honest interface for someone who already knows what the system does. It is a
poor one for everybody else: the first thing a new user must type is a legal brief, and the first
thing they must discover is that the jurisdiction, corpus and publication mode were decisions they
were never shown.

So the flow opens on a **task**:

| Journey | What it does | What it does not |
| :-- | :-- | :-- |
| **Write a statement of work** | reads the brief, asks what it cannot infer, drafts, audits | — |
| **Check an existing contract** | reads somebody else's document and reports what is wrong | never edits it, never plans delivery, never provisions |

The second row is stated **at the point of choice**, not discovered at the end.

## Four stages, not nine agents

The pipeline has nine nodes with names meaningful to whoever wrote them. Shown to a person waiting
for a contract, `plan_tools` describes the machine rather than what is happening to their document.

| Stage | Reader-facing |
| :-- | :-- |
| Reading | reading the brief and the corpus |
| **Needs your input** | waiting for a person — not progress |
| Drafting | writing the statement of work |
| Checking | auditing the draft |
| Ready | ready to review |

The mapping is **total**: a test asserts every node the graph declares appears in it, so a new node
cannot reach the interface unnamed. An unmapped node is treated as *Checking*, not *Ready* — guessing
"ready" would tell the reader the run finished when it has not.

**Waiting for input is its own stage** because it is not progress: the pipeline has stopped to ask
the user something, and presenting it as a step forward leaves them waiting for a run that is
actually waiting for them.

**The repair loop goes backwards, and says so.** A bar that pretends otherwise lies; "revising after
an audit finding (attempt 2)" is the truth and is more useful than a stalled bar.

## Settings visible before the run

Jurisdiction, corpus and mode are shown as tiles **before** anything runs, so a wrong jurisdiction is
a decision one can still change rather than something discovered in the output.

Model, provider, temperature and chunk size are **collapsed, not on the path**. A first-time user has
no basis for choosing between them, and being asked to is how a good default looks broken.

## The no-evidence state

A verifier that cannot find evidence has found something: it has established that the document does
not support the claim. The tempting interface for that is silence, and **silence reads as approval**.

So it is rendered as a finding, with the same weight as one that passed:

> **No evidence found.** Nothing in the corpus supports this claim. It is not presumed correct: an
> absence of evidence was found, which is a finding rather than a clear result.

The second sentence is the important one — it names what the absence does **not** mean.

## Evidence is quoted, never summarised

Every piece of evidence shows the source text and where it came from, plus whether it is still the
current version. A finding whose evidence is a paraphrase cannot be checked by the person reading it,
and that person is the last line of defence.

Findings are ordered **worst first**: a reader who stops after two should have read the two that
matter.

## What is not done

| Missing | Consequence |
| :-- | :-- |
| A responsive layout with an evidence side panel | this is Chainlit's message stream; a true two-pane layout needs a custom frontend, which is beyond UI-202's scope here |
| Reviewer decisions actually persisted | the panel exists and says what a decision records; writing it to the store is UI-203 |
| Voice input | the draft journey says it accepts dictation; the transcription provider exists but is not wired to this step |

These are recorded rather than implied to exist.
