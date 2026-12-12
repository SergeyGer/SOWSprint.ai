"""Checkpoint isolation on a real PostgreSQL server (FIN-502).

The checkpointer keys state by LangGraph's `thread_id`. The runtime namespaces that id by customer scope,
so a caller from another customer cannot construct the thread rather than being refused after naming it.

This test drives a **real graph** through a **real PostgresSaver** and then tries to reach one customer's
state through the other's thread — the negative the specification asks for. Without the endpoints it
SKIPS, and a skip is NOT RUN, not PASS.
"""

from __future__ import annotations

import os
import uuid

import pytest

POSTGRES_URL = os.environ.get("SOWSPRINT_TEST_POSTGRES", "")

pytestmark = pytest.mark.skipif(not POSTGRES_URL, reason="NOT RUN: no real PostgreSQL configured")


def _graph(checkpointer):
    """A minimal stateful graph: one node that records the scope it was asked to write."""
    from langgraph.graph import END, START, StateGraph
    from typing_extensions import TypedDict

    class State(TypedDict, total=False):
        scope: str
        note: str

    def record(state: State) -> State:
        return {"note": f"written for {state.get('scope', '')}"}

    builder = StateGraph(State)
    builder.add_node("record", record)
    builder.add_edge(START, "record")
    builder.add_edge("record", END)
    return builder.compile(checkpointer=checkpointer)


class TestCheckpointIsolation:
    def test_two_customers_cannot_share_a_thread(self) -> None:
        from sowsprint.storage.checkpointer import build_checkpointer
        from sowsprint.storage.scoping import CustomerScope, thread_id

        a = CustomerScope("acme", "DEMO-FIN")
        b = CustomerScope("acme", "DEMO-IND")
        run_id = f"it-cp-{uuid.uuid4().hex[:8]}"

        graph = _graph(build_checkpointer(POSTGRES_URL))

        graph.invoke({"scope": a.key}, config={"configurable": {"thread_id": thread_id(a, run_id)}})
        graph.invoke({"scope": b.key}, config={"configurable": {"thread_id": thread_id(b, run_id)}})

        state_a = graph.get_state({"configurable": {"thread_id": thread_id(a, run_id)}}).values
        state_b = graph.get_state({"configurable": {"thread_id": thread_id(b, run_id)}}).values

        assert state_a["scope"] == a.key
        assert state_b["scope"] == b.key
        assert state_a["scope"] != state_b["scope"]

    def test_the_bare_run_id_does_not_hold_another_customers_state(self) -> None:
        """A caller who knows only the run id must not land on a scoped thread by accident."""
        from sowsprint.storage.checkpointer import build_checkpointer
        from sowsprint.storage.scoping import CustomerScope, thread_id

        a = CustomerScope("acme", "DEMO-FIN")
        run_id = f"it-cp-{uuid.uuid4().hex[:8]}"
        graph = _graph(build_checkpointer(POSTGRES_URL))

        graph.invoke({"scope": a.key}, config={"configurable": {"thread_id": thread_id(a, run_id)}})
        bare = graph.get_state({"configurable": {"thread_id": run_id}}).values
        assert bare.get("scope") != a.key

    def test_the_state_survives_a_new_connection(self) -> None:
        """A checkpoint is durable: a second graph over a new connection reads the same state."""
        from sowsprint.storage.checkpointer import build_checkpointer
        from sowsprint.storage.scoping import CustomerScope, thread_id

        a = CustomerScope("acme", "DEMO-FIN")
        run_id = f"it-cp-{uuid.uuid4().hex[:8]}"

        first = _graph(build_checkpointer(POSTGRES_URL))
        first.invoke({"scope": a.key}, config={"configurable": {"thread_id": thread_id(a, run_id)}})

        second = _graph(build_checkpointer(POSTGRES_URL))
        assert second.get_state({"configurable": {"thread_id": thread_id(a, run_id)}}).values["scope"] == a.key
