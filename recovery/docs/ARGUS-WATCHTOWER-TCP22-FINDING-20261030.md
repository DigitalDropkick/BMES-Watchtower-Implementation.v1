# Argus → Watchtower TCP/22 investigation — October 30, 2026

**Resolved network boundary:** the owner saved the exact Argus → Watchtower TCP/22 grant. The parent session's one bounded connection from Argus as `bmesecurity` succeeded at `2026-10-30T20:12:08Z` in approximately **0.199 s**. A subsequent corrected read-only parser independently confirms Watchtower's delivered inbound filter permits Argus TCP/22 and preserves Sentry's existing TCP/22 permission. No authenticated reporting or recording conclusion follows from this network result. Keep both owner-owned grants during reporting cleanup.

The earlier failure evidence below is retained as history. Neither the audit nor its correction changed network policy; the owner made the grant through the authoritative workflow.

## Corrected filter interpretation and current verification

`PacketFilterRules` is the inspected node's **inbound** filter. Watchtower's rules determine delivery to Watchtower here. Argus's unchanged inbound rule digest is not evidence of an outbound denial or a missing source-host policy update. The earlier text comparing destination selectors in both maps did not distinguish these directions clearly enough; only Watchtower's applicable inbound rules support the destination-policy conclusion.

The first post-grant helper reported `unknown_selector_syntax=true` because it did not understand Tailscale's `*` selector. That incomplete result and the parent session's failed assertion remain retained; they are not relabeled as a successful check. The corrected helper accepts exact addresses, CIDRs, ordered address ranges and `*`, retains unfamiliar syntax as unknown, and refuses to run on a host other than Watchtower. Seven isolated regressions pass, including wildcard source/destination, the prior all-except22 case, preserved Sentry permission and unsupported-selector handling.

The one corrected Watchtower read returned seven rules, `unknown_selector_syntax=false`, `argus_tcp22_allowed=true` and `sentry_tcp22_allowed=true`. Rule index6 includes Argus with TCP ports0–65535: the delivered optimizer can combine the newly authorized port22 with the already allowed other ports. This broad compiled range does not imply that the owner added a broad grant. Sentry's explicit TCP/22 rule remains present. Current delivered digest:

`862edc90e88b1d3ed3a0d19ee79c1486e6264e43e4d15880350ba73eff6bbc91`

Exact read-only destination recipe, from a checkout containing the tested helper:

```bash
ssh -T -o BatchMode=yes -o StrictHostKeyChecking=yes -o ConnectTimeout=5 astro@100.96.25.43 'sudo -n timeout 10s python3 -B -' < recovery/deploy/tailscale_tcp22_audit.py
```

The helper prints only relevant protocol/port matches, booleans and the rule digest; it does not print or retain the raw netmap. Corrected output is retained privately at `/home/astro/Projects/bmes-argus-schedule-20261030/.local/argus-startup-20261030/watchtower-delivered-after-owner-grant-corrected.json`. No additional TCP probe or packet capture was performed for this parser correction.

## Historical failure before the owner grant

**Then-confirmed blocker:** Watchtower's delivered inbound Tailscale policy did not permit Argus `100.69.40.117` → Watchtower `100.96.25.43` TCP/22. The existing Sentry `100.122.49.102` → Watchtower TCP/22 permission was present and unchanged.

## Evidence collected read-only

| Boundary | Actual observation |
| --- | --- |
| Argus identity | SSH alias `argus`; account `bmesecurity`, UID 1000; Tailscale IPv4 `100.69.40.117`. The earlier supplied `100.111.222.8` is not this verified Argus address. |
| Overlay reachability | Both peers online and in the network map; Argus TSMP ping to Watchtower succeeded in 51 ms. |
| Route | Argus kernel route uses `tailscale0`, table 52, source `100.69.40.117`, UID 1000. |
| Tailnet endpoint settings | Both hosts: `ShieldsUp=false`, `RunSSH=false`, `WantRunning=true`. This path uses ordinary OpenSSH over Tailscale. |
| Destination listener | Watchtower has TCP/22 listeners on IPv4 and IPv6. |
| Host firewall | Watchtower UFW is active and permits incoming TCP/22 on `tailscale0` for IPv4 and IPv6. |
| Delivered permission | Watchtower's inbound TCP rules allowed ports **1–21 and 23–65535** for Argus. No matching Argus TCP/22 allowance existed. Watchtower additionally had an explicit TCP/22 rule matching Sentry and not Argus. Argus's own map was corroborating metadata only, not an outbound-permission gate. |
| Bounded connection | At `2026-10-30T19:28:54.975982+00:00`, the one additional instrumented TCP connection ran as `bmesecurity` and timed out after **3.003175472 s**. No SSH authentication or application data was attempted. |
| Correlated capture | Both filtered 12-second captures were listening before that connection. Argus captured three outgoing SYNs; Watchtower captured zero matching packets. Both reported zero kernel drops. The captures terminated at their bound; subsequent process checks found no matching capture processes. |

The historical policy finding comes from the compiled inbound packet-filter rules delivered to Watchtower, parsed without retaining raw network maps. The exact authored policy rule, editing history and any intended rationale were not accessible. TSMP succeeds before access-policy enforcement; its success alone does not establish TCP permission. [Tailscale policy troubleshooting](https://tailscale.com/docs/features/tailnet-policy-file/manage-tailnet-policies#debug-access-control-policies)

Delivered rule-set SHA256 values, retained for correlation rather than future equality requirements:

- Argus: `f6a37b38a98ec9a7457e1b49c99e27e834c1b0909e67a86b64b6d5b080f10a27`.
- Watchtower: `7a95f2a76899ed115bf425e5088d84131fa2a5054246afaef137b2b3dce4697d`.

Private, sanitized evidence is retained in this worktree under `.local/argus-policy-20261030/`: `argus-delivered-tcp22-rules.json`, `watchtower-delivered-tcp22-rules.json`, `argus-tcp22-captured-probe.json`, the two `*-syn-capture.txt` files, and the two `*-capture-cleanup.json` files. No payload, key, raw policy/network map, camera address or footage is included in this report.

## Exact owner action — completed; retain for audit

The agent's available access did not include an authenticated authoritative Tailscale policy editor/API workflow. The owner completed the following additive permission through the tailnet's existing management workflow. Do not duplicate it. The original action was to use the existing GitOps authority if present, otherwise the Tailscale admin console's **Access controls → JSON editor**, preserving all existing rules including Sentry. [Supported policy management and roles](https://tailscale.com/docs/features/tailnet-policy-file/manage-tailnet-policies)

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

**Current state:** the owner grant is present, the destination's delivered permission is verified, and the bounded Argus TCP connection passed. No capture process remains. SSH authentication, scoped report delivery and normal receiver integration are separate checks. The rollback above is a future owner-authorized option, not part of normal reporting cleanup; preserve both owner grants.
