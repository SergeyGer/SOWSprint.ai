#!/usr/bin/env python3
"""Fail when a published artifact carries configuration secrets (AI-REPAIR-01 Phase 3, P0).

Scans the tracked public documentation for password hashes, auth user records, session secrets, provider keys and
external-system identifiers. Values are never printed: only the file and the marker name.
"""

from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
FORBIDDEN_KEYS = (
    "auth_users", "auth_api_keys", "password_hash", "password", "session_secret", "auth_secret", "secret_key",
    "jira_api_token", "jira_email", "jira_base_url", "notion_api_key", "notion_parent_page_id", "openai_api_key",
    "anthropic_api_key", "groq_api_key", "gemini_api_key", "cohere_api_key", "qdrant_api_key", "whisper_api_key",
)
MARKERS = re.compile(r"(?:pbkdf2_sha256|scrypt)\$[A-Za-z0-9+/=]{24,}|sowsprint_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9]{20,}", re.IGNORECASE)
TEXT_SUFFIXES = {".json", ".md", ".txt", ".csv", ".yml", ".yaml"}
SCAN_ROOTS = ("docs", "README.md", "QUICKSTART.md", "wiki")


def _tracked_files() -> list[pathlib.Path]:
    try:
        out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    except Exception:
        return []
    files = []
    for name in out.splitlines():
        if name.startswith(".internal/") or name.startswith("data/"):
            continue
        path = ROOT / name
        if path.suffix.lower() in TEXT_SUFFIXES and any(name == root or name.startswith(root + "/") or name.startswith(root) for root in SCAN_ROOTS):
            files.append(path)
    return files


def scan() -> list[tuple[str, str]]:
    findings: list[tuple[str, str]] = []
    for path in _tracked_files():
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if path.suffix == ".json":
            try:
                data = json.loads(text)
            except ValueError:
                data = None
            if isinstance(data, dict):
                config = data.get("config") if isinstance(data.get("config"), dict) else {}
                for key in FORBIDDEN_KEYS:
                    if key in config or key in data:
                        findings.append((str(path.relative_to(ROOT)), key))
        if MARKERS.search(text):
            findings.append((str(path.relative_to(ROOT)), "secret/hash pattern"))
    return findings


def main() -> int:
    findings = scan()
    if findings:
        for file, marker in findings:
            print(f"  FORBIDDEN {marker} in {file}")
        print(f"public artifact check failed: {len(findings)} leaking item(s)")
        return 1
    print("public artifact check passed: no configuration secrets found")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
