# Argus isolated observation and boot inventory

This source candidate has no production installation, timer, service, report grant,
notification route or repair authority. It does not write the normal Watchtower
database, technical checklist, deployment state or human confirmations.

## Run the finite synthetic walkthrough

From the candidate worktree:

```sh
python3 -B -m recovery.argus_observation_demo --directory /tmp/bmes-argus-demo-unique
xdg-open /tmp/bmes-argus-demo-unique/index.html
python3 -B -m recovery.isolated_observation status \
  --database /tmp/bmes-argus-demo-unique/argus-observation.sqlite3 \
  --policy /tmp/bmes-argus-demo-unique/policy.json
```

Choose a new directory on each run; existing state is never overwritten. The
walkthrough uses synthetic inputs, a public synthetic-only signing value and
simulated evaluation times. `transitions.json` retains initial boot capture,
fresh qualification, stale withdrawal, missing-device unknown and fresh
resumption. All assertions must pass. It finishes with its observation disable
marker present and starts no background process. No process-stop command is
needed. Cleanup is deleting only that chosen demo directory through the file
manager; no host/service cleanup applies.

The HTML is an inspectable snapshot. Its freshness expires while open; regenerate
with `status --html > new-snapshot.html` after another accepted report. It does
not poll, send messages or create an external listener. Slot labels are optional
nonsecret mappings from pinned opaque view identity to recorder slot number.

## Three distinct claims

1. **Current samples:** a view may show measured growth and decodable recent
   media even when the expected boot inventory is unknown. Positive samples in
   Detect mode do not prove continuous recording policy.
2. **Boot inventory:** an authenticated, complete identity/device/view report
   within the configured startup capture window forms a candidate set. At or
   after exactly five minutes from the first authenticated check-in, an exact
   fresh device-to-view match freezes the baseline for that boot. This does not
   wait for MP4 finalization. A count alone cannot match; one device may have two
   views, with at most five physical devices and six views in total.
3. **Sampled qualification:** a frozen, currently matching inventory additionally
   requires positive measured growth, verified continuous policy and fresh
   decoded media for every expected view, plus verified adequate storage.
   This is not continuous-timeline, physical-coverage, repair or human approval
   proof. Two snapshots are not a consecutive recording-qualification sequence.

No authenticated startup capture exists for the observed current Argus boot.
Today’s healthy samples cannot retrospectively create it. A future authentic
boot hook is still an integration step; this package installs no hook and never
reboots a host. Inventory does not shrink when devices or views disappear.

## Binding and authentication

The policy binds `argus-ser5`, collector/host/storage/inventory hashes, a separate
`observation_deployment_id` UUID, and the real operational state `DEPLOYED` plus
its existing `operational_state_changed_at` timestamp. This observation UUID is
not a human deployment cycle. `cycle_id` is forbidden here.

`adapt_collector` accepts only the reviewed finite collector contract, with its
exact policy hash, recorder/boot instance, operational binding and recomputed
device/view inventory digest. It preserves unknown growth, missing MP4 playback,
warning counts and actual recording time. It never substitutes the recent
inspection time for the recording timestamp. Mode `Constant (6)` is considered
continuous only with no camera schedule and no global schedule entries. A
current `recording_now` flag does not establish continuous policy. A false or
unavailable current recording flag remains unknown even when the preceding
interval grew and an older sample decoded; the adapter cannot promote it.

An optional strict boolean `source_observed` may carry a separately implemented
collector witness of passive source TCP-byte progress plus a correctly bound
per-view connected state during the measurement interval. This supports inventory
presence independently of recorder buffering. An absent/false witness does not
prove presence; connection/process existence, cached neighbors or an unverified
boolean is not sufficient. The authenticated collector/source hash remains the
trust boundary. Source presence never substitutes for file growth, playable video,
current recording status or verified continuous policy. The source-witness
collector integration is separate from this adapter contract.

Reports contain only opaque identity digests, measurements and timing. Source
addresses, media paths, credentials and footage are excluded by the intake's
strict schema. Actual host collection must use the already-verified SSH host
and runtime boundary. For a local `verified_ssh_capture` ledger, signing at the
adapter authenticates **adapter-to-local-store** only; it does not prove a new
production Argus-to-Watchtower authenticated reporting route. Synthetic data is
explicitly labeled `synthetic_demo`.

The HMAC is SHA256 over the literal bytes `BMES-ARGUS-OBSERVATION-V1\n` followed
by the exact UTF-8 JSON report bytes. The key is supplied separately, never in
policy/report/log output; its SHA256 fingerprint is pinned in the policy.
`receipt.authenticated` from input is never trusted or accepted as a report
field. Replay and ordering checks use the durable report digest, boot UUID,
sequence, observation time and receiver time inside one SQLite transaction.
Fractional timestamps are retained unchanged. Future, stale, malformed or wrong
binding reports cannot pass; valid stopped/unknown reports remain accepted
observations with unknown confidence. Unauthenticated input cannot poison a
previous authenticated baseline; rejected authenticated input withdraws cached
confidence and cannot renew the five-minute gate.

## Inactive defaults and finite local use

`isolated_observation.DEFAULT_POLICY` is disabled/PROPOSED, without a key, lease
or actual binding. A separately approved policy must supply all fields and an
absolute `observation_issued_at`/`observation_expires_at` interval no longer than
1800 seconds. The proposal retains report age at 180 seconds, playable-media
age at 1200 seconds and minimum free space at 10 percent. Configuration is
immutable within one database; restarting does not extend its expiry.

The database must be named `argus-observation.sqlite3` in a private directory
owned by its runtime account. It must not be a symlink, hardlink, pre-existing
other database, or group/world-readable file. Initialization is exclusive;
source changes or policy changes do not silently replace existing state.
Each accepted report atomically retains raw nonsecret measurements, result,
receipt, high-water marks and current boot state. Superseded boot states remain
in `prior_boots`. Read-time evaluation withdraws stale confidence even when
the collector, model or network is unavailable. No scheduler is required for
the local viewer to stop showing expired evidence.

The finite command interface is `init`, `ingest` (stdin report plus
`--signature`) and `status`. Only ingestion needs `--key-file`; status does not
read credentials. Optional `--html` applies to status only. A separately
approved installer would supply protected policy/key paths. This source does
not provision any key or alter host configuration.

To stop new intake, create `<database-directory>/OBSERVATION_DISABLED`. Already
accepted reports remain audit data and confidence still expires. The key can
then be revoked through the same scoped provisioning process that created it.
No camera operation, normal monitoring process or existing credential is
affected. There is no production rollback for this uninstalled source work.

## Remaining integration boundary

The live normal Watchtower receiver still has a legacy Argus path and normal
DEPLOYED alerts can reach existing staff routes. This isolated path intentionally
does not modify it. Normal receiver/evaluator/guard adaptation, notification
delivery policy, protected boot-time capture/transport, and any recurring
collection require their own reviewed integration. No prior Sentry action or
consumed pilot identity is reused by this source.
