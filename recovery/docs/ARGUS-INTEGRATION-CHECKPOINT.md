# Latest operational correction — camera motion alerts

Read `ARGUS-MOTION-DETECTOR-RESULT-20261030.md`: owner-authorized detector types
on IDs11–15 were changed None→Simple. All six views persist Simple and report
online/recording; recording mode, other configuration, recorder PID and boot
were preserved. Real doorway motion-to-DM verification remains pending. Vision
configuration was not changed. This does not enable the new BMES observation or
repair rollout. Preserve its old fingerprints as history; future reviewed plans
must account for these approved setting changes. Temporary control tools stopped.

---

# Argus checkpoint — latest October 30, 2026 correction

Read `ARGUS-ADMIN-CORRECTION-RESULT-20261030.md` first, then
`ARGUS-NEXT-BOOT-EXECUTABLE-GAPS.md`. Source7e24c20 is tested and packaged;
all new observation/diagnostic/repair execution remains disabled. The older
checkpoint below is retained history, superseded where the correction report
records a later result.

Addam explicitly chose **keep the boot-based baseline**, prefers no reboot now,
and requested usage conservation until the next reset. Finish the current bounded
disabled installation and save the handoff; defer broader orchestration work and
unnecessary repeat tests. No reboot, credential, claim or observation is authorized
as a side effect of this checkpoint. No new normal trial was consumed.

The corrected candidate tree is identical to independently reviewedfa1196bf:
843 full tests PASS,75 independent focused tests PASS,75 merged focused tests PASS.
Frozen source is `7e24c20f71e64decce9184e0345561fb605947c1` in this same worktree
and branch. Package/manifest hashes are in the correction report. Installed
normal runtime73 and the old206 package/evidence are preserved.

Argus's corrected installation stopped before writes on new recorder/inventory
drift: recorder restarts23:05/23:06Z, same boot, view-definition digests11–16
changed; source/stream IDs, enabled flags and Constant6 modes unchanged. Do not
silently rebind this drift. The final Watchtower outcome is in the correction
report. Neither installed helpers nor a reboot alone constitute a live trial.

Next local engineering is the guarded activation/preflight/start/finish driver
listed in `ARGUS-NEXT-BOOT-EXECUTABLE-GAPS.md`. It must be tested before scheduling
a future normal boot. The current boot's120-second witness gate was missed and
cannot be backfilled. Existing owner/staff finite-window route approval and
Tailscale grants remain valid; no provider key is needed now.

Latest redacted export: `/home/astro/Desktop/BMES-Argus-Admin-Correction-20261030/`.
Preserve the two earlier Desktop exports and their ZIPs. Resume from current Git
HEAD and this checkpoint; do not rerun historical pilots or replace their budgets.

---

# Historical Argus installation checkpoint — earlier October 30, 2026

SECTION A COMPLETE. ARGUS IS NOW BACK ONLINE AT THE SITE.
New observation and diagnostic execution remain disabled. Read
`ARGUS-ADMINISTRATIVE-RESULT-20261030.md` first: Argus administrative installation
passed, but Watchtower installation stopped before mutation because its service
home is owned by UID999 and cannot be a root-execution source ancestor. Then read
`ARGUS-DISABLED-INSTALLATION-RESULT-20261030.md` for the earlier normal installation,
account/sandbox verification, hashes, preservation and exact rollback.
Read `ARGUS-SITE-STATUS-20261030.md` for the subsequent 22:37Z read-only return
check. Recorder and Gateway were active, but uptime was already 27 minutes:
this boot cannot satisfy the approved 120-second witness gate. No window began.

## Resume

- Worktree: `/home/astro/Projects/bmes-argus-anthropic-20261030`.
- Branch: `prepare/argus-anthropic-20261030`.
- Installed candidate: `73d0c5351480875b44b8f9ebbb908c8da29a9cdd`.
- Archive SHA256: `20626828d150db24bde104b5d769364cc7d574369393e5fa8521402cc1b681ef`.
- This branch was pushed to `DigitalDropkick/BMES-Watchtower-Implementation.v1`;
  remote ref verification matched the installed candidate. Resolve later local
  preparation/documentation revisions with `git log`; these are not installed.
- Source preparation now includes the exact actual-host synthetic runtime fixture
  and offline fixed-wrapper/absolute-cleanup artifact generator. Argus scoped
  provisioning now has tested actual ACCESS binding, callback bounds, independent
  cleanup-lock access and truthful partial/unknown results. Latest affected
  provisioning/observer suite: 28 tests PASS at `1b1bafb`. Watchtower provisioning,
  peer attestation, trusted sidecar loader and private handoff now pass local
  rehearsals. Frozen tools commit `20649319cebd7424375674080eab493f8cc6b236`: full
  merged suite823 PASS. A later test-only ancestor regression passed in the
  seven-test loader suite. All six packaged source files remain unchanged.
