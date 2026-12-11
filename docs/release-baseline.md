# Release baseline (FIN-500)

Pinned baseline, issue-to-evidence register and rollback reference. Produced by
`scripts/release_baseline.py`, which is re-runnable: a hand-written register is a claim about mappings;
a generated one can be checked.

---

## The manifest

`docs/release-baseline.json` records what built the release:

| Field | Value |
| :-- | :-- |
| commit | the SHA the evidence belongs to |
| tag | `v2.5.0` and its commit |
| branch, dirty state | recorded, so a measurement taken on a dirty tree is visible as such |
| lockfiles | `pyproject.toml` and `requirements.txt` with SHA-256 and size |
| runtime | Python implementation and version, platform, machine, CPU count |
| models | the model ids the configuration pins (ids only — **never keys**) |
| corpus | synthetic documents, golden cases and adversarial cases |

## The register

Every closed issue is mapped to the code, tests, documentation and **commits** that mention its
identifier. A merged pull request number appears in the commit subject and nowhere in the tree, so the
register searches the history as well as the files — searching only files reported thirty issues as gaps
whose work is plainly in the log.

| Status | Meaning |
| :-- | :-- |
| **covered** | code or docs **and** a test or a commit |
| **partial** | code, docs or a commit only — no test names it |
| **gap** | nothing maps to it |

Result: **100 closed issues — 75 covered, 25 partial, 0 gaps.**

The 25 partial entries are the gap list for FIN-501 and FIN-502: each has implementation evidence but no
test that names it, so the end-to-end and security suites are where they get exercised rather than a unit
test that says so.

## Rollback reference

A command sequence, not a paragraph:

```bash
git fetch --tags origin
git checkout <pinned commit>
git reset --hard <pinned commit>
python -m venv .venv && .venv/bin/pip install -e '.[dev]'
.venv/bin/python -m pytest tests/ -q
```

## What this does not establish

| Not established | Why |
| :-- | :-- |
| That a closed issue's flow works end to end | that is FIN-501, on the real stack |
| That isolation holds on real Qdrant and PostgreSQL | that is FIN-502; only SQLite and in-memory stores exist on this host |
| That the golden corpus is independently reviewed | one reviewer; stated in FIN-503 |
| That the video exists | FIN-509; not produced |
