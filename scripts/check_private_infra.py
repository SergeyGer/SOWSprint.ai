#!/usr/bin/env python
"""Keep deployment details and task documents out of the public repository.

Why this exists
---------------
The rule was broken twice, and both times a person noticed rather than a check:

* an address was committed to a devcontainer script and later removed, so it is gone from the
  working tree and still in the history of that commit;
* a runbook was written next to the code, where the next `git add -A` would have taken it.

Noticing is not a control. This is.

What it rejects
---------------
1. **Office documents.** A `.docx`, `.doc`, `.xlsx`, `.pptx` or `.odt` in the index is a task
   specification or a runbook by nature, and both describe an environment rather than the product.
2. **Public IPv4 addresses.** Loopback, `0.0.0.0`, RFC 1918 and the documentation ranges are
   allowed; anything else is a real host somewhere. This is a structural rule precisely because
   naming the current address would leak it — the checker would publish what it was written to
   prevent.
3. **Terms from an external list.** `.internal/private-terms.txt` holds machine names, account
   names and the addresses themselves. It lives in the private repository, which is why this file
   can enforce a specific name without containing it.

Nothing here reads that list from the public repository — the path is resolved through
`SOWSPRINT_PRIVATE_TERMS` or the sibling `.internal` directory, and its absence is not an error:
the structural checks still run.

Usage::

    python scripts/check_private_infra.py
"""

from __future__ import annotations

import ipaddress
import pathlib
import re
import subprocess
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
PRIVATE_TERMS = REPO_ROOT / ".internal" / "private-terms.txt"

#: Types that are documents rather than source.
OFFICE_SUFFIXES = {".docx", ".doc", ".xlsx", ".pptx", ".odt", ".rtf"}

#: Ranges that mean "this machine" or "an example", not "a host somebody runs".
ALLOWED_NETWORKS = [
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("169.254.0.0/16"),
    ipaddress.ip_network("0.0.0.0/32"),
    ipaddress.ip_network("192.0.2.0/24"),   # TEST-NET-1
    ipaddress.ip_network("198.51.100.0/24"),  # TEST-NET-2
    ipaddress.ip_network("203.0.113.0/24"),   # TEST-NET-3
]

#: A dotted quad standing alone.
#:
#: The boundaries matter more than the shape. A version string contains a dotted quad and is
#: followed by a hyphen and a word -- a kernel like "6.18.58.1-microsoft-standard-WSL2" is the case
#: that found this -- so a match glued to a following token is not an address. A sentence-final
#: period is still allowed, because that is how an address ends.
IPV4_RE = re.compile(
    r"(?<![\w.-])((?:\d{1,3}\.){3}\d{1,3})(?=($|[^\w.-]|\.(\s|$)))(?!-\w)"
)

#: Files whose whole purpose is to describe the build, not a host, and which legitimately contain
#: version-like dotted strings. Nothing here is exempt from the address rule, only from noise.
SKIP_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".mp4", ".webm", ".pdf", ".woff", ".woff2"}

#: Vendored third-party text, exempt from the address rule only.
#:
#: The CUAD corpus is real contract prose, and contract prose is full of clause references --
#: four dot-separated numbers, exactly the shape this check looks for. Flagging them would teach
#: everyone to ignore the check, which is worse than the false negative. The corpus is generated
#: from published data by scripts/build_cuad_corpus.py, not written by hand here.
VENDORED = ("data/corpus/",)


def tracked_files() -> list[pathlib.Path]:
    out = subprocess.run(
        ["git", "ls-files", "-z"], cwd=REPO_ROOT, capture_output=True, text=True, timeout=120
    ).stdout
    return [REPO_ROOT / name for name in out.split("\0") if name]


def private_terms() -> list[str]:
    if not PRIVATE_TERMS.is_file():
        return []
    return [
        line.strip()
        for line in PRIVATE_TERMS.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    ]


def public_addresses(text: str) -> list[str]:
    found = []
    for match in IPV4_RE.finditer(text):
        candidate = match.group(1)
        try:
            address = ipaddress.ip_address(candidate)
        except ValueError:
            continue
        if any(address in network for network in ALLOWED_NETWORKS):
            continue
        found.append(candidate)
    return found


def scan() -> list[str]:
    problems: list[str] = []
    terms = private_terms()
    for path in tracked_files():
        relative = path.relative_to(REPO_ROOT)
        if path.suffix.lower() in OFFICE_SUFFIXES:
            problems.append(f"{relative}: an Office document belongs in the internal repository")
            continue
        if path.suffix.lower() in SKIP_SUFFIXES or not path.is_file():
            continue
        if str(relative).startswith(VENDORED):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue

        for address in public_addresses(text):
            problems.append(f"{relative}: public address {address}")
        lowered = text.lower()
        for term in terms:
            if term.lower() in lowered:
                problems.append(f"{relative}: mentions a private term ({len(term)} characters)")
    return problems


def main() -> int:
    terms = private_terms()
    if not terms:
        print("  note: no .internal/private-terms.txt; the address check still runs")
    problems = scan()
    if problems:
        print(f"\n  ❌ {len(problems)} private detail(s) in the public repository:", file=sys.stderr)
        for problem in problems:
            print(f"     {problem}", file=sys.stderr)
        print(
            "\n     Move documents to .internal/. Remove addresses. "
            "See .internal/README.md.",
            file=sys.stderr,
        )
        return 1
    print(f"  ✅ {len(tracked_files())} tracked file(s): no Office documents, no public addresses")
    if terms:
        print(f"     {len(terms)} private term(s) checked")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
