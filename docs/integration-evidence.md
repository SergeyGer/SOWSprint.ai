# Integration evidence: real Qdrant and PostgreSQL

FIN-501 and FIN-502, executed against the isolated test stack (`deploy/compose/test-stack.yml`) on the
development VPS. **These are real services, not mocks.**

---

## Environment

| Component | Value |
| :-- | :-- |
| Host | 8 vCPU, 15 GB RAM, 44 GB free disk |
| Qdrant | v1.12.4 at `127.0.0.1:16333` — healthy |
| PostgreSQL | 16.4 at `127.0.0.1:15432` — healthy |
| Client | `qdrant-client` 1.19.1, psycopg via `RunStore.postgres` |

---

## FIN-501 — end-to-end against real Qdrant

```
backend: qdrant | url: http://127.0.0.1:16333
indexing: 501 corpus entries → 615 chunks (70 EU / 545 US)
          indexed into qdrant via text-embedding-3-small in 7339 ms (10.2 s)
search returned 5 chunks
   Data subject rights handling and data protection impact assessments …
   Personal data breach notification within seventy-two hours …
points in the collection: 615
```

**Result: PASS.** Ingestion, embedding, indexing into a real Qdrant collection and retrieval with
citations all work end to end. 615 points persisted in the collection.

### Defect found: client/server version skew

```
Qdrant client version 1.19.1 is incompatible with server version 1.12.4.
Major versions should match and minor version difference must not exceed 1.
```

A warning, not a failure — but it is a real compatibility risk: the client is four minor versions ahead
of the server. **Fix:** pin the server to a version within one minor of the client, or pin the client
down. Recorded rather than ignored.

---

## FIN-502 — isolation against real PostgreSQL

```
write run with customer_scope = acme/DEMO-FIN
read with own scope:        Payments
read with another scope:    refused — ScopeMismatchError
read with no scope:         refused — MissingScopeError
listing A: 1 · listing B: 0
checkpointer: PostgresSaver connected to real PostgreSQL
```

**Result: PASS.** The scoped read rules that were tested against SQLite hold against a real PostgreSQL
server: a foreign scope is refused, an unscoped read of a scoped record is refused, and the SQL-level
filter returns nothing from another customer. The `customer_scope` column was added to the fresh database
by the idempotent migration on boot.

---

## What this does and does not establish

| Establishes | Does not establish |
| :-- | :-- |
| Real Qdrant stores and serves the corpus | behaviour under production load or at scale |
| Real PostgreSQL enforces the scoped read rules | TLS, authentication hardening or least-privileged roles |
| The checkpointer connects to real PostgreSQL | checkpoint isolation across a full graph run against it |
| The idempotent migration runs on a fresh server | migration against a live production database with data |

**FIN-501 and FIN-502 remain open** until the full P0 suites run against these instances; the checks
above are the first executed evidence, not the complete acceptance matrix.


---

## FIN-501 / FIN-502 as an executable suite

`tests/test_real_stack.py` turns the ad-hoc probes into tests that can be re-run. **Without the
endpoints exported they SKIP, and a skip is NOT RUN, not PASS** — the distinction the specification
asks for.

```bash
export SOWSPRINT_TEST_QDRANT=http://127.0.0.1:16333
export SOWSPRINT_TEST_POSTGRES="postgresql://sowsprint_test:sowsprint_test_only@127.0.0.1:15432/sowsprint_test"
python -m pytest tests/test_real_stack.py -q
```

| Test | Surface |
| :-- | :-- |
| corpus indexes into a real collection | Qdrant |
| retrieval returns citations from the collection | Qdrant |
| a foreign scope is refused | PostgreSQL |
| an unscoped read of a scoped record is refused | PostgreSQL |
| the listing filter runs in SQL | PostgreSQL |
| isolation survives a reconnect | PostgreSQL |
| the checkpointer connects | PostgreSQL |

Result against the deployed stack: **7 passed**. Without the environment: **7 skipped** (NOT RUN).
