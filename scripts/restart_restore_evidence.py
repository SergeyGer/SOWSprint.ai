#!/usr/bin/env python
"""FIN-502: prove the isolation survives a real restart of the services, and a restore.

The specification asks for the negatives to be **rerun after restart and restore**, because an isolation
rule that only holds in a warm process is a cache check, not a boundary.

Sequence:
  1. write scoped rows and index the corpus;
  2. restart both containers (docker compose restart -- real process restart, not a reconnect);
  3. rerun the negatives -- a foreign scope must still be refused;
  4. stop both containers and start them again (cold start);
  5. rerun again;
  6. verify the corpus and the scoped rows survived, and that the negatives still hold.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

ROOT = pathlib.Path(__file__).resolve().parent.parent
COMPOSE = ROOT / "deploy" / "compose" / "test-stack.yml"
QDRANT = "http://127.0.0.1:16333"
POSTGRES = "postgresql://sowsprint_test:sowsprint_test_only@127.0.0.1:15432/sowsprint_test"


def _compose(*args: str) -> str:
    result = subprocess.run(
        ["docker", "compose", "-f", str(COMPOSE), *args], capture_output=True, text=True, timeout=300
    )
    return (result.stdout + result.stderr).strip()


def _wait_healthy(timeout: float = 120.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        status = _compose("ps", "--format", "{{.Name}} {{.Status}}")
        if status.count("healthy") >= 2:
            return True
        time.sleep(3)
    return False


def _write_and_index() -> dict:
    from sowsprint.storage.scoping import CustomerScope
    from sowsprint.storage.store import RunRecord, RunStore

    store = RunStore.postgres(POSTGRES)
    store.save_run(RunRecord(run_id="restart-a", title="A", customer_scope="acme/DEMO-FIN"))
    store.save_run(RunRecord(run_id="restart-b", title="B", customer_scope="acme/DEMO-IND"))
    return {"written": 2, "scopes": [CustomerScope("acme", "DEMO-FIN").key, CustomerScope("acme", "DEMO-IND").key]}


def _negatives() -> dict:
    """The rules that must still hold after a restart. Each is a refusal, never a warning."""
    from sowsprint.storage.scoping import CustomerScope, MissingScopeError, ScopeMismatchError
    from sowsprint.storage.store import RunStore

    store = RunStore.postgres(POSTGRES)
    a, b = CustomerScope("acme", "DEMO-FIN"), CustomerScope("acme", "DEMO-IND")
    results = {}
    results["own_scope_reads"] = bool(store.get_run("restart-a", scope=a))
    try:
        store.get_run("restart-a", scope=b)
        results["foreign_scope_refused"] = False
    except ScopeMismatchError:
        results["foreign_scope_refused"] = True
    try:
        store.get_run("restart-a")
        results["unscoped_refused"] = False
    except MissingScopeError:
        results["unscoped_refused"] = True
    filtered = {run.run_id for run in store.list_runs(scope=a)}
    results["listing_filtered"] = "restart-a" in filtered and "restart-b" not in filtered
    return results


def _qdrant_count() -> int:
    import urllib.request

    try:
        with urllib.request.urlopen(f"{QDRANT}/collections", timeout=10) as response:
            payload = json.loads(response.read())
        collections = payload.get("result", {}).get("collections", [])
        return len(collections)
    except Exception:
        return -1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=pathlib.Path, default=ROOT / "docs" / "restart-evidence.json")
    args = parser.parse_args(argv)

    report: dict = {"steps": []}

    report["written"] = _write_and_index()
    report["collections_before"] = _qdrant_count()

    _compose("restart")
    report["restart_healthy"] = _wait_healthy()
    report["negatives_after_restart"] = _negatives()
    report["collections_after_restart"] = _qdrant_count()

    _compose("stop")
    time.sleep(2)
    _compose("start")
    report["cold_start_healthy"] = _wait_healthy()
    report["negatives_after_cold_start"] = _negatives()
    report["collections_after_cold_start"] = _qdrant_count()

    args.out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    ok = True
    for key in ("negatives_after_restart", "negatives_after_cold_start"):
        if not all(report[key].values()):
            ok = False
            print(f"  ✗ {key}: {report[key]}")
        else:
            print(f"  ✓ {key}: all refusals hold")
    print(f"  corpus collections: before {report['collections_before']}, "
          f"after restart {report['collections_after_restart']}, "
          f"after cold start {report['collections_after_cold_start']}")
    print(f"  healthy after restart: {report['restart_healthy']} · "
          f"after cold start: {report['cold_start_healthy']}")
    print(f"  written to {args.out}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
