> Current closure — October 10, 2026: pilot
> `61034f49-7ccf-4f14-8303-23ce82a8611a` is now **CLOSED and consumed**.
> The authorized tracked trial obtained two all-four recording baselines, then
> stopped before Camera1 fault because the relative-clock bound was 2.570818424s
> (limit 2s). Zero stops, repairs, model calls, pilot messages or manual restores.
> All new access is revoked; all three roles are disabled. All four technical rows
> returned to PENDING. Camera4 remains Constant; actual SETUP/human records persist.
> Read [REPLACEMENT-LIVE-RESULT-20261010.md](REPLACEMENT-LIVE-RESULT-20261010.md).
> Resume branch: `pilot/sentry-replacement-live-20261010`; installed source remains
> `737379ca322a9d3fcffa55561e12140c81984b31`. Do not reactivate this identity.
> Next is clock-measurement preparation/rehearsal and review of a new candidate
> and identity, before any separately authorized window and fresh readiness.
> The single-owner exception remains intended; no second approver is required.
> All preparation/activation instructions below are historical.

> Current resume pointer — October 9, 2026: the replacement driver and disabled
> installation review are complete. Read `REPLACEMENT-ACTIVATION-REVIEW.md` and
> `REPLACEMENT-DRIVER-CHECKPOINT.md` before using the historical material below.
> Final installed candidate: `737379ca322a9d3fcffa55561e12140c81984b31`;
> unused pilot: `61034f49-7ccf-4f14-8303-23ce82a8611a`. No replacement clock is active.
> Camera4 is already Constant; do not change it again. Single-owner maintenance
> remains intended. Owner review and separate live-window/readiness confirmation
> are required before activation. The old b1 attempt remains CLOSED.

# Live Sentry maintenance checkpoint — October 9, 2026

**CURRENT: CLOSED, BLOCKED before Camera1 fault. Do not follow the historical resume
instructions below.** Read REPAIR-LIVE-EXECUTION-RESULT.md. One maintenance window
activated20:29:10Z and closed20:30:29Z after an administrative schema assertion.
Camera4 is now Constant6; cameras1–3 remain Manual2. No collection, Camera1 stop/start,
model call or notification ran. All new access is revoked; all roots remain disabled.
The consumed pilot is a185c65b-8496-4993-935b-edbddbdd26ec. Never rerun its driver.

Installed source remains b1c6932c831f1ee9ebc3328e77d60c6e25835d04, all50 hashes matched
in each role. Prior state/budgets/access are preserved. SETUP and0/2 confirmations
are unchanged; all four recording checks remain PENDING. Recorder PID1767 unchanged.
The assertion incorrectly expected runtime_source_commit; the actual central policy
uses runtime_source and was unchanged. Six new local regressions plus the full311
tests pass. Corrected helper/package commit2efe1b57dc2d9e81eeaaf5bda2a5895534939931 is
prepared and locally staged only. No successor production installation is authorized
by this closed trial. A new activation driver must use that helper before the clock,
start with Camera4 already Constant, and bind a new owner pilot/root. Do not simply
change the old driver's assertion and rerun it. The execution report gives next steps.

---

Historical preflight notes (superseded by the closure above):

ACTIVE preflight from 18:44Z. Addam approved candidate b1c6932c831f1ee9ebc3328e77d60c6e25835d04,
Camera4 Constant/new inventory, all-four baseline, scoped temporary access, one Camera1
stop/start attempt, one isolated diagnostic, manual restore and existing private owner
messages. Maximum45min, takeover300s, resolution1800s. Ordinary approvals/state/old
trials/network grant unchanged. No recurring authority. Camera1 remains Manual.

Addam confirmed at 18:48Z: "Ready — I am remote with a helper onsite." Technical
preflight continued afterward. The installed activation gate requires a fresh
readiness/live-approval timestamp within 300 seconds; obtain that final confirmation
when preparation is complete, before starting the clock. No second approver is
required. Stop on failed prerequisites; no source changes after stopping Camera1 and
no second attempt.

Branch pilot/sentry-owner-live-20261009, worktree /home/astro/Projects/bmes-observation-demo-20261008.
Starting HEAD1206fac1c7a79b2b888582e00372d697e0355e7e. Prior checkpoints/exports retained.
Private artifacts .local/repair-live-20261009; do not export raw operational content.
15 focused owner/import tests pass in0.568s; all305 recovery tests passed in13.245s.
Installed50-file hashes, prior ledgers, SETUP cycle/state, existing access, recorder
PID/config and old stop markers match. Clock preflight relative error bound1.5384s.
Read-only tools.effective confirms the existing diagnostic session exposes zero tool
groups; no model call. Installed7390 UI confirms modes2/2/2/0 and Constant6 selection.
All camera flags online/recording; this is not new measured growth proof.

Host-local root-only backups now exist at
/var/backups/bmes-repair-live-20261009-1909/{watchtower,sentry,worker}; Watchtower uses
SQLite backup API. No database restored. Root-owned fixed wrappers were added; the
report/diagnostic wrappers are under /usr/local/libexec/bmes-rp-b1c6932c831f because
the existing runtime-home0750 permissions correctly prevent cross-account traversal.
Those directory permissions were not relaxed. Actual login-account disabled replies
and wrong-command rejection pass for all three wrappers. New inactive configs were
staged. No key/grant/HMAC, allowance, activation lease, Camera4 setting change,
Camera1 stop/start, model call or notification has occurred. All releases remain disabled.

Private administrative drivers are under .local/repair-live-20261009; they stage the
approved fixed configurations and independent cleanup, without changing candidate
source. Compile/review them and freeze hashes before a Camera1 stop. Do not invoke
run_approved_pilot.py without a fresh real owner readiness reply. The driver's new
claim and owner activation are exclusive; never restart it as another attempt.

Preflight is now complete and paused at the explicit fresh-readiness gate. The
async question asks whether Addam's recorder access and onsite helper remain ready.
No answer to that renewed question has arrived. Candidate and administrative source
hashes were rechecked; ADMIN-DRIVER-HASHES-v2.json pins the current private drivers.
Their generated programs compile, configuration construction validates, and scoped
sudoers syntax validates off-path. These checks are not a completed live pilot.
All50 installed runtime hashes match in all three roles; no source patch was made.
The auxiliary browser stopped on its own bounded timer, and its local CDP SSH tunnel
was closed. Reopen that exact loopback tunnel for the Sentry-hosted browser only when
resuming. Do not export the private browser profile or audit directories.

Resume: receive a fresh real readiness reply; record its actual timestamp; reopen
the loopback-only CDP tunnel (local19224→Sentry127.0.0.1:19222); recheck source/state;
run the new exclusive driver once within the300s freshness gate. It must be supervised
through the fault/takeover boundary. If any prerequisite fails, the driver requests
cleanup without a camera stop; if a fault already exists, verify Camera1 recording
and arrange the separately authorized manual restoration instead of assuming cleanup
restores recording. Never restart the driver or replace its consumed claim.
