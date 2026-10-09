# Sentry → Watchtower SSH failure: confirmed layer and proposed correction

Read-only investigation: October 8, 2026, 22:30–22:34 Eastern
(October 9, 02:30–02:34 UTC). **No network, access-policy, service or credential
change was made.** Supporting sanitized evidence: `SSH-FAILURE-EVIDENCE.json`.

## Confirmed finding

Watchtower's delivered Tailscale packet filter has **no TCP/22 allow rule for
Sentry's actual IPv4 identity `100.122.49.102`**. The matching TCP rule allows
ports **1–21 and 23–65535**, expressly leaving 22 outside its allowed ranges.
The other matching rules cover ICMP and UDP. This is an access-policy-layer block
before Watchtower's operating-system SSH listener and before SSH authentication.

- Sentry `bmess2`: `100.122.49.102`; Watchtower `vps-vii-watchtower`:
  `100.96.25.43`. Both peer records online. Correct route uses `tailscale0`.
- Both hosts' delivered packet filters show the same exclusion. Neither has
  ShieldsUp enabled. `RunSSH=false` on both: the intended service is ordinary
  OpenSSH, not Tailscale SSH. Editing Tailscale SSH user rules would not fix this.
- Both normal SSH listeners are present on port 22. Existing workstation admin
  access succeeded as `ddropkick` on Sentry and `astro` on Watchtower.
- One bounded connection attempt under actual collector account `bmess-ii`
  timed out after 4.0037s. Simultaneous ten-second header-only captures saw four
  outgoing SYNs on Sentry and **zero** matching incoming SYNs on Watchtower's
  `tailscale0`. The captures ended at their bounds; no capture daemon remains.
- No reporting key was provisioned or reused. No authentication attempt or HTTP
  report occurred. Revoked observation credentials remain revoked.
- Current Watchtower source hash still matches the installed candidate. Sentry
  remains in the same actual SETUP cycle, with zero normal reports and four
  technical recording checks PENDING. Both observation roots retain stop markers.

This establishes an actual blocking layer. It does not prove that authentication
or report integration will succeed after a policy correction. The authoritative
editable tailnet policy and its change history were not available through the
host-local read-only access; the original policy line/owner intent is unverified.

Tailscale's documentation explains that TSMP checks can succeed before the access
policy check, and that successful ping does not establish port access:
[policy troubleshooting](https://tailscale.com/docs/features/tailnet-policy-file/manage-tailnet-policies).

## Exact proposed change — PENDING OWNER APPROVAL

In the existing authorized tailnet policy workflow, retain a private copy/current
revision and append this **single object** to the existing `grants` array. If the
policy has no `grants` field, add that field without replacing any existing fields.
Do not paste a replacement whole-tailnet policy or broaden `tag:bme`/`tag:server`.

```json
{
  "src": ["100.122.49.102"],
  "dst": ["100.96.25.43"],
  "ip": ["tcp:22"]
}
```

This permits the Sentry device to reach only Watchtower's TCP/22 listener. It does
not grant an SSH login, sudo authority, application role, camera control, or HMAC
report acceptance. Host keys, OpenSSH authentication and a later expiring
forced-command reporting key remain required. IPv4 is intentional: the reviewed
transport uses the pinned IPv4 address. Recheck device ownership/IP binding before
approval. Do not enable Tailscale SSH or change the UFW rule/sshd configuration.

Validate with the tailnet policy editor's existing test/preview workflow and all
existing policy tests. Add an acceptance test for this precise source/destination
using the policy's established test format. Review the diff: no unrelated rule may
change. The effective filter must then contain TCP/22 for this pair.

Syntax basis: [Tailscale grants](https://tailscale.com/docs/features/access-control/grants)
and [grants syntax](https://tailscale.com/docs/reference/syntax/grants).
This snippet has **not** been submitted to or validated by the tailnet editor.

After approval and application, repeat only the bounded four-second TCP connection
under `bmess-ii`, before provisioning any new credential. A successful socket
connection proves transport only. Then schedule the separate supervised 30-minute
observation window, repeat host/cycle/source preflight, and provision fresh expiring
report-only credentials under that window's scope. The old window stays closed.

## Exact rollback

Remove **only** the new grant object above (and only the matching test added with
it), using the same policy workflow. Preserve intervening policy changes; do not
restore a whole old policy revision over unrelated work. Confirm the narrow grant
is absent in the delivered filter. No service restart, reboot, tag reassignment,
recorder change, database restore or credential operation is required for this
network rollback. If a later observation window had issued a reporting grant,
close that window and revoke its separately tracked credentials using its runbook.

No approval is needed to run the local synthetic demo. This network exception,
fresh production observation window and later repair pilot are distinct gates.
