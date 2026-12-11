"""Customer scoping for the two persistence boundaries that had none.

Why this module is small
------------------------
The product is a **single-team, multi-customer** platform: one deployment serves one delivery team and
several customers of that team. That is not multi-tenancy, and this module does not pretend to be it —
it enforces the one property the model still needs: **a customer's run is not reachable from another
customer's context.**

Two boundaries stored data without that property:

* the **run store** keyed records by `run_id` alone, so anyone holding an id read the run;
* the **LangGraph checkpointer** keyed state by `thread_id` alone, and the thread id was a bare run id.

Both are fixed the same way: a scope is recorded with the record, and a read without a matching scope
fails closed. That is a rule at the boundary rather than an architecture.

What is deliberately not here
-----------------------------
No tenant registry, no per-tenant credentials, no billing, no independent administration. Those are
#26, deferred, and building a piece of them here would create the impression that the platform is
multi-tenant when it is not.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


class ScopeError(Exception):
    """A scoped read or write that was refused."""


class MissingScopeError(ScopeError):
    """A record carries a scope and the caller supplied none. Fails closed."""


class ScopeMismatchError(ScopeError):
    """The caller's scope does not own the record."""


@dataclass(frozen=True)
class CustomerScope:
    """Who a run belongs to. A workspace and a customer, exactly as `DocumentScope` defines them."""

    workspace: str
    customer_id: str

    def __post_init__(self) -> None:
        if not self.workspace.strip():
            raise MissingScopeError("a customer scope needs a workspace")
        if not self.customer_id.strip():
            raise MissingScopeError("a customer scope needs a customer id")

    @property
    def key(self) -> str:
        """The stored form. Slash-separated so a reader can see both parts in a log line."""
        return f"{self.workspace}/{self.customer_id}"

    @classmethod
    def parse(cls, value: str) -> CustomerScope:
        workspace, _, customer = (value or "").partition("/")
        return cls(workspace=workspace, customer_id=customer)

    def owns(self, other: str) -> bool:
        """Whether this scope owns a stored key. Exact match only — no hierarchy, no wildcards."""
        return bool(other) and other == self.key


def check(record_scope: str, caller: CustomerScope | None, *, what: str) -> None:
    """The one rule, used by every scoped boundary.

    * The record carries a scope and the caller does not name one: refused. An unscoped read of a
      scoped record is the shape of the leak this exists to prevent.
    * Both name a scope and they differ: refused.
    * The record carries no scope: allowed, and the caller is responsible for knowing that legacy
      records predate scoping. A record written before scoping cannot be scoped retroactively, and
      pretending otherwise would give a false assurance.
    """
    if not record_scope:
        return
    if caller is None:
        raise MissingScopeError(
            f"{what} belongs to {record_scope} and the caller supplied no scope; an unscoped read fails closed"
        )
    if not caller.owns(record_scope):
        raise ScopeMismatchError(f"{what} belongs to {record_scope}; the caller's scope is {caller.key}")


def thread_id(scope: CustomerScope | None, run_id: str) -> str:
    """The LangGraph thread id for a run.

    Namespacing the thread by scope means a caller from the wrong customer **cannot name the thread**,
    instead of being refused after naming it. Refusing after access is a check somebody can forget to
    write; an id they cannot construct is not.

    A run without a scope keeps its bare id, so existing checkpoints remain readable — and remain
    unscoped, which is stated in the documentation rather than glossed over.
    """
    return f"{scope.key}::{run_id}" if scope is not None else run_id


def split_thread_id(value: str) -> tuple[CustomerScope | None, str]:
    """Recover the scope and run id from a thread id, for logs and diagnostics."""
    scope_part, separator, run_id = (value or "").partition("::")
    if not separator:
        return None, value
    return CustomerScope.parse(scope_part), run_id


def summarise(records: list[Any], *, attr: str = "customer_scope") -> dict[str, int]:
    """Count records by scope. Used by the isolation tests to prove a filter removed something."""
    tally: dict[str, int] = {}
    for record in records:
        key = str(getattr(record, attr, "") or "(unscoped)")
        tally[key] = tally.get(key, 0) + 1
    return tally
