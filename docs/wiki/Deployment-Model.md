# Deployment model

**Single-team, multi-customer.** One installation serves one delivery team and several of that team's
customers. This page states what that supports, what it does not, and where the boundary is enforced.

---

## What this is, and what it is not

| Supported | Not supported (deferred) |
| :-- | :-- |
| One delivery team, several customers | Multiple independent organisations on one deployment |
| Customer-scoped documents, runs, exports, histories | Independent tenant administration and onboarding |
| On-premise or private-cloud deployment | Tenant-specific billing and subscriptions |
| Deterministic engine, no keys required | Per-tenant infrastructure provisioning |
| Human approval before any provisioning | Platform-wide migration to per-tenant databases |

**It is not multi-tenant software.** Issue
[#26](https://github.com/SergeyGer/SOWSprint.ai/issues/26) tracks that as a **deferred P3** item, to be
reconsidered only when there is a demonstrated requirement for multiple independent organisations
sharing one deployment.

---

## What "customer" means here

A customer is a **scope**: a `workspace/customer` pair. It is not an identity provider, an account, or
a billing entity. It answers exactly one question — *which customer does this record belong to?* — and
it is the unit everything else is scoped by:

```
acme/DEMO-FIN
acme/DEMO-IND
acme/DEMO-CLOUD
```

---

## Where the boundary is enforced

### Documents and retrieval

`DocumentScope` on every uploaded document. A read from another scope raises; a listing returns
nothing, so not even the *existence* of another customer's document leaks.

### Runs and storage

`RunRecord.customer_scope` is written with the run. `get_run` refuses an unscoped read of a scoped
record and refuses a mismatched scope; `list_runs` filters **in SQL**, because a filter applied after
the rows are loaded is a filter the next caller can forget.

### LangGraph checkpoints

The thread id is namespaced by scope: `acme/DEMO-FIN::run-1` rather than `run-1`. A caller from
another customer **cannot construct the thread id**, instead of being refused after naming it.

> Refusing after access is a check somebody can forget to write. An id they cannot construct is not.

### Caches

Keyed by `(workspace, customer, query, revision)`. A cache keyed by query alone serves the first
caller's result to everyone who asks the same question afterwards — a leak that survives a restart,
because the cache outlives the process.

### Exports

Review and evidence exports are scanned for another scope's canary strings. Every renderer passes
through one redaction funnel, so a field added later cannot bypass the check.

### Revision history

A history belongs to a document, and a document belongs to a scope. Restoring a clause produces a new
revision and cannot reach another document's series.

### MCP tools

`get_evidence` and `audit_contract` search **only the bundled synthetic corpus**. There is no path from
the MCP surface to private customer data, which is why that surface is safe without authentication —
and why it stays read-mostly. `draft_sow` returns a plan and cannot provision.

### Backup and restore

A backup is a per-scope export of that scope's runs. Restoring one customer's record into another
scope fails closed on the next read.

---

## The residual risks, stated

| Risk | Why it remains |
| :-- | :-- |
| **Legacy records are unscoped** | rows written before scoping have no scope and are readable by id; they cannot be protected retroactively |
| **No authenticated identity in the scope check** | a scope is a claim the caller makes, not one the server verifies against an identity provider |
| **MCP server is unauthenticated** | any process that can spawn it can call the tools; it reaches only the synthetic corpus |
| **No per-tenant encryption keys** | data at rest is protected by the deployment's disk encryption, not by per-customer keys |
| **Shared database** | all customers' rows are in one database; isolation is by query, not by physical separation |

**Do not describe this deployment as production-grade multi-tenant isolation.** It is not, and the
architecture above does not become that by adding a scope column.

---

## Deployment options

| Profile | What it means |
| :-- | :-- |
| **Cloud** | cloud models permitted; the historical behaviour |
| **Hybrid** | cloud models permitted; implicit vendor fallback and tracing are not |
| **Fully local** | no egress at all; the deterministic engine backs every call |

See [Data boundary](https://github.com/SergeyGer/SOWSprint.ai/wiki/Data-Boundary) for the egress
channels each profile permits.

---

## When multi-tenancy would be reconsidered

Only on a **demonstrated business requirement**: multiple independent organisations needing one
deployment, with administration, billing and onboarding as separate concerns. Until then, running one
deployment per organisation is cheaper to operate and easier to defend than a tenancy model built
speculatively.
