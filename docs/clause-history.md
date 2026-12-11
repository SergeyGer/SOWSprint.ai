# Clause-level revision history

#24. How a clause evolved through negotiation, not only how it last changed.

---

## Why a series and not a diff

`diff_sow` compares **two points**. A reviewer holding that diff sees what changed since the last
revision and cannot see how a clause got there — which, after five rounds, is the question that
matters:

> Was this always sixty days, or did it move, and who moved it?

So the unit is the **revision series**: every revision of a document, each with the instruction that
produced it. A clause's history is a projection of that series.

## `sow.history("7.2")` — every revision, with its instruction

```python
history.history("7.2")
# r1 origin   by architect — "initial draft"            thirty (30) days
# r2 modified by architect — "client asked for 60"      sixty (60) days
# r3 unchanged by architect — "no change this round"    sixty (60) days
```

Each entry carries the revision, the body at that point, the change classification, the instruction and
the actor.

### The first appearance is an origin, not an edit

`origin` is deliberately not `added`: the first time a clause appears in a series is where the history
**starts**, not a change somebody made. Conflating the two makes every clause look like it was
introduced by the last person to touch the series.

### The classification

| Change | Meaning |
| :-- | :-- |
| `origin` | first appearance in the series |
| `added` | appeared after the series had started |
| `modified` | body differs from the previous revision |
| `unchanged` | body identical to the previous revision |
| `locked` | the clause is locked; it cannot be revised |
| `removed` | absent from this revision but present earlier |

## Restoring a clause does not disturb the others

`sow.restore_clause("7.2", revision=1)` returns a **new document** at `latest + 1` in which exactly one
clause body is restored. Everything else is copied from the latest revision.

The important part is what happens to the *other* clauses' timelines:

```
before:  8.1 → [r1 origin, r2 unchanged, r3 unchanged]
after:   8.1 → [r1 origin, r2 unchanged, r3 unchanged, r4 unchanged]
```

**They gain a round rather than losing the ones in between.** A restore implemented as "rewind the
document to r1" would have deleted rounds 2 and 3 from every other clause's history — which is exactly
the data loss a negotiation record exists to prevent.

## The interface

`render_clause_timeline` shows the timeline for a clause instead of the last diff:

- unchanged revisions are **hidden by default**, with a count of how many — a five-round negotiation
  where a clause moved twice should not make the reader scan three identical entries to find the two
  that matter;
- `show_unchanged=True` reveals them all;
- `render_series_overview` lists the rounds and how many clauses moved in each;
- `render_restore_confirmation` shows both bodies and states that **no other clause changes**.

## Reproducing it

```bash
python -m pytest tests/test_clause_history.py -q
```

## What is not done

| Missing | Consequence |
| :-- | :-- |
| Wiring `SOWHistory` into the graph | revisions are built from documents; the pipeline does not yet record them automatically |
| Persistence | the series lives in memory; it is not written to the run store |
| Attribution beyond a string | `actor` is a label, not an authenticated identity |
| Instruction provenance | the instruction is recorded as given, not linked to the clarification that produced it |
| Clause-level locking through history | `locked` is classified, and does not yet constrain `restore_clause` |
