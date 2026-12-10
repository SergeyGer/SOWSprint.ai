# Lab access model

How the lab host is reached, what is permitted across that boundary, and what is not. INFRA-302
(#79).

**No hostname, address or account name appears here.** The model is described by its shape.

---

## The shape

```
   operator workstation          relay (public)              lab host
   ────────────────────          ──────────────              ────────
                                        ▲                         │
                                        │  outbound SSH           │
                                        └─────────────────────────┘
                                           (host dials out)

   maintainer ──ssh──► relay:2222 ──tunnelled──► lab host sshd
```

The lab host **dials out**. It listens on no port that the internet can reach, needs no firewall
rule, and behind NAT requires no port forwarding. The relay holds one listening socket bound to
`127.0.0.1` only, so even the relay does not expose the lab host to its own network.

The trade-off is honest: if the lab host is off or the tunnel is down, the host is unreachable and
there is nothing to retry against. That is the correct failure mode for a machine holding client
documents.

## Why not a VPN

A tailnet would be tidier, and the specification proposes one. It also requires installing a client
with kernel-level networking on both ends, and a third party to hold the coordination plane. For two
hosts and one maintainer, a reverse tunnel delivers the same property — **no inbound reachability** —
with one systemd unit and no new dependency.

If the lab grows to several machines, this decision should be revisited rather than extended.

---

## Authentication

| Control | Setting | Why |
| :-- | :-- | :-- |
| Method | public key only | a password on an account that can run Docker is one shared secret from being somebody else's machine |
| Root login | key only (`prohibit-password`) | the account administers the lab; locking it out would mean recovering through the Windows console |
| Agent forwarding | off | nothing here needs to carry a credential onward |
| X11 forwarding | off | same |
| Keyboard-interactive | off | it is a password prompt wearing a different name |

Verified with `sshd -T` after reloading the daemon, not assumed from the configuration file.

---

## The allow/deny matrix

| Action | Permitted | How |
| :-- | :-- | :-- |
| Reach the lab host from the internet | **no** | it listens on nothing inbound |
| Reach the lab host from the relay's loopback | yes | the forwarded port |
| Authenticate with a password | **no** | disabled in `sshd_config.d` |
| Run a named job | yes | `labctl <job>` |
| Run an arbitrary command | yes | **this is the gap**; see below |
| Reach the internet *from* the lab host | yes | needed for package installs, model downloads, `git fetch` |
| Reach the relay's other services | no | forwarded port only |

### The gap, stated plainly

`labctl` provides named jobs and an audit trail. **It is not a jail.** Whoever holds the key can
open a shell and run anything, because that is what an SSH session is.

Calling this a restricted launcher would be the kind of claim this repository exists to avoid. What
it does provide is what a reviewable remote operation actually needs: a fixed list of recognised
jobs, a refusal for anything else, and a log of every invocation with a timestamp and pid.

Closing the gap properly means one of:

- a forced command per key, which removes interactive development entirely;
- a separate unprivileged account with `sudo` limited to named commands;
- moving the jobs behind an authenticated HTTP endpoint on the relay.

None of those is done. The first is the smallest and the most disruptive.

---

## Running as a service

`lab-tunnel.service` on the lab host keeps the tunnel up:

- `Restart=always`, `RestartSec=10` — a dropped connection is re-established, not abandoned;
- `ServerAliveInterval=30`, `ServerAliveCountMax=3` — a dead path is detected within 90 seconds.

The last one matters more than it looks. Running the tunnel by hand, the failure mode observed was
not "connection refused" but a listener that accepted TCP connections and never answered: the port
was open, the SSH banner never arrived, and every attempt hung until timeout. A keepalive turns a
silent death into a restart.

---

## The failure the reboot exposed

The first machine-level reboot did not come back, and the reason is worth recording because it is
not visible from either end alone.

The forwarded port was listening. The tunnel service was active. Every attempt hung at the SSH
banner. On the relay:

```
error: bind [127.0.0.1]:2223: Address already in use
```

The **pre-reboot** tunnel session was still holding the port. Its client had vanished with the
machine, but the TCP connection was never closed, so the relay's sshd kept the session — and the
forwarded listener — alive. The new session could not bind, exited, was restarted by systemd, and
failed again ten seconds later. It looked like a working service that silently served nothing.

A clean service restart does not reproduce it: the client closes properly and the port is
released. Only a client that disappears without closing triggers it.

### The first fix was not enough

`ClientAliveInterval 30` with `ClientAliveCountMax 3` on the relay reaps a peer that stops
answering. Measured, twice:

| How the client died | Port released after |
| :-- | --: |
| `kill -9`, so the kernel sent a FIN | 10 s |
| Packets blackholed, client alive but silent | 51 s |

Both work. And the failure **recurred anyway**, three times in one day.

The reason is that both keepalives answer the wrong question. The client's `ServerAlive` proves the
*relay* is alive. The relay's `ClientAlive` proves the *client* answers. **Both can be true while
the forwarded port carries nothing** — and that is the state that hung three times, for twenty
minutes at a stretch.

### What actually detects it

Test the property that matters: does the port speak SSH?

`tunnel-watchdog` runs every minute on the relay. For each forwarded port it opens a socket, reads
the first four bytes, and expects `SSH-`. A listener that accepts and stays silent for five seconds
is broken *whatever the process table says*, and its session is stopped so the client can rebind.

Verified in both directions:

| Situation | Watchdog | Result |
| :-- | :-- | :-- |
| Healthy tunnel | runs, logs nothing | untouched |
| Listener that accepts and never answers | detects, stops it | port released |

The second case was reproduced with a socket that accepts and sleeps — the exact failure shape,
without waiting for it to happen by chance.

### And the service must never give up

`StartLimitIntervalSec=0` on the client unit. The journal showed **27 restarts** during one outage;
systemd's default rate limit would have stopped it, and a tunnel that stops retrying is a lab that
disappears quietly. It kept trying, which is what let the watchdog fix the situation without a
person being involved.

The lesson generalises: the keepalive added to the *client* earlier detects a dead relay. This is
the mirror image, and it was missing. **Both directions need it, and only one was configured** —
which is exactly the kind of asymmetry that looks fine until the moment it matters.

## The reboot rehearsal

Performed, and the result is a number rather than a hopeful sentence.

| | Before | After |
| :-- | :-- | :-- |
| Boot id | `962826eb…` | `028ebe76…` — a real reboot, not a service restart |
| Uptime | 4 h 6 m | 0 m |
| Tunnel service | active | active, entered at 13:22:01 without intervention |
| sshd | active | active |
| Ollama | active | active |
| Installed models | 3 | 3 |

The forwarded port was reachable **20 seconds** after the distribution came back. Nothing was
started by hand.

That is the WSL layer proven. It is not the whole story, and the difference matters.

## The machine-level reboot

The gap above was closed and then tested end to end, with **no operator action after logging in**.

| | |
| :-- | :-- |
| WSL boot id | `eb5d64dc…` — a new machine boot |
| Tunnel service | active, entered at 15:45:45 on its own |
| Scheduled task | ran at 15:46:02, result `0` |
| Ollama, models | active, 3 |
| Time to reachable | under 10 seconds after the distribution started |

The chain that had to work: Windows Task Scheduler fires 30 seconds after logon → starts the
distribution → systemd brings up `ssh.socket` and `lab-tunnel.service` → the tunnel claims the
forwarded port on the relay → the relay has reaped the previous boot's dead session.

Any one of those failing leaves the host unreachable, and two of them did fail before this ran.

### The scheduled task

| | |
| :-- | :-- |
| Trigger | at logon, 30-second delay |
| Action | `wsl.exe -d <distribution> -u root -- true` |
| Run level | **Limited** — administrator rights were not needed |
| Settings | start when available, no execution time limit |

The delay is not cosmetic: WSL needs a user session, and the network has to be up before the
tunnel inside it can reach the relay.

### The limit that remains, stated

The task fires at **logon**, not at boot. If nobody signs in, the lab does not start — which is the
correct behaviour for a machine holding client documents, but it is a limit rather than a feature.
Enabling automatic logon to work around it would trade the wrong thing for convenience.

## What is still missing

| Missing | Consequence |
| :-- | :-- |
| Per-key forced commands | See the gap above |
| Audit of *interactive* sessions | `labctl` logs its own jobs; a shell session leaves no such record beyond `auth.log` |

The TLS stand is accepted end to end; the arrangement and the evidence are in
[](tls-acceptance.md). The relay must also expose port 443 and restart the
application service when the tunnel returns.
