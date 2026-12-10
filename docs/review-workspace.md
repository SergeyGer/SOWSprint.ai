# Evidence inspection and reviewer decisions

UI-203 (#74).

---

## Why the panel exists

A single confidence number invites trust it has not earned. **"0.87" tells a reviewer nothing they
can check**, and a reviewer who cannot check is not reviewing — they are ratifying.

So the panel shows the claim, the exact quote it rests on, where that quote lives, and which version
it came from. Where evidence argues the other way it appears **beside** the supporting evidence, not
instead of it: a reviewer comparing two panes is being asked to compare; one comparing a pane to
their memory is being asked to remember.

The decision sits with the evidence that justifies it. A decision button on a different page is a
decision made without the material in front of you.

## Inspectability, and why "no evidence" is not resolved

`Inspectable` means: the finding resolves to a source span that exists in the pinned revision.

A finding with **no evidence at all is not inspectable**. Calling that "resolved" is how an approval
gets recorded over nothing. The one exception is a finding about the document as a whole — a missing
category, an empty clause — whose span *is* the document; without that flag such findings would be
uninspectable by construction and would block every approval forever.

Any citation that does not resolve (superseded version, changed hash) makes the finding
uninspectable, and the panel says so in words rather than only in colour.

## Decisions are bound to a revision

| Field | Why it has to be stored |
| :-- | :-- |
| `revision` | "approved" without a version is a boolean that becomes false when the contract changes |
| `snapshot_hash` | an approval names a document, and a document is its hash |
| `actor_id` | an anonymous approval is not attributable to anybody |
| `mode` | an approval in dry-run is not an approval to provision |
| `note` | the reason, if the reviewer gave one |

Three decisions, not two: **accept**, **flag**, **request revision**. A flag is explicitly *not* an
approval — otherwise a reviewer with a concern has only the choice between approving and rejecting.

## One rule, not two

`approval_available()` and `record_decision()` both consult the same `evaluate_publication` that
gates provisioning. Two places computing the same rule is how a button ends up enabled for an action
the service will refuse.

A failed audit blocks acceptance **regardless of mode**. Dry-run permits *publication* because it
writes nothing; it does not make a rejected revision acceptable.

## Pending, partial and failed are distinct

The alternative — a spinner that never resolves — is indistinguishable from a slow run forever. Each
state says what to do next, and a partial result says in words that it is **incomplete, not final**.

After a revision, verification has to run again: the evidence was resolved against an earlier
revision, and re-running is offered rather than assumed.

## Defects found while building it

| Symptom | Cause |
| :-- | :-- |
| a finding with no evidence at all counted as inspectable | `unresolved == 0` is vacuously true with no citations, so "nothing to look at" read as "resolved" |
| a failed audit could be accepted in dry-run | the policy returns allowed for dry-run by design — it permits *publication*, and acceptance was mistakenly reading that as permission to approve |

Both would have let an approval be recorded over evidence nobody could inspect. Neither raised an
error; both were caught by writing the tests first.

## What is not done

| Missing | Consequence |
| :-- | :-- |
| Wiring to the live run flow | the service and the panel exist and are tested; `app.py` does not yet call `record_decision` from a button |
| Re-running verification from the interface | the panel offers it in words; the action is not connected |
| Filters as interactive controls | counts and state are rendered; Chainlit has no filter widget, so filtering is applied before render |
