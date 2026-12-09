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

## What is still missing

| Missing | Consequence |
| :-- | :-- |
| Windows-side autostart | The tunnel service runs inside WSL. If the distribution is not started after a Windows reboot, nothing runs. A Scheduled Task would fix it and needs administrator rights |
| Reboot rehearsal | Recorded as untested until a restart has actually been performed and observed |
| Per-key forced commands | See the gap above |
| Audit of *interactive* sessions | `labctl` logs its own jobs; a shell session leaves no such record beyond `auth.log` |

The first two are the ones the acceptance criteria name, and both are recorded as open rather than
checked off.
