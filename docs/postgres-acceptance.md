# Postgres pilot acceptance

#23. The half that shipped in 2.1.0 is described in the CHANGELOG; this is the acceptance that was
still open.

---

## What was open

The Postgres path was tested against a mocked connection and had never been driven through the two
things that actually happen to a deployment: **a restart with work in flight**, and **a restore from
a backup taken while it was running**.

## The rehearsal

`scripts/postgres_rehearsal.py` runs against a real PostgreSQL 16.16 and asserts that every record
written before the dump is present after the restore:

```
· wrote {'revisions': 2, 'operations': 3, 'events': 1}
· reconnected and read back
· dumped 8088 bytes
· restored into a fresh database
· verified every record
Postgres rehearsed: every record survived a backup and restore
```

| Step | What it proves |
| :-- | :-- |
| Write a complete history | every table the deployment uses is populated: runs, revisions, decisions, operations, events |
| Reconnect from a new connection | a restart does not lose the records — this is why a run is persisted when it *starts* |
| `pg_dump --format=custom` | a backup can be taken from a running server |
| `pg_restore` into a fresh database | the dump is complete and self-contained |
| Verify every record | the restore is faithful, not merely successful |

The run is written **while still in flight** (`status=awaiting_approval`), because a run persisted
only at the end is a run a crash loses.

## What the verification would catch

The script does not trust exit codes. It reads the restored database back and compares:

* a **missing run** — the run did not survive;
* a **changed status or version** — the run came back different;
* a **missing or changed decision** — the record of who approved what is the one whose loss would be
  worst;
* **missing operations or events** — the journal and the audit trail.

A restore that exits zero and loses a decision is a failed restore.

## Applied in CI

A `postgres-rehearsal` job runs the full cycle against a container on every push and uploads the
artefact.

## What is not covered here

The specification also asks for a **restart mid-provisioning**, with proof that no duplicate Jira or
Notion objects result. That needs the operation journal replayed against a real provisioning target,
and it is **INFRA-307** — the reason that work package depends on this one.

This rehearsal proves the *storage* survives a restart and a restore. It does not prove a
provisioning run behaves correctly across one.
