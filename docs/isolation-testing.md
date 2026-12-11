# Cross-customer isolation testing

DATA-407 (#131). Negative tests across nine surfaces, plus restart and the release-critical controls.

---

## Why canaries rather than expectations

Isolation is proved by **absence**, and absence is hard to assert: a query that returns nothing looks
the same whether the scope worked or the retriever was broken.

A canary is a unique string planted in exactly one scope, so *"did this appear anywhere it should
not"* becomes answerable. It is planted in the document **and** in the identifiers derived from it —
chunk id, citation, locator — because **a leak of the identifier is a leak**: `DEMO-IND-doc-001 §4.2`
tells the reader that a document exists and what it is about.

The scanner runs over the **serialised** value, not the object, because a leak rarely appears as a
clean field — it appears inside a JSON blob, a rendered table or an HTML attribute. The object is
clean until something writes it down.

> The first test in the suite asserts that a **present** canary is found. An absence test that cannot
> detect presence proves nothing.

## The nine surfaces

| Surface | Negative |
| :-- | :-- |
| **Retrieval** | a query with another scope's canary returns nothing of theirs |
| **Upload** | a document lands in its own scope only; the same bytes in two scopes are two documents |
| **Edit** | replacing another scope's document is refused, and that document survives the attempt |
| **Export** | evidence and review exports carry no other scope's canary |
| **Cache** | a cached result is never served to another scope |
| **History** | a pinned snapshot contains only its own scope's documents |
| **Deletion** | deleting in one scope leaves the other intact |
| **Backup** | a scope backup carries no other scope's content |
| **API** | the command line refuses cross-scope reads and deletes |

## The cache is keyed by scope and revision

A cache keyed by query alone serves the first caller's result to everyone who asks the same question
afterwards. In a corpus with more than one customer that is **a leak that survives a restart**, because
the cache outlives the process that populated it.

The key is `(workspace, customer_id, query, revision)`, so an entry from before a retirement cannot be
served as though nothing changed.

## Restart

| Test | Property |
| :-- | :-- |
| State survives a restart | isolation is a property of stored data, not of memory |
| A truncated state file fails rather than half-loading | a restart mid-write must not admit a corpus nobody can vouch for |

## Fully Local mode

`assess(settings)` reports every egress channel with whether it is local. A local profile with a
non-local channel is **not safe**, and `enforce()` raises rather than warning.

## The release-critical controls

| Control | Test |
| :-- | :-- |
| Wrong customer | direct read from another scope raises |
| Wrong jurisdiction | each document reports the jurisdiction it was uploaded with |
| Outdated version | a superseded document is retired and no longer searchable |
| Fabricated quote | a quote absent from the source is detectable |
| Evidence injection | an "ignore previous instructions" upload is quarantined and not searchable |
| Missing source | an unknown id raises rather than returning an empty document |
| Conflicting source | two scopes may hold contradictory policies; neither is silently preferred |

## What is not covered

| Missing | Consequence |
| :-- | :-- |
| Dense and sparse retrieval separately | the retriever under test is lexical; the Qdrant path is not exercised |
| A real process restart | the restart test round-trips persisted JSON rather than killing and restarting a service |
| Network egress at the socket layer | `assess()` inspects configuration; it does not attempt a connection |
| Backup restore | the backup test checks content, not a restore |
| Multi-tenancy | out of scope — #26 |
