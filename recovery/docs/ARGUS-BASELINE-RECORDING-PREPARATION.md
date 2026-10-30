# Recording collection for the frozen Argus boot cohort

This is additive local source and synthetic verification. It installs nothing,
starts no recording/observation window, and changes no camera, prior report,
credential, approval or recurring job. The original `argus_recording.py` finite
entrypoint and its reviewed six-view policy are unchanged.

`recovery.argus_baseline_recording` supplies the missing producer path for a
future four- or five-device boot cohort. It reuses the existing bounded file
snapshot, rollover measurement, raw-video sampler and finalized-MP4 sampler.
Selection comes from the exact frozen device-to-view identity map, never current
camera count or whichever recordings happen to be available.

## Executable contract

```python
from recovery.argus_baseline_recording import collect_baseline

result = collect_baseline(
    collector_policy,
    receiver_committed_state_after_fresh_passive_roster,
    reserved_shared_sequence,
)
# Only result['evidence'] belongs in the normal recording envelope.
# result['recorder_instance_sha256'] belongs in its outer instance binding.
# This producer does not send or acknowledge a report.
```

The finite supervisor must obtain the protected receiver state through its
authenticated, correlated receipt/preflight path. Arbitrary caller JSON is not
an authenticated baseline. The producer checks the exact evaluator-policy/state
digest, real boot identity, frozen cohort, latest passive-roster shape/freshness,
and that the caller's reserved sequence is exactly the state's next sequence.
It never allocates a separate counter. A missing camera, new arrival or changed
view in the preceding passive roster blocks collection without rebaselining.
Each later observation starts with a fresh roster; recording-only reports cannot
silently become a substitute for current device presence.

The collector policy defaults `disabled`/`PROPOSED`, with no approval or bindings.
It embeds the exact receiver evaluator policy and pins machine, whole recorder
configuration and current recorder-instance hashes. Source hashing requires eight
modules: `argus_baseline_recording`, `argus_recording`, `active_video`,
`recording_evidence`, `boot_source_witness`, `boot_inventory`,
`boot_inventory_capture`, and `isolated_observation`. A combined release may also
include only these recognized shared modules: `argus_normal_transport`,
`argus_startup_supervisor`, and `staged/argus_normal_guard`. Every supplied hash is
verified; the evaluator's collector identity is the digest of that exact manifest.

The recording inventory binding is the new passive collector's static configured
view-definition hash. Storage is independently pinned to the actual selected
recording volume. These are new candidate bindings, not aliases for the closed
fixed-six trial's inventory hash. Never rewrite old state to make it match them.

## Selection and proof limits

Four physical cameras with four views, four with five views, and five with six
views are supported by the existing explicit cohort policy. The default minimum
of four physical devices remains **PROPOSED** in the disabled evaluator policy;
it is not silently reduced when a camera fails. Configured cameras outside the
frozen cohort are not admitted. After the baseline freezes, a missing recording
file, unavailable index, stopped recording, zero growth, decoding failure or
unsupported encoder remains an expected unknown row. No failed row is removed.

The format is derived from each selected camera's actual supported build7190
encoder: `Raw Live`/`Raw Record` use the existing raw MKV sampler; `Encode` uses
the existing finalized MP4 sampler. No slot number selects the decoding path.
Unknown formats, nonzero prebuffer or a segment duration outside the presently
reviewed 900 seconds stay unknown. No setting is changed to obtain a sample.

The actual host boundary verifies the inspected recorder binary, host/account,
boot/PID/start time, saved configuration, source/inventory binding and volume.
Configuration reads bracket metadata collection; an unexpected change stops
admission. Camera files, index contents, raw configuration and credentials remain
host-local. Output contains opaque identities, measurement values, warning counts
and fixed nonsecret failure reasons.

The report uses positive measured file growth, actual media timestamps and
bounded decoding independently for every expected view. MP4 must be closed and
finalized; raw playback retains its existing active-file rules. A newly inspected
old/stale playable clip cannot create fresh playback proof. The warning categories
and SEI diagnostics are retained. A running process, API flag or source socket
witness alone never creates recording confidence.

Fresh authenticated passive presence is retained independently of recording
growth. A confirmed measured zero-growth view with `recording_now=false` can
therefore reach the normal guard as a known recording fault, while missing growth
or unavailable decoding remains unknown. Missing/disabled current definitions
remain unidentified. The producer audit retains the original passive observation
time and report digest, and rechecks its 180-second age limit at completion. It
does not emit a new `source_observed=true` marker on recording reports, so a
recording result cannot be reused as the next required passive roster.

This remains sampled recording evidence. A recent completed sample may precede
the growth interval within the existing media-age bound; the result is not proof
of a fault-free timeline, a post-action boundary, continuous recording, recovery,
physical coverage or human deployment approval. Repair acceptance retains its
separate stronger post-action timing requirements.

## Bounds and fail-closed handoff

The policy has immutable issue/expiry times, at most 1800 seconds, and requires
at least 90 seconds of remaining window before touching the host. Each operation
uses a 35-second growth interval, 75-second internal budget and a required external
90-second supervisor/resource cap. Existing decoders run as UID/GID1000 with one
thread and local-only protocols. No timer or resource unit is installed here.

The caller provides an approved marker at
`/run/bmes-argus-baseline-<32hex>/OBSERVATION_DISABLED`. Presence of that marker,
source/configuration drift, wrong shared sequence, stale passive evidence, boot
or recorder change, storage mismatch, expiry or overrun prevents a report from
being marked ready for intake. The marker, roster age and all bindings are
checked again after collection. A read-only operation already underway can finish
its bounded local work; it cannot submit a late result through this API.

The shared supervisor must reserve the sequence before executing, retain failure
or unknown status durably, and correlate the authenticated receiver result before
advancing its local copy of state. It must not reuse a reserved number following
unknown execution. The separately prepared normal ingress independently validates
binding, replay, freshness, roster gate and exact frozen inventory. Neither this
module nor a producer's `report_ready=true` establishes report acceptance.

Remaining integration is the separately reviewed shared finite supervisor,
authenticated normal receiver installation and a future approved startup hook.
No current-boot backfill is permitted. The five-minute qualification gate and
proposed 120-second initial host-boot capture window are unchanged; the actual
startup investigation found an initial recorder start within that window, followed
by later recorder restarts. Actual initial camera readiness is still unverified.

## Verification and rollback

```sh
cd /home/astro/Projects/bmes-argus-baseline-recording-20261030
python3 -m unittest recovery.tests.test_argus_baseline_recording recovery.tests.test_argus_recording -q
```

Tests exercise the real producer, real growth arithmetic and output schema with
synthetic external file/decoder boundaries. They cover four/five physical devices,
dual views, nonstandard slot numbers, format selection, missing/stopped/unknown
recordings, stale video, warning preservation, fixed sequence/source checks,
roster mismatch, metadata races, deadlines and cancellation. Historical collector
tests verify that its unchanged entrypoint retains its existing behavior.

No live collection was run for this source change. Rollback before installation
is reverting these additive source/test/documentation files; no live rollback or
process cleanup is required.
