# Recording evidence integration — staged only

Nothing in this directory is installed or executed on production. No reporter
credentials, footage, database copy, or production payload is included.

## October 7 repair preparation

The current proposal is `../docs/REPAIR-PILOT-PROPOSAL.md`. Its additive v3 collector
and active-MKV decoder were exercised read-only on Sentry; normal authenticated
production intake remains unconnected. Use `sentry-normal-receiver.patch`,
`sentry-normal-field-guard.patch`, `sentry-owner-route.patch` and
`sentry_normal_guard.py` for that proposed maintenance integration. Do not apply the
older `field_report_receiver.patch` on top of them. The new source-specific receiver
patch is independently exercised by `test_normal_receiver.py`.

Those modules need the reviewed `recovery` and `bridge` packages on the production
Python import path before a patched app imports them. Proposed path:
`PYTHONPATH=/opt/ddk-watchtower/bmes-repair-pilot`, retaining any existing entries.
Apply only after fresh base-hash checks, staged compatibility checks and backups.
This directory does not install those changes or authorize enabling observation,
diagnosis, repair, or delivery. The sections below describe the earlier package.

The October 7 review corrections preserve fractional arrival timestamps and optional
old playback as negative-report data, retain structured action receipts and explicit
pilot outcomes, and pair pilot degradation/recovery using existing durable routing
history. See `../docs/OBSERVATION-ONLY-INSTALLATION-SCOPE.md` for the next proposed
installation. That first milestone excludes `sentry-owner-route.patch`, action/model
grants, recurring timers and the camera-stop test. None of these patches is live.

## Earlier staged contract

`reporter_contract.py` is a transport-free adapter for a future independently measured
reporter. It requires an approved deployment and exact four-slot inventory, preserves
measurement timestamps, and exports only allowlisted nonsecret fields. Missing growth,
recent completed-clip, or playback evidence stays unknown. It does not collect those
measurements or treat process state as proof. The actual collector and authenticated
sender integration remain unverified because no reporter was located in the bounded
Sentry source/unit search. No camera slot or disk baseline is approved by this file.

`field_report_receiver.patch` reuses the previously reviewed receiver fix. Its base
SHA256 is `845ba94515532e4345d96c95c67dfaee4078a34c1161700bab5812ba72926841`, matching
the inspected live receiver. Apply only in a separately authorized maintenance window,
with the already reviewed `blue_field_evidence.py` and an approved evidence policy.
The existing field guard/readiness consistency changes remain part of that earlier
maintenance package; this file does not replace their deployment review.

Isolated compatibility tests execute source-derived old/new request handlers against
temporary SQLite databases and synthetic HMAC inputs. The existing receiver already
preserves the complete JSON payload, including deployment/inventory and growth/playback
timestamps: **no database schema change is required**. Its legacy healthy verdict can
still be false and it accepts report regression. The existing strict evaluator and
prepared receiver fix reject missing proof, replay/older reports, excessive future
timestamps and malformed payloads while preserving authentication.

Fixtures under `recovery/tests/fixtures/` derive from the supplied reviewed receiver
sources, with listener/startup statements removed and the default database redirected
to a nonexistent test-only path. Tests override database and secret directories before
calling handlers; no production service, socket or credential is used.