- Tools2064931 are installed only on Argus under `/opt/bmes-argus-window-tools/`
  with actual root loader/crypto import and disabled sender PASS. Watchtower has
  no tools installation, new wrapper, staging relocation, credential or plan.
  Do not call the package executable there or weaken the ancestor check.

```sh
cd /home/astro/Projects/bmes-argus-anthropic-20261030
git status --short --branch
git log -5 --oneline
```

Both roles contain all 319 exact candidate files. Argus root/runtime imports and
five synthetic capped-runtime cases passed; Watchtower UID999 imports and 49
isolated receiver/guard/transport tests passed. Accounting was captured while
loaded. Both fixture units stopped/unloaded. Only the Watchtower receiver was
briefly refreshed; its scheduled monitor naturally ran successfully afterward.
No recorder/Gateway/bridge/Telegram restart. No normal report, new credential,
live identity/lease or invocation allowance. Shared Sentry code and human records
preserved. All five new Argus tables empty. Existing notification counts unchanged.

Argus SSH alias `argus`, `100.69.40.117`, hostname `bmesecurity-SER`, account
`bmesecurity` UID1000. Recorder build7190, PID12409 and Gateway PID1644 were
unchanged at 21:22:32.770496Z. Views11–16 remain the approved Constant6; no new
camera action. These PIDs are historical, not the new boot's process IDs. The
host returned at 22:37Z with both services active; no remote restart was made.
Do not treat its transport shutdown as an observation trial or authority to reboot.

Watchtower SSH `astro@100.96.25.43`, runtime `ddk-watchtower` UID999/GID988.
Argus remains DEPLOYED at `2026-09-22T19:54:17.271969+00:00`; Sentry remains its
actual SETUP cycle, four technical PENDING rows and unchanged human confirmations.
Preserve both owner-added TCP/22 grants. Check actual state/cycle before later
activation; do not manufacture state to satisfy a gate.

Argus root `/opt/bmes-argus-observation/candidates/73d0c5351480875b44b8f9ebbb908c8da29a9cdd`;
control/config `/var/lib/bmes-argus-observation`; sender data
`/home/bmesecurity/argus-normal-observation`.
Watchtower root `/opt/ddk-watchtower/argus-normal-observation`.
All new policies disabled/PROPOSED/approval=false, stop markers present, scoped
key/HMAC absent. Root-owned Watchtower backup/rollback:
`/var/backups/bmes-argus-observation/20261030T2115Z-73d0c5351480/`.
Never restore its retained database over later work. See the execution report for
the hash-guarded rollback command; it has not been executed.

## Next genuine boot

Addam approved existing Watchtower owner/staff alert routes for the finite
observation. Do not ask for the same notification authorization again. The site
boot has occurred; by restored access the 120-second capture gate was missed.
No new live identity has been selected and no window is running. Preserve that
outcome; later source work cannot manufacture this boot's missing witness.

Next engineering task: correct Watchtower root-executed source and control paths
without changing its service-home ownership. Rehearse a new candidate before any
further Watchtower installation. The current candidate cannot run privileged
Watchtower preparation. Then, with a qualifying boot opportunity, verify
current source/state and arm one new fixed 900-second lease with independent
per-role cleanup before transport activation. Read
`ARGUS-NEXT-WINDOW-BOOTSTRAP.md` for exact ordering and unresolved actual checks.
No live reporting key/lease may be created just to prepare documentation.

The genuine boot witness must finish by boot+120 seconds. Cold-boot SSH and
provisioning timing remain unproved; retain incomplete qualification if missed.
Never backfill from today's late measurements, extend the deadline or rerun a
consumed trial. Exact first accepted check-in+300s cohort comparison; four to five
physical devices/max six views, same identities until the next verified boot.
The finite fresh/stale/fresh trial still needs authenticated normal arrival and
credential cleanup. Encoded segment age may prevent all-view playback before the
fixed deadline. Sampled transition PASS is not all-view qualification/continuity.

No camera stop/start, repair, extra model call or recurring observation is included.
All prior diagnostic budgets and isolated observation evidence remain preserved.
Anthropic profile is already securely configured; no new provider key is needed.

## Retained evidence

The earlier completed diagnostic and isolated recording observations are in
`ARGUS-INTEGRATION-RESULT-20261030.md` and the preserved Desktop export
`BMES-Argus-Integration-20261030/`. Its ZIP is historical and unchanged.
The new installation export is `BMES-Argus-Installation-20261030/` on Desktop.
Never export `.local/` wholesale; use only reviewed redacted artifact allowlists.

Private current evidence: `.local/argus-section-a-20261030/` and
`.local/argus-20261030/section-a-watchtower-20261030T2115Z/`.
Original checkouts, old Sentry roots, closed trials, human records, consumed
allowances and owner network grants remain preserved. No push to main or merge.
