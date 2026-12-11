# Roadmap

Ordered by what unblocks adoption, not by what is most interesting to build.

```mermaid
flowchart TB
    subgraph now["Shipped in 2.1"]
        N1["Offline-first multi-agent pipeline"]
        N2["Jurisdiction-aware hybrid RAG"]
        N3["Self-verifying audit"]
        N4["Live Jira &amp; Notion provisioning"]
        N5["Authentication"]
        N6["Cost observability"]
        N7["Approval bound to a revision"]
        N8["Persistent runs, reopen by id, journalled retry"]
        N9["Role-based access control"]
    end

    subgraph next["Next — unblocks procurement"]
        P1["<b>On-premise LLM profile</b><br/>guaranteed data boundary"]
        P2["<b>Cloud judge, measured</b><br/>published detection rate"]
    end

    subgraph later["Later — depth"]
        L1["TLS termination"]
        L2["Postgres pilot in production"]
        L3["Clause-level revision at scale"]
        L4["Negotiation playbooks"]
        L5["Multi-tenant"]
    end

    now --> next --> later

    style P1 fill:#7c2d12,stroke:#ea580c,color:#fed7aa
    style P2 fill:#7c2d12,stroke:#ea580c,color:#fed7aa
```

---

## The release plan

This page says *what* comes next and why. The **work packages, dependencies and acceptance gates**
live in the issue tracker, because that is where they are worked on:

→ **[Release plan: 2.2.0 → 2.5.0](https://github.com/SergeyGer/SOWSprint.ai/issues/85)** — the
index, with the critical path and the gates each milestone must prove.

| Milestone | Theme | Exit condition |
| :-- | :-- | :-- |
| **A — 2.2.0** | Secure baseline | Fail-closed isolation and TLS, recovery rehearsal, frozen quality baseline, read-only audit of an existing contract |
| **B — 2.3.0** | Evidence and claim verification | The auditor can see source-backed claims, missing evidence and contradictions. No provisioning from audit |
| **C — 2.4.0** | Customer corpus and evaluation | Private corpus, controlled generation verification, exports, a published benchmark, demo parity |
| **D — 2.5.0+** | Depth | Clause history, playbooks, MCP tools. Tenancy deferred |

The capability being added is **evidence-aware retrieval and claim-level verification**, reusable
across generated and uploaded contracts. It does not replace the deterministic audit, and it does
not make this a general legal chatbot.

**Three things below constrain the order:** private document upload cannot begin until #21, #22 and
#23 are accepted; the verification layer must not become a second orchestration engine; and no
milestone is met until its gate is demonstrated rather than asserted.

---

## Next

### 1. On-premise LLM and guaranteed data residency
**The highest-value item on this list**, and the one most often raised in enterprise
evaluation. A consultancy cannot send client briefs to a third party without a data
processing agreement that permits it, and many cannot at all.

The groundwork exists — every provider is already an adapter behind a common interface, and
self-hosted Whisper, reranking and OpenAI-compatible endpoints already work. What is missing
is a deployment profile that **proves** isolation: declared provider policy, fail-closed
behaviour, and a startup assertion that the resolved configuration makes no cloud call.

→ [Full design](Corporate-LLM)

### 2. Evaluation harness with published results — **shipped for the deterministic checker**

Audit quality used to be asserted from experience. It is now measured: 15 injected defects,
15 found, no findings on a clean contract, 100% precision. See
[LLM quality & reliability](LLM-Quality#how-well-the-audit-actually-works).

The remaining work is the half that is harder to publish: measuring the **cloud judge**, which
needs a pinned provider, a budget and a decision about which model defines the released figure.

This is the difference between "the audit is good" and "the audit detects 87% of injected
defects with a 12% false-positive rate". The second is a claim a buyer can act on.

The synthetic-defect corpus is cheap to build: mechanical injections (remove a mandatory
clause, corrupt a citation id, break the payment arithmetic) need no legal expertise and
produce an unambiguous ground truth.

## Deferred

**Multi-tenancy is a deferred P3 item**, not part of any release milestone. The supported model is
**single-team, multi-customer**: one installation, one delivery team, several of that team's customers.
Customer-level isolation is enforced across storage, checkpoints, caches, exports, revision history and
backup/restore; independent tenant administration, billing and per-tenant infrastructure are out of
scope. See [Deployment model](Deployment-Model).

Multi-tenancy will be reconsidered only on a demonstrated requirement for multiple independent
organisations sharing one deployment. Until then, one deployment per organisation is cheaper to operate
and easier to defend than a tenancy model built speculatively.

## Later

### 3. TLS termination
**Role-based access control shipped in 2.1.0.** Four roles — author, approver, admin and
service — and two rules that matter: an author can never approve their own run, and admin is
appointed rather than assumed. The decision is recorded against the exact revision it covers.

What remains is transport. The application serves credentials and contracts over plain HTTP,
which is acceptable on a single host and not acceptable anywhere else. Terminating TLS at a
reverse proxy is a deployment recipe; shipping it as a supported profile is the work.

---

### 4. Postgres in production
**Persistence shipped in 2.1.0.** Runs, revisions, decisions, operations and events are stored
in SQLite, the checkpointer is pluggable, and a run can be reopened by its identifier after a
restart. Retry after a partial failure reads an operation journal, so a second attempt does
not create a second epic.

What remains is operating it at scale: accepting the Postgres pilot on a real deployment,
with backup and restore rehearsed rather than described.

### 5. Clause-level revision at scale
Locking and targeted edits work. What is missing is a version history across revisions, so
a reviewer can see how a clause evolved through negotiation rather than only the diff from
the previous round.

### 6. Negotiation playbooks
The audit says what is wrong. A playbook would say what to do about it: fallback positions
per clause, what is negotiable and what is not, and which concessions need approval. This is
the artefact legal operations teams actually ask for, and it is a natural extension of the
corpus.

### 7. Multi-tenancy
Deliberately deferred. Tenancy is a compliance boundary, not a database column, and building
it before understanding the data-residency requirements of the target market would mean
building it twice.

---

## Explicitly not planned

| Not doing | Why |
| :-- | :-- |
| **Fine-tuning a model** | Retrieval plus structured output solves the problem. Fine-tuning adds a training pipeline and a drift surface for no measured gain |
| **Becoming a CLM** | Contract lifecycle management is a mature category with real products. Integrating is cheaper and better than replacing |
| **E-signature** | Same reasoning, and it is a regulated activity |
| **Autonomous provisioning without approval** | The gate is why the platform is deployable in a regulated environment. Removing it to save one click would trade the product's main virtue for a convenience |
| **A general-purpose legal chatbot** | This drafts and audits engagements with deliverables and milestones. A chatbot that answers anything answers nothing reliably |

---

## How this list is prioritised

```mermaid
flowchart LR
    A["Does it unblock<br/>a buyer?"] -->|yes| HIGH["<b>High</b>"]
    A -->|no| B["Does it make an<br/>existing claim<br/>verifiable?"]
    B -->|yes| HIGH
    B -->|no| C["Does it make the<br/>product meaningfully<br/>better?"]
    C -->|yes| MED["Medium"]
    C -->|no| LOW["Backlog"]

    style HIGH fill:#7c2d12,stroke:#ea580c,color:#fed7aa
    style MED fill:#78350f,stroke:#f59e0b,color:#fef3c7
```

Two tests, in order: **does it unblock adoption**, and **does it make an existing claim
verifiable**. Features that make the product better without doing either are genuinely
lower priority — and a roadmap that says so is more useful than one that lists everything
as important.

→ [Corporate LLM](Corporate-LLM) · [Decisions](Decisions)
