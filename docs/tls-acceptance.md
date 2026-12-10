# TLS acceptance on a real stand

#22. The code shipped earlier; this is the acceptance it never had.

---

## What was missing

`transport.py` refuses a cleartext bind on a published address, `docker-compose.tls.yml` runs Caddy
in front of the application, and the Caddyfile sets HSTS. All of that was tested against a local
container — **nothing had ever obtained a real certificate or served a real client over TLS.**

## The arrangement

The application runs on a machine behind a home NAT with no public address. The relay has the public
address and already carries a reverse SSH tunnel for operator access.

```
internet ──▶ :443 relay ──▶ Caddy (TLS terminates here)
                        ──▶ 127.0.0.1:<tunnel> ──▶ application (behind NAT)
```

Terminating TLS at the relay is not a shortcut: it is the only arrangement in which the certificate
is issued to a host that can answer the ACME challenge, while the application host stays unreachable
from the internet.

## The hostname

`sslip.io` resolves a name derived from an address back to that address. So a real Let's Encrypt
certificate is obtainable **without a domain purchase**, which is what made this acceptance possible
without waiting on one.

When a branded domain exists it replaces one line: the site address. Nothing else in the
configuration refers to the name.

## What was served, precisely

The application was started with the **deterministic offline engine** — mock drafting, mock audit,
hash embeddings — because this acceptance is about the transport, not about model quality. A TLS
stand that also requires a provider account is a stand that does not get rehearsed.

## Verified from outside

Every check below ran **from the application host**, not from the relay — the request leaves the
home network, reaches the internet, and comes back to the relay's public address. A check run on the
relay itself would only prove loopback.

| Check | Result |
| :-- | :-- |
| HTTPS | **200**, 1635 bytes |
| It is the application | page contains the Chainlit shell |
| WebSocket upgrade | **200** |
| Certificate issuer | Let's Encrypt |
| Certificate subject | the sslip.io name for the relay address |
| Validity | 2026-12-10 → 2027-03-10 |
| HTTP → HTTPS | **308** to the HTTPS URL |
| HSTS | `max-age=31536000; includeSubDomains` |
| `X-Content-Type-Options` | `nosniff` |
| `X-Frame-Options` | `DENY` |
| `Referrer-Policy` | `strict-origin-when-cross-origin` |
| `Server` header | removed |

Renewal is Caddy's own and needs no cron entry: the certificate is renewed at two thirds of its
lifetime, and the process is supervised by systemd.

## What this acceptance does not prove

| Not covered | Why it matters |
| :-- | :-- |
| A branded domain | the mechanism is proven; ownership of the name is not. For production with client documents the name must be the customer's, or DNS control belongs to somebody else |
| Client certificates / mTLS | the specification does not ask for them, and nothing here would support them |
| The certificate surviving a DNS change | renewal assumes the name still resolves to this host; a failed renewal is silent until expiry unless monitored |

The last one is the real residual risk: Caddy will retry, and if the record has moved, it will keep
failing quietly. A monitoring line on certificate expiry belongs with the observability work.

## Configuration in the repository

`deploy/Caddyfile.relay` is the relay-terminated variant, with the address and proxy target injected
at deployment time — a public address must not be committed, and `scripts/check_private_infra.py`
fails the build if one is.
