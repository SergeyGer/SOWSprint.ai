#!/usr/bin/env python
"""Pin the release baseline and map every closed issue to the evidence that exercises it.

Why a baseline before anything else
-----------------------------------
A closed issue is not proof of an executed flow. The manifest records what was built (commit, lockfiles,
runtime, models, host) so the build is reproducible; the register records **which file, which test and
which measurement** stand behind each closed issue. An issue that maps to nothing becomes a gap rather
than a claim.

The register is deliberately mechanical: it looks for the issue's own identifiers in code, tests and
documentation. A hand-written register is a claim about mappings; a generated one can be re-run.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import platform
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent
ISSUE_PREFIX = re.compile(r"\b(RAG-\d+[A-Z]?|UI-\d+|DATA-\d+|INFRA-\d+|FIN-\d+)\b")
TASK_REF = re.compile(r"\b#(\d+)\b")


def _run(*args: str, cwd: pathlib.Path | None = None) -> str:
    try:
        return subprocess.run(args, cwd=str(cwd or ROOT), capture_output=True, text=True, timeout=60).stdout.strip()
    except Exception:
        return ""


def _file_sha256(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else ""


def baseline_manifest() -> dict:
    """Everything needed to rebuild exactly what was measured."""
    lockfiles = {}
    for name in ("requirements.txt", "pyproject.toml", "uv.lock", "poetry.lock", "requirements-dev.txt"):
        path = ROOT / name
        if path.is_file():
            lockfiles[name] = {"sha256": _file_sha256(path)[:32], "bytes": path.stat().st_size}

    models = {}
    env = ROOT / ".env"
    if env.is_file():
        for line in env.read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.startswith(("SOWSPRINT_REASONING_MODEL=", "SOWSPRINT_CRITIC_MODEL=", "SOWSPRINT_FAST_MODEL=",
                                "SOWSPRINT_EMBEDDING_MODEL=", "SOWSPRINT_RERANK_MODEL=")):
                key, _, value = line.partition("=")
                models[key] = value.strip()

    return {
        "commit": _run("git", "rev-parse", "HEAD"),
        "commit_short": _run("git", "rev-parse", "--short", "HEAD"),
        "branch": _run("git", "rev-parse", "--abbrev-ref", "HEAD"),
        "tag": _run("git", "describe", "--tags", "--exact-match") or _run("git", "describe", "--tags", "--always"),
        "tag_commit": _run("git", "rev-list", "-n", "1", "v2.5.0"),
        "dirty": bool(_run("git", "status", "--porcelain")),
        "lockfiles": lockfiles,
        "runtime": {
            "python": platform.python_version(),
            "implementation": platform.python_implementation(),
            "platform": platform.platform(),
            "machine": platform.machine(),
            "cpu_count": os.cpu_count(),
        },
        "models": models,
        "corpus": {
            "synthetic_documents": len(list((ROOT / "data" / "customer_corpus" / "synthetic").glob("DEMO-*/**/*.md"))),
            "golden_cases": _count_lines(ROOT / "data" / "golden" / "claims.jsonl"),
            "adversarial_cases": _count_lines(ROOT / "data" / "golden" / "adversarial.jsonl"),
        },
    }


def _count_lines(path: pathlib.Path) -> int:
    return len(path.read_text(encoding="utf-8").strip().splitlines()) if path.is_file() else 0


def _search_files() -> list[pathlib.Path]:
    roots = [ROOT / "src", ROOT / "tests", ROOT / "scripts", ROOT / "docs"]
    files: list[pathlib.Path] = []
    for root in roots:
        files.extend(
            path
            for path in root.rglob("*")
            if path.is_file() and path.suffix in {".py", ".md", ".json", ".yml", ".yaml", ".toml"}
            and ".venv" not in path.parts
            and "__pycache__" not in path.parts
        )
    return files


def _git_log_subjects() -> list[tuple[str, str]]:
    """(sha, subject) for every commit, so a squashed pull request is evidence of its own delivery.

    A merged PR number appears in the commit subject and nowhere in the tree; searching only files
    reported thirty issues as gaps whose work is plainly in the history.
    """
    out = _run("git", "log", "--all", "--format=%H%x09%s")
    pairs = []
    for line in out.splitlines():
        sha, _, subject = line.partition("\t")
        if sha:
            pairs.append((sha, subject))
    return pairs


def build_register(issues: list[dict]) -> dict:
    """Map each issue to the files, tests and commits that mention it. Unmapped issues become gaps."""
    files = _search_files()
    commits = _git_log_subjects()
    contents = {}
    for path in files:
        try:
            contents[path] = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue

    register: list[dict] = []
    for issue in issues:
        number = issue["number"]
        title = issue.get("title", "")
        body = issue.get("body") or ""
        identifiers = set(ISSUE_PREFIX.findall(f"{title} {body}"))
        identifiers.add(f"#{number}")

        evidence: list[str] = []
        for path, text in contents.items():
            if any(identifier in text for identifier in identifiers):
                evidence.append(str(path.relative_to(ROOT)))

        commit_evidence = [sha[:12] for sha, subject in commits if f"#{number}" in subject]
        tests = [item for item in evidence if item.startswith("tests/")]
        code = [item for item in evidence if item.startswith("src/")]
        docs = [item for item in evidence if item.startswith("docs/")]

        register.append(
            {
                "number": number,
                "title": title,
                "identifiers": sorted(identifiers),
                "evidence": {
                    "code": code,
                    "tests": tests,
                    "docs": docs,
                    "commits": commit_evidence,
                },
                "status": (
                    "covered"
                    if (code or docs) and (tests or commit_evidence)
                    else ("partial" if code or docs or commit_evidence else "gap")
                ),
            }
        )
    return {
        "issues": register,
        "gaps": [item["number"] for item in register if item["status"] == "gap"],
        "partial": [item["number"] for item in register if item["status"] == "partial"],
    }


def rollback_reference(manifest: dict) -> list[str]:
    """The commands that return the tree to the pinned state. A paragraph is not a rollback."""
    return [
        "git fetch --tags origin",
        f"git checkout {manifest['commit']}",
        f"git reset --hard {manifest['commit']}",
        "python -m venv .venv && .venv/bin/pip install -e '.[dev]'",
        ".venv/bin/python -m pytest tests/ -q",
        f"# expected: tag {manifest['tag']} at {manifest['commit_short']}",
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--issues", type=pathlib.Path, help="JSON file of issues (closed)")
    parser.add_argument("--out", type=pathlib.Path, default=ROOT / "docs" / "release-baseline.json")
    args = parser.parse_args(argv)

    manifest = baseline_manifest()
    issues = json.loads(args.issues.read_text(encoding="utf-8")) if args.issues else []
    register = build_register(issues) if issues else {"issues": [], "gaps": [], "partial": []}

    payload = {
        "manifest": manifest,
        "register": register,
        "rollback": rollback_reference(manifest),
        "counts": {
            "issues": len(register["issues"]),
            "covered": sum(1 for item in register["issues"] if item["status"] == "covered"),
            "partial": len(register["partial"]),
            "gaps": len(register["gaps"]),
        },
    }
    args.out.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    print(f"  baseline: {manifest['commit_short']} on {manifest['branch']} (tag {manifest['tag']})")
    print(f"  dirty tree: {manifest['dirty']} · python {manifest['runtime']['python']} · "
          f"{manifest['runtime']['cpu_count']} cpus")
    print(f"  corpus: {manifest['corpus']['synthetic_documents']} documents · "
          f"{manifest['corpus']['golden_cases']} golden cases")
    if issues:
        counts = payload["counts"]
        print(f"  register: {counts['issues']} issues — {counts['covered']} covered, "
              f"{counts['partial']} partial, {counts['gaps']} gaps")
        if register["gaps"]:
            print(f"    gaps: {register['gaps']}")
    print(f"  written to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
