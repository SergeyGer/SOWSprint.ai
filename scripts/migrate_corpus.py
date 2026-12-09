#!/usr/bin/env python
"""Move the corpus index to a new payload schema, or put it back.

Every operation that changes data is behind an explicit flag, because the failure this tool exists
to prevent is the one where a migration runs as a side effect of something else.

| Command | Effect |
| :-- | :-- |
| `--dry-run` (default) | read only; prints the plan |
| `--apply` | copies, upgrades, validates, switches the alias, keeps the previous collection |
| `--rollback` | points the alias back at the previous collection |
| `--backup PATH` | writes every payload to JSON before touching anything |
| `--restore PATH` | replaces payloads from a backup, leaving vectors alone |

Exit codes: 0 success or nothing to do, 1 the migration was refused or failed validation,
2 the store could not be reached.

Usage::

    python scripts/migrate_corpus.py --dry-run
    python scripts/migrate_corpus.py --apply --backup data/backups/corpus-before-v2.json
    python scripts/migrate_corpus.py --rollback
"""

from __future__ import annotations

import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from sowsprint.config import get_settings
from sowsprint.observability.logging import get_logger
from sowsprint.rag import migration
from sowsprint.rag.schema import SCHEMA_VERSION
from sowsprint.rag.store import build_store

log = get_logger(__name__)

EXIT_OK = 0
EXIT_REFUSED = 1
EXIT_UNREACHABLE = 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--dry-run", action="store_true", help="print the plan and change nothing")
    action.add_argument("--apply", action="store_true", help="perform the migration")
    action.add_argument("--rollback", action="store_true", help="point the alias back")
    action.add_argument("--restore", type=pathlib.Path, help="replace payloads from a backup file")
    parser.add_argument("--backup", type=pathlib.Path, help="write a payload backup before applying")
    parser.add_argument(
        "--previous",
        type=str,
        default="",
        help="collection to roll back to; required for --rollback unless the plan names it",
    )
    args = parser.parse_args(argv)

    settings = get_settings()
    try:
        store = build_store(settings)
    except Exception as exc:  # pragma: no cover - depends on the environment
        print(f"  ✗ cannot open the store: {exc}", file=sys.stderr)
        return EXIT_UNREACHABLE

    try:
        if not store.ping():
            print("  ✗ the store does not answer", file=sys.stderr)
            return EXIT_UNREACHABLE

        print(f"  target schema  v{SCHEMA_VERSION}")
        print(f"  store          {store.name} ({store.collection})")

        if args.restore:
            restored = migration.restore_payloads(store, args.restore)
            print(f"\n  restored {restored} payload(s) from {args.restore}")
            return EXIT_OK

        plan = migration.plan_migration(store)
        print("\n" + plan.describe())

        if args.rollback:
            if not args.previous:
                print(
                    "\n  ✗ --rollback needs --previous: a rollback that guesses its target is a "
                    "second migration",
                    file=sys.stderr,
                )
                return EXIT_REFUSED
            migration.rollback(store, args.previous)
            print(f"\n  rolled back to {args.previous}")
            return EXIT_OK

        if not plan.needed:
            print("\n  Nothing to do: every point is already on the current schema.")
            return EXIT_OK

        if not args.apply:
            print(
                "\n  Dry run. Nothing changed. Re-run with --apply to perform this migration,\n"
                "  and pass --backup PATH unless the previous collection is already preserved."
            )
            return EXIT_OK

        try:
            migration.apply_migration(store, plan, backup_path=args.backup)
        except migration.MigrationRefusedError as exc:
            print(f"\n  ✗ refused: {exc}", file=sys.stderr)
            return EXIT_REFUSED

        print(f"\n  Migrated. The previous collection is kept as {plan.previous_collection}.")
        print("  To undo: --rollback --previous " + plan.previous_collection)
        return EXIT_OK
    finally:
        store.close()


if __name__ == "__main__":
    raise SystemExit(main())
