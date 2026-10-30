# Finite Argus observation walkthrough

This command performs **one new, explicitly approved, isolated read-only observation**. It is prepared source, not evidence that an actual host trial has run. Do not run it until the current source, recording-mode/inventory preflight, and finite observation scope have been reviewed. It does not install recurring collection or connect to normal Watchtower intake.

From the reviewed source checkout on Acer, run:

```bash
python3 -B -m recovery.argus_live_walkthrough \
  --execute-approved-finite-observation \
  --export-directory /home/astro/Desktop/BMES-Argus-Finite-Observation-NEW
```

Use a new export directory name. The command prints the exact private run directory when it finishes. The default private parent is `.local/argus-20261030/final-observation/` under the checkout; each run gets a new UUID. An existing run cannot be resumed. Starting this command again requires another separately authorized finite scope; failure does not grant a retry.

The command uses the existing strict SSH identities and host keys. It reads the real Watchtower operational binding but writes only its new local isolated database. Host collection is the reviewed ephemeral resource-capped supervisor: 35-second measurement windows, bounded decoder subprocesses as the Argus runtime account, 90-second external timeout, exact-unit accounting and cleanup. Configuration, source, recorder instance, inventory/storage and operational state are checked by that supervisor before and after each collection.

The sequence is fixed:

1. Prepare one immutable 30-minute lease and bind a private local intake to its actual source, policy, instance, inventory, storage and operational-state hashes. A random local HMAC key stays in the private intake directory. No reporting credential is provisioned on either host.
2. If a natural rollover estimate fits with cleanup and resumption headroom, wait for it. Then collect once and immediately adapt, sign and validate the measurements. The intake supplies its own actual receipt timestamp; neither captured observation time nor SSH receipt time is used to backdate it.
3. Stop new reporting for 185 seconds. Evaluate the real stored evidence with the current clock and save the expired confidence result. Recording continues throughout.
4. Collect once more, with a fresh set of unchanged-binding checks, and immediately evaluate the accepted result. There are at most two collection attempts, including failed/unknown attempts, and no lease extension.
5. Always disable the local intake and close the known lease, including on interruption or failure. Only the exact finite collection units are stopped. Remote cleanup failures remain unknown and do not become a passing result.

Every 30 seconds, console-only progress shows the current stage. No staff/customer message, model invocation, camera setting change, stop/start, repair, production report or normal notification is generated.

Open the export's `index.html` for the final disabled snapshot, plus `fresh.html`, `stale.html`, and `resumed.html` for the evidence progression when available. Each HTML is a static snapshot with an evidence-age indicator; an older snapshot visibly expires. `EXECUTION-RESULT.json` records acceptance, rollover, expiry/resumption and cleanup checks. `fresh-measurement.json` and `resumed-measurement.json` include the nonsecret per-view growth, sample timing, warnings, storage and resource measurements. Missing steps are explicitly incomplete. Private keys, policy/key fingerprints, raw media paths, SQLite state and full host audit directories are excluded from the export.

`PASS` means both isolated authenticated receipts, a measured natural rollover, actual expiry and return of sampled confidence for at least one identical view, plus verified shutdown. It does **not** mean every camera is healthy. `PARTIAL` identifies an incomplete check, including absent rollover, unavailable playable evidence, or unknown cleanup. `FAIL` records an exception and its stage without printing arbitrary error values. Genuine negative or unknown views remain visible in every result. The actual source retains detailed private per-collection audit evidence.

This collector currently covers exactly six recorder views (11–16) mapped to five physical devices. The current boot began before authenticated startup capture existed, so its boot baseline remains unknown. This command cannot retroactively establish that baseline, confirm physical scene placement, prove a fault-free continuous timeline, demonstrate repair, or change deployment approval.

To stop this command, press Ctrl+C in its terminal. The signal runs the same bounded cleanup. If that terminal has already ended, close only the printed private lease:

```bash
python3 -B -m recovery.argus_observation_trial close \
  --directory /absolute/private/run/directory
```

The independent close command does not depend on Watchtower availability, model/provider state or current source hashes. Confirm its actual `disabled` result; a failed SSH cleanup is not proof of remote shutdown. Each already-launched resource-capped collection remains bounded to 90 seconds. No broad process kill, recorder restart, database restore, key revocation or production rollback is part of this isolated walkthrough. Retain the private evidence and redacted export; deleting evidence is unnecessary for shutdown.

Validation: the focused walkthrough tests use the actual adapter, HMAC validation, SQLite intake and evaluator with synthetic host results and a simulated test clock. They cover fresh/stale/fresh, genuine unknowns, no boot baseline, missing rollover, actual receipt semantics, binding rejection, stale-result rejection, interruption, headroom exhaustion, unknown cleanup, create-only identity, and export redaction. Those automated cases are not live-host proof.
