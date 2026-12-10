# Backups, retention and recovery

INFRA-307 (#84).

---

## What is backed up, and how long it is kept

Four components, and the retention is **per kind** because they are not equivalent:

| Component | Kept | Why that period |
| :-- | :-- | :-- |
| Database | **until decommissioning** | it holds the only evidence that a contract was approved and that its provisioning was not duplicated |
| Source blobs | 365 days | the corpus a report was produced against |
| Artefacts | 180 days | deliverables, long enough for a dispute |
| Vectors | 7 days | rebuildable from the corpus in minutes; a week covers a bad deploy |

Pruning them on one schedule is how a restore succeeds and produces nothing usable.

Artefacts belonging to a run that **published** objects are never pruned while
`protect_published` is set: they are the record of what a customer's workspace received.

## A backup is verified by restoring it, not by existing

`verify_backup` reads the manifest back and checks every component's **size and hash** against what
was recorded at write time.

A truncated dump opens without error and restores to a database missing its last pages. A file that
exists and is wrong is worse than a missing one, because it looks like a backup.

The manifest is JSON and human-readable, because a restore is often done by a person under pressure.

## The restore rehearsal

`scripts/postgres_rehearsal.py` (from #23) writes a complete run history, reconnects from a new
connection, dumps, restores into a fresh database, and verifies every record came back — **including
the reviewer decision**, whose loss would be the worst possible outcome of a restore.

## Recovery mid-provisioning

The acceptance criterion is that a resumed run creates **no duplicate Jira or Notion objects**.

The mechanism is the operation journal: it claims an intent **before** the call and records the
result after it. A crash between the two leaves *"attempted, outcome unknown"*, which is recoverable;
claiming afterwards would leave *"nothing was attempted"* and the retry would duplicate.

`scripts/provisioning_resume_rehearsal.py` drives the real executor through a crash and a resume:

```
created before the crash: ['PROJECT-WS', 'STORY-1']
created after the resume: ['STORY-2', 'STORY-3', 'PAGE-page']
operations in the journal: 5

Resumed without creating a duplicate: every completed operation was recognised.
```

Two objects before the crash, three after — **disjoint halves**, no duplicates.

### A vacuous pass would have been worse than a failure

The first version of this rehearsal was **blocked by the publication policy** and reported
*"no duplicates"* over an empty list. Nothing was created, so nothing could be duplicated, and the
output looked like evidence.

Two fixes:

* a **permitted publication decision** is supplied so the calls actually run;
* the rehearsal **fails when nothing was created**, because a proof about an empty set is not a proof.

That is the failure mode to watch for in any rehearsal: a green result over an untouched system.

## Applied in CI

| Job | What it proves |
| :-- | :-- |
| `postgres-rehearsal` | storage survives a restart and a restore |
| `recovery-rehearsal` | a resumed provisioning run creates nothing twice |

## What is not done

| Missing | Consequence |
| :-- | :-- |
| An automated backup schedule | the components and the verification exist; nothing runs them nightly |
| An off-host copy | a backup on the same disk as the data is not a backup against disk failure |
| Restore onto a genuinely clean host | the rehearsal restores into a fresh *database* on the same host, which does not prove a host rebuild |
| Vector snapshots wired to the backup | the policy names the component; the Qdrant snapshot call is not connected |
