# Final read-only preservation audit

Run from the Argus development worktree on the operator machine after both finite
observation units have completed and their lease is closed. These commands read
metadata only. They do not collect recording evidence, probe Argus → Watchtower,
invoke the recorder API, write a remote file, create a unit or change a service.
Use the verified Argus alias/account and existing Watchtower account:

```bash
cd /home/astro/Projects/bmes-argus-anthropic-20261030
umask 077
mkdir -p .local/argus-20261030/final-preservation
ssh -T -o BatchMode=yes -o StrictHostKeyChecking=yes -o ConnectTimeout=5 argus 'sudo -n timeout 25s python3 -B - --role argus' < recovery/deploy/argus_preservation_audit.py > .local/argus-20261030/final-preservation/argus.json
ssh -T -o BatchMode=yes -o StrictHostKeyChecking=yes -o ConnectTimeout=5 astro@100.96.25.43 'sudo -n timeout 25s python3 -B - --role watchtower' < recovery/deploy/argus_preservation_audit.py > .local/argus-20261030/final-preservation/watchtower.json
```

Retain and inspect each output. Exit 1 with `audit_incomplete` means the audit
failed to finish; exit 2 means at least one comparison failed, with its actual
result preserved. Exit 0 means the listed comparisons passed, subject to the
proof limits below; it is not a comprehensive historical preservation claim.
Each host has a 20-second internal bound and 25-second external bound. Commands
have a three-second bound; metadata files and database row sets are bounded.
Errors emit only their type. No configuration values, credential stores, camera
addresses, source URLs, human names or report payloads are printed.

The Argus comparison uses the verified **post-change** baseline: six saved modes
11–16 must remain Constant (6), recorder PID 12409 and Gateway PID 1644, unchanged
recorder configuration, and the approved post-registration Gateway configuration.
The static objects comparison normalizes only the six approved mode fields; it
does not silently discard saved counters. A false comparison remains a genuine
unexplained difference until separately inspected. Hashing does not read footage
or the recorder executable. An initial/final configuration read detects an edit
during the audit; false coherence makes that observation unsuitable for proof.

Watchtower opens its database with `mode=ro`, `query_only=ON` and one read
transaction. Argus must retain zero normal reports and actual DEPLOYED timestamp
`2026-09-22T19:54:17.271969+00:00`; its normal intake was not part of this local
walkthrough. The disabled normal evidence policy must retain its saved hash.
Per-system cycle/check/confirmation digests expose no human identity and provide
a future comparison point. They do not create missing historical evidence.

Both roles list only scoped loaded units and installed unit files. After cleanup,
no Argus observation or diagnostic cleanup unit should remain active. Compare
the exact names with the walkthrough's own receipts; do not stop an unfamiliar
unit or claim all system units unchanged without a retained full baseline.
Candidate marker listings record current state; absent markers remain false.
Legacy Sentry candidates use different layouts, so a missing diagnostic-specific
marker there does not by itself mean activation. Inspect the relevant existing
root/pilot markers and documented policy instead.

**Sentry proof limit:** no comprehensive same-day snapshot of old Sentry ledgers
was retained for this Argus task. No Sentry mutation was performed, but this audit
cannot establish byte-for-byte historical equality of every old allowance,
incident or ledger. Current Watchtower Sentry state/digests and existing disabled
candidate markers are reported as observations. Do not overstate them as a
verified historical match. Scheduled monitoring can legitimately advance its
own guard timestamps and unrelated incident records.

The audit has no rollback operation because it writes no remote state. Local
JSON evidence should be retained with the finite walkthrough results. Recording
growth, playable samples, rollover and stale/fresh transitions remain the
separate collector/receiver evidence; this script does not establish those facts.
