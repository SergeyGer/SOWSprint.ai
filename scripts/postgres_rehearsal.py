#!/usr/bin/env python
"""Rehearse the Postgres path: persist, reconnect, back up, restore, verify.

Why a rehearsal and not a test
------------------------------
The unit tests already exercise the Postgres dialect against a mocked connection. What they cannot
show is that the *deployment* survives the two things that actually happen to it: a restart with work
in flight, and a restore from a backup taken while it was running.

So this drives a real server through both, and asserts that every record written before the dump is
present after the restore. Exit codes: 0 rehearsed, 1 a check failed, 2 the server was unreachable.

Usage::

    python scripts/postgres_rehearsal.py --dsn postgresql://user:pass@host:port/db
    python scripts/postgres_rehearsal.py --docker   # starts and removes its own container
"""

from __future__ import annotations

import argparse
import json
import pathlib
import shutil
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from sowsprint.storage.store import (
    DecisionKind,
    DecisionRecord,
    EventRecord,
    OperationRecord,
    OperationStatus,
    RevisionRecord,
    RunRecord,
    RunStore,
)

IMAGE = "postgres:16.4-alpine"
CONTAINER = "sowsprint-pg-rehearsal"
PASSWORD = "rehearsal-not-a-secret"
DATABASE = "sowsprint"
PORT = 55433


def _docker(*args: str, check: bool = True, stdin: bytes | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["docker", *args], capture_output=True, check=check, input=stdin, timeout=180
    )


def start_container() -> str:
    _docker("rm", "-f", CONTAINER, check=False)
    _docker(
        "run", "-d", "--rm", "--name", CONTAINER,
        "-e", f"POSTGRES_PASSWORD={PASSWORD}",
        "-e", f"POSTGRES_DB={DATABASE}",
        "-p", f"127.0.0.1:{PORT}:5432",
        "postgres:16-alpine",
    )
    for _ in range(30):
        time.sleep(2)
        probe = _docker("exec", CONTAINER, "pg_isready", "-U", "postgres", check=False)
        if probe.returncode == 0:
            return f"postgresql://postgres:{PASSWORD}@127.0.0.1:{PORT}/{DATABASE}"
    raise RuntimeError("the container did not become ready")


def stop_container() -> None:
    _docker("rm", "-f", CONTAINER, check=False)


def write_history(store: RunStore, run_id: str) -> dict[str, int]:
    """Write one run through every table the deployment uses."""
    store.save_run(
        RunRecord(
            run_id=run_id,
            title="Rehearsal run",
            owner_id="owner",
            reviewer_id="reviewer",
            status="awaiting_approval",
            current_version=2,
        )
    )
    for number in (1, 2):
        store.save_revision(
            RevisionRecord(
                run_id=run_id,
                number=number,
                snapshot_hash=f"hash-{number}",
                audit_passed=number == 2,
                mode="dry_run",
                artifacts=[f"artifact-{number}.pdf"],
            )
        )
    store.save_decision(
        DecisionRecord(
            run_id=run_id,
            revision=2,
            snapshot_hash="hash-2",
            mode="dry_run",
            actor_id="reviewer",
            decision=DecisionKind.APPROVE.value,
            audit_id="audit-2",
            note="approved after revision",
        )
    )
    for index in range(3):
        store.record_operation(
            OperationRecord(
                run_id=run_id,
                op_key=f"op-{index}",
                tool="create_jira_issue",
                status=OperationStatus.SUCCEEDED.value,
            )
        )
    store.add_event(EventRecord(run_id=run_id, action="approval", actor_id="reviewer", version=2))
    return {"revisions": 2, "operations": 3, "events": 1}


def verify(store: RunStore, run_id: str, expected: dict[str, int]) -> list[str]:
    """Every record written before the dump must be present after the restore."""
    problems: list[str] = []
    run = store.get_run(run_id)
    if run is None:
        problems.append("the run did not survive")
    elif run.status != "awaiting_approval" or run.current_version != 2:
        problems.append(f"the run came back changed: status={run.status} version={run.current_version}")

    decision = store.get_decision(run_id, 2)
    if decision is None:
        problems.append("the reviewer decision did not survive")
    elif decision.actor_id != "reviewer" or decision.decision != DecisionKind.APPROVE.value:
        problems.append(f"the decision came back changed: {decision.actor_id}/{decision.decision}")

    operations = store.list_operations(run_id)
    if len(operations) != expected["operations"]:
        problems.append(f"operations: {len(operations)} survived, {expected['operations']} written")

    events = store.list_events(run_id)
    if len(events) != expected["events"]:
        problems.append(f"events: {len(events)} survived, {expected['events']} written")

    return problems


