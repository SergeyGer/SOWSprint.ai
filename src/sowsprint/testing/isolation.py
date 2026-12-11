"""Canaries and leak detection for cross-customer isolation tests.

Why canaries rather than expectations
-------------------------------------
Isolation is proved by **absence**, and absence is hard to assert: a query that returns nothing looks
the same whether the scope worked or the retriever was broken. A canary is a unique string that exists
in exactly one scope, so "did this string appear anywhere it should not" becomes answerable.

The canary is planted in the document **and** in the identifiers derived from it — chunk id, citation,
locator — because a leak of the identifier is a leak: "DEMO-IND-doc-001 §4.2" tells the reader that a
document exists and what it is about.

Why the search is over the serialised output
--------------------------------------------
A leak rarely appears as a clean field. It appears inside a JSON blob, a rendered table, an HTML
attribute or a log line. So the scan runs over the **serialised** value rather than over the objects,
because the object is clean until something writes it down.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any

#: Markers planted in a canary document. The words are meaningless on purpose: a canary that reads
#: like normal content can be confused with it, and one that cannot be confused is one that cannot
#: hide.
CANARY_PREFIX = "ZQCANARY"


def canary(label: str) -> str:
    """A unique marker for one scope."""
    digest = hashlib.sha256(label.encode("utf-8")).hexdigest()[:10].upper()
    return f"{CANARY_PREFIX}-{label.upper()}-{digest}"


@dataclass(frozen=True)
class Leak:
    """One canary found outside the scope that owns it."""

    canary: str
    surface: str
    where: str

    def describe(self) -> str:
        return f"canary {self.canary} leaked through {self.surface} at {self.where}"


@dataclass
class LeakReport:
    """The outcome of scanning one surface."""

    surface: str
    leaks: list[Leak] = field(default_factory=list)

    @property
    def clean(self) -> bool:
        return not self.leaks

    def describe(self) -> str:
        if self.clean:
            return f"{self.surface}: no canaries from other scopes"
        return "; ".join(leak.describe() for leak in self.leaks)


def serialise(value: Any) -> str:
    """Reduce anything to text so one scanner covers objects, dicts, rendered HTML and logs alike."""
    if isinstance(value, str):
        return value
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="ignore")
    try:
        return json.dumps(value, default=str, sort_keys=True, ensure_ascii=False)
    except (TypeError, ValueError):
        return str(value)


def scan_for(value: Any, canaries: tuple[str, ...], *, surface: str) -> LeakReport:
    """Look for canaries belonging to other scopes in anything a caller might return."""
    text = serialise(value)
    report = LeakReport(surface=surface)
    for marker in canaries:
        position = text.find(marker)
        while position != -1:
            # Record the surrounding context: "it leaked" is less useful than "it leaked inside the
            # citation field", which is what tells the reader where to fix it.
            context = text[max(0, position - 40) : position + len(marker) + 40]
            report.leaks.append(Leak(canary=marker, surface=surface, where=context.replace("\n", " ")))
            position = text.find(marker, position + len(marker))
    return report


def assert_no_leak(value: Any, canaries: tuple[str, ...], *, surface: str) -> LeakReport:
    """Fail with the leaking context rather than a bare assertion message."""
    report = scan_for(value, canaries, surface=surface)
    if not report.clean:
        raise AssertionError(report.describe())
    return report
