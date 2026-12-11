# Isolated test stack (FIN-501 / FIN-502)

Qdrant and PostgreSQL on the development VPS, isolated from everything else on the host.

---

## Status: deployed and healthy

| Service | Endpoint | State |
| :-- | :-- | :-- |
| Qdrant v1.12.4 | `127.0.0.1:16333` (HTTP), `127.0.0.1:16334` (gRPC) | **healthy** — `healthz check passed` |
| PostgreSQL 16.4 | `127.0.0.1:15432` | **healthy** — `pg_isready` |

Host: 8 vCPU, 15 GB RAM (11 available), 44 GB free disk after deployment.

## Why the isolation matters

The host also runs the harness web UI, Caddy and an Ollama instance. The stack has **its own compose
project name, its own volume prefix and its own ports**, so bringing it up or tearing it down cannot
touch another project's data.

**Ports bind to `127.0.0.1` only.** A test database has no business on a public interface, and the host
firewall's default-deny is not a substitute for not listening.

## Credentials are fixtures, not secrets

The PostgreSQL password in the compose file is a throwaway for a loopback-only test container. A real
deployment supplies its own; **this file is not used for one**.

## Commands

```bash
docker compose -f deploy/compose/test-stack.yml up -d
docker compose -f deploy/compose/test-stack.yml ps
curl -sS http://127.0.0.1:16333/healthz
docker compose -f deploy/compose/test-stack.yml down          # keep volumes
docker compose -f deploy/compose/test-stack.yml down -v       # destroy the fixtures
```

## What this changes about FIN-501 and FIN-502

They were blocked on absent services. The services now exist, so the integration and negative tests can
be executed against **real Qdrant and real PostgreSQL** instead of being recorded as NOT RUN.

| Task | Before | Now |
| :-- | :-- | :-- |
| FIN-501 end-to-end regression | blocked | **executable** |
| FIN-502 security and isolation negatives | blocked | **executable** |

## What is not yet done

The tests themselves. Deploying the services removes the blocker; it is not the evidence. FIN-501 and
FIN-502 stay open until the P0 suites have been executed against these instances and their results
published.
