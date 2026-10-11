# Section A read-only reconciliation — October 11, 2026

Section A was completed on October 10. The repeated authorization was reconciled
against that completed installation; no installation, service refresh, fixture,
clock rehearsal, prepared identity or live allowance was repeated. Section B
remains unauthorized. All candidate controls remain disabled.

The execution report remains `CLOCK-ACCOUNTING-INSTALLATION-RESULT-20261010.md`.
This dated addendum records new read-only observations, not new test results.
Primary host checks ran 2026-10-11T14:16:17.269436+00:00 through
2026-10-11T14:16:25.679627+00:00; a subsequent bounded recorder-backup comparison
resolved the one whole-file hash difference described below.

## Current verified state

- Candidate `4559a13fb59a05196a85a51da77db4a2acb99cc1`: all 62 source hashes match
  on each of the three installed roles. Every retained candidate file hash,
  owner and mode matches the October 10 final audit. All configs/stop markers
  remain disabled; no running candidate unit, access grant, activation lease,
  readiness record or issued allowance exists.
- Prepared identity `57b6d732-bc42-4f0e-ad78-58656a98a13c` remains unused. All files
  of the closed `61034f49-7ccf-4f14-8303-23ce82a8611a` attempt are unchanged.
  Older roots, prior observation evidence and revoked credentials remain preserved.
- The four approved shared-wiring files and their backups match the execution
  report. The guarded rollback helper also matches its recorded SHA256.
- Receiver and bridge remain active/running with the same PIDs, 2332807 and
  2332819. Their account is `ddk-watchtower`; the receiver TCP listener on
  127.0.0.1:8792 accepts a connection. This recheck did not send a recording report
  or repeat the prior authenticated application-health request.
- The monitor timer is active. Sentry remains in SETUP, cycle
  `4527399c-cf39-4aed-ab6a-6956b4dc573f`, unchanged state timestamp
  `2026-10-07T00:26:18Z`. All four technical recording rows remain PENDING;
  manual rows, confirmation records and 34 retained reports are unchanged.
- Recording inventory/storage digests and Camera1 Manual / Camera4 Constant
  settings match the prior audit. Recorder PID remains 1767. This is a
  configuration/preservation check, not fresh recording-health evidence.
- Administrative key and host-pin hashes are unchanged. The owner's existing
  Sentry-to-Watchtower TCP/22 grant remains effective. Notification/action/human
  audit-table hashes are unchanged from the retained installation audit.
- All five existing fixture receipts are unchanged, their recorded outcomes
  match expectations, and the fixture units remain stopped/unloaded. No fixture
  was run again.

## Recorder bookkeeping difference, preserved and explained

`/home/bmess-ii/agentdvr/Media/XML/objects.json` is byte-for-byte unchanged.
The global `config.json` hash changed:

- Prior: `ffaa1bafd126cd0365abe2f72803eeee2dfe45e1615ac3be0750c92ca15af8a6`.
- Current: `1baeaca67442b90deedb965ab33ccf2624f801e5f4caf228c5a32b38266c1734`.
- Current modification time: `2026-10-11T00:07:25.668041+00:00`.

A bounded search of the recorder's XML directory found `config.json.284.bak`
matching the exact prior hash. An on-host structural comparison found only
`/ArchiveCheckTimeStamp`, `/MediaDirectories/0/LastReport`, and
`/MediaDirectories/0/UsedBytes` changed. All other parsed fields are equal.
These are bookkeeping values; no camera, retention, storage-layout or credential
setting difference was found. Neither file was edited or copied off Sentry.
Only hashes, field names and comparison results were retained. The initial
whole-file mismatch remains recorded as false in the audit; it was not erased.

## Retained test results and limits

October 10 results remain: 363 Python tests and eight isolated rollback cases
passed; all five actual-account synthetic accounting cases matched their expected
positive or negative outcomes. The hung-child case retains unknown memory metrics
and incomplete accounting; additional import-probe failures remain disclosed in
the execution report. No failed case is reclassified here.

The prior standalone and full-driver conservative clock bounds were
0.552669071s and 0.439430744s. They are dated rehearsal results, not fresh clock
proof. The two-second gate is unchanged; a future separately authorized activation
must obtain fresh preflight and pre-stop checks and actual operator readiness.
No recording observation, repair, model call or pilot notification occurred in
this reconciliation. No server file or service state was changed.

## Source, exports and next step

Worktree: `/home/astro/Projects/bmes-observation-demo-20261008`.
Branch: `install/sentry-clock-accounting-disabled-20261010`.
Starting handoff: `7c18f7712a5ca8ecc9da37df23800fc1bfdfb318`.
This follow-up changes only this addendum and the checkpoint pointer; the export
manifest records its documentation commit. Installed source remains 4559a13.

The approved archive SHA256 remains
`e2b2e1de0a85aa34d7f62799477ca6b81f7cbeec090a03abc9104cf47d12233d`.
All 40 files listed in the original export manifest verified. The original ZIP
also matches `238e09835157a42dbb63557f8dfea72c14345f3a14b20e16890ef8eb5b8eca2f`.
The original export was not modified.

Read-only evidence is retained privately under
`.local/clock-readonly-recheck-20261011-kmlr25id/`. A separate redacted Desktop
export, `BMES-Clock-Accounting-Recheck-20261011/`, contains this addendum and the
selected nonsecret comparison evidence. Do not export private directories wholesale.

No rollback was necessary. The exact existing rollback remains:

```bash
ssh -T astro@100.96.25.43 'sudo -n /usr/bin/python3 /var/backups/bmes-clock-install-20261010-4559a13/rollback-checked.py'
```

Its SHA256 is `1d5545d728717b4ddf3322dbafc136e38f888b3bdcc955055cf6f463222f0c5c`.
It retains the execution report's hash/state/cycle/disabled/PENDING guards and
does not restore a database or change cameras. Do not execute it merely because
this authorization was repeated.

The next step remains review of the completed Section A report. No access or
readiness reply is needed now. Section B needs separate explicit authorization
for the exact candidate and unused identity; this recheck grants no live authority.
