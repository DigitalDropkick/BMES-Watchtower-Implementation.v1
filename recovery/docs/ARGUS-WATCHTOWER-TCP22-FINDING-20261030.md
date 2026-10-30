# Argus → Watchtower TCP/22 investigation — October 30, 2026

**Confirmed blocker: the delivered Tailscale access policy does not permit Argus `100.69.40.117` → Watchtower `100.96.25.43` TCP/22. No network, firewall, credential or service change was made.** The existing Sentry `100.122.49.102` → Watchtower TCP/22 permission is present and remains unchanged.

## Evidence collected read-only

| Boundary | Actual observation |
| --- | --- |
| Argus identity | SSH alias `argus`; account `bmesecurity`, UID 1000; Tailscale IPv4 `100.69.40.117`. The earlier supplied `100.111.222.8` is not this verified Argus address. |
| Overlay reachability | Both peers online and in the network map; Argus TSMP ping to Watchtower succeeded in 51 ms. |
| Route | Argus kernel route uses `tailscale0`, table 52, source `100.69.40.117`, UID 1000. |
| Tailnet endpoint settings | Both hosts: `ShieldsUp=false`, `RunSSH=false`, `WantRunning=true`. This path uses ordinary OpenSSH over Tailscale. |
| Destination listener | Watchtower has TCP/22 listeners on IPv4 and IPv6. |
| Host firewall | Watchtower UFW is active and permits incoming TCP/22 on `tailscale0` for IPv4 and IPv6. |
| Delivered permission | Both hosts' relevant TCP rules allow Watchtower ports **1–21 and 23–65535** for Argus. No matching Argus TCP/22 allowance exists. Watchtower additionally has an explicit TCP/22 rule matching Sentry and not Argus. |
| Bounded connection | At `2026-10-30T19:28:54.975982+00:00`, the one additional instrumented TCP connection ran as `bmesecurity` and timed out after **3.003175472 s**. No SSH authentication or application data was attempted. |
| Correlated capture | Both filtered 12-second captures were listening before that connection. Argus captured three outgoing SYNs; Watchtower captured zero matching packets. Both reported zero kernel drops. The captures terminated at their bound; subsequent process checks found no matching capture processes. |

The policy finding comes from the current compiled packet-filter rules delivered to each host, parsed without retaining raw network maps. The exact authored policy rule, editing history and any intended rationale were not accessible. TSMP succeeds before access-policy enforcement; its success alone does not establish TCP permission. [Tailscale policy troubleshooting](https://tailscale.com/docs/features/tailnet-policy-file/manage-tailnet-policies#debug-access-control-policies)

Delivered rule-set SHA256 values, retained for correlation rather than future equality requirements:

- Argus: `f6a37b38a98ec9a7457e1b49c99e27e834c1b0909e67a86b64b6d5b080f10a27`.
- Watchtower: `7a95f2a76899ed115bf425e5088d84131fa2a5054246afaef137b2b3dce4697d`.

Private, sanitized evidence is retained in this worktree under `.local/argus-policy-20261030/`: `argus-delivered-tcp22-rules.json`, `watchtower-delivered-tcp22-rules.json`, `argus-tcp22-captured-probe.json`, the two `*-syn-capture.txt` files, and the two `*-capture-cleanup.json` files. No payload, key, raw policy/network map, camera address or footage is included in this report.

## Exact owner action needed

The available access does not include an authenticated authoritative Tailscale policy editor/API workflow. An owner, administrator or network administrator must save the following additive permission through the tailnet's existing management workflow. If the policy is managed through GitOps, make this same change there; do not create a competing policy authority. Otherwise open the Tailscale admin console's **Access controls → JSON editor**. Preserve every existing rule, including the existing Sentry grant. [Supported policy management and roles](https://tailscale.com/docs/features/tailnet-policy-file/manage-tailnet-policies)

Append this object to the existing `grants` array. If an identical grant now exists, reuse it instead of duplicating it:

```json
{
  "src": ["100.69.40.117"],
  "dst": ["100.96.25.43"],
  "ip": ["tcp:22"]
}
```

The source, destination and protocol/port are each exact. This grants ordinary TCP connectivity and does not authorize SSH login, a shell, commands, model calls or recording changes. [Official grants syntax](https://tailscale.com/docs/reference/syntax/grants#network-layer-capabilities)

Append this assertion to the existing `tests` array, preserving its other tests:

```json
{
  "src": "100.69.40.117",
  "proto": "tcp",
  "accept": ["100.96.25.43:22"]
}
```

Validate/save through that workflow and retain its success result. The assertion checks this specific TCP path; policy tests do not establish that the service is reachable. [Official policy tests syntax](https://tailscale.com/docs/reference/syntax/policy-file#tests)

No host firewall change, Tailscale SSH enablement, service restart, tag change, broad port range or modification to the Sentry grant is indicated by the evidence.

## Verification after the grant is saved

1. Read the current delivered rules again and confirm a matching Argus → Watchtower TCP/22 permission without losing Sentry's existing permission.
2. Run one connection with a three-second timeout from Argus as `bmesecurity`, record its outcome and elapsed time, and close it immediately. A successful TCP handshake is the network acceptance gate.
3. Only then perform the separately scoped reporting credential/forced-command handshake. A TCP success does not establish authenticated reporting, receiver acceptance or recording health.

Do not keep repeating the current failed probe while policy remains unchanged. The initial parent probe and this one captured probe already establish the failure.

## Narrow rollback

Through the same authoritative workflow, remove only the new exact Argus grant above and its newly added matching acceptance test, and validate/save. Preserve all other entries and all intervening changes, especially the user-owned Sentry grant. Do not restore a whole older policy file. Record the resulting revision and confirm the delivered permission was removed. Revoking this network permission does not delete accepted report audit data or replace separate reporting-key revocation.

**State at this handoff:** no grant applied; no host configuration changed; no capture process remains; direct Argus → Watchtower reporting is blocked at the delivered tailnet policy boundary. Independent work through existing operator access can continue within its own authorization.