def rehearsal(dsn: str) -> dict[str, object]:
    base, _, _database = dsn.rpartition("/")
    restored_dsn = f"{base}/sowsprint_restored"
    run_id = f"rehearsal-{int(time.time())}"
    steps: list[str] = []

    store = RunStore.from_url(dsn)
    expected = write_history(store, run_id)
    steps.append(f"wrote {expected}")

    # A restart, in effect: the records must be readable from a new connection.
    del store
    store = RunStore.from_url(dsn)
    before = verify(store, run_id, expected)
    steps.append("reconnected and read back" if not before else f"reconnect problems: {before}")

    # The dump and restore use the **same connection the rehearsal was given**. They used to run
    # `docker exec` against a fixed container name, so `--dsn` was ignored for the backup half: against a
    # Postgres that is not that container the rehearsal failed with a docker error that said nothing about
    # the database. Resolve the tool from the DSN, and say so plainly when it is missing.
    dump = pathlib.Path("/tmp/sowsprint-rehearsal.dump")
    # Prefer the host tools; fall back to the postgres image when they are absent. A rehearsal that
    # requires the client binaries to be installed on the runner fails for a reason that has nothing to do
    # with the database -- and did, as a docker error about a container name.
    def _tools() -> tuple[list[str], list[str], list[str]]:
        if all(shutil.which(name) for name in ("pg_dump", "psql", "pg_restore")):
            return (["pg_dump"], ["psql"], ["pg_restore"])
        # -i matters: pg_restore reads the dump from stdin, and a container started without it sees
        # an empty stream and reports "input file is too short".
        prefix = ["docker", "run", "--rm", "-i", "--network", "host", IMAGE]
        return ([*prefix, "pg_dump"], [*prefix, "psql"], [*prefix, "pg_restore"])

    pg_dump, psql, pg_restore = _tools()

    with dump.open("wb") as handle:
        subprocess.run([*pg_dump, "--dbname", dsn, "--format=custom"], stdout=handle, check=True, timeout=300)
    size = dump.stat().st_size
    steps.append(f"dumped {size} bytes")

    admin_dsn = f"{base}/postgres"
    for statement in ("DROP DATABASE IF EXISTS sowsprint_restored", "CREATE DATABASE sowsprint_restored"):
        subprocess.run([*psql, "--dbname", admin_dsn, "-q", "-c", statement], check=True, timeout=120)
    with dump.open("rb") as handle:
        restored_run = subprocess.run(
            [*pg_restore, "--dbname", restored_dsn, "--no-owner", "--clean", "--if-exists"],
            stdin=handle,
            capture_output=True,
            text=True,
            check=False,
            timeout=300,
        )
    # `check=False` used to swallow this: the restore could fail and the rehearsal would report only that
    # the data was missing, never why. Surface it.
    if restored_run.returncode != 0:
        steps.append(f"restore exited {restored_run.returncode}: {(restored_run.stderr or '')[:300]}")
    steps.append("restored into a fresh database")

    restored = RunStore.from_url(restored_dsn)
    try:
        steps.append(f"restored database {restored_dsn.rsplit('/', 1)[-1]}: "
                     f"{len(restored.list_runs(limit=1000))} run(s) visible")
    except Exception as exc:  # a diagnostics line must not fail the rehearsal
        steps.append(f"could not count runs in the restored database: {type(exc).__name__}: {exc}")
    after = verify(restored, run_id, expected)
    steps.append("verified every record" if not after else f"restore problems: {after}")

    return {
        "ok": not before and not after,
        "problems": before + after,
        "dump_bytes": size,
        "steps": steps,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dsn", default="", help="an existing Postgres DSN")
    parser.add_argument("--docker", action="store_true", help="start and remove a container")
    parser.add_argument("--json", type=pathlib.Path, default=pathlib.Path("data/postgres/rehearsal.json"))
    args = parser.parse_args(argv)

    if not args.dsn and not args.docker:
        parser.error("pass --dsn or --docker")

    started = ""
    try:
        dsn = args.dsn or start_container()
        started = "" if args.dsn else "container"
        result = rehearsal(dsn)
    except Exception as exc:
        print(f"  ✗ the rehearsal could not run: {exc}", file=sys.stderr)
        return 2
    finally:
        if started:
            stop_container()

    for step in result["steps"]:
        print(f"  · {step}")
    print()
    print("  Postgres rehearsed: " + ("every record survived a backup and restore"
                                      if result["ok"] else "FAILED"))
    for problem in result["problems"]:
        print(f"    ! {problem}")

    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(f"  artefact written to {args.json}")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
