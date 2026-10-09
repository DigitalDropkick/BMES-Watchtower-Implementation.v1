# BMES morning handoff — October 9, 2026

**The repeatable demo works. The complete recovery candidate is built and verified
disabled. Live production acceptance remains pending.** No production changes,
repairs, model calls, notifications or credential restoration occurred overnight.

## Try it

Open `index.html` in `/home/astro/Desktop/BMES-Working-Demo-20261009/`.
Select Fresh evidence → Reports paused; evidence expired → Fresh reports resume:
the four recording checks change **PASS → PENDING → PASS**. The saved run used a
real 181-second reporting pause and finished in 183.099 seconds.

To run it again on the Acer:

```sh
cd /home/astro/Projects/bmes-observation-demo-20261008
python3 -B -m recovery.demo --realtime
demo_run=$(cat .local/observation-demo/LATEST)
xdg-open "$PWD/.local/observation-demo/$demo_run/index.html"
```

Omit `--realtime` for the quick simulated-clock version. `BMES-DEMO-SOURCE.tar.gz`
also runs after extraction without Git. See `DEMO-WALKTHROUGH.md` in the export.

## What works

The actual receiver, evaluator and guard accept signed local HTTP reports, preserve
fields/digests/subsecond timestamps, withdraw stale confidence and restore it with
fresh evidence. Missing measurements stay PENDING; valid stopped measurements
become FAIL. Human checks and confirmations remain separate.

The actual durable controller, fixed camera-1 worker, structured receipts,
independent verifier and notification outbox also run together. Six scenarios cover
verified recovery, false success using old video, unavailable diagnosis, unknown
action outcome, cancellation and delivery failure. Deadlines and restart state persist.

**All recording measurements are synthetic.** Model replies, recorder API actions
and notification delivery are local substitutes. This demonstrates the software,
not live recording continuity, repair or Telegram delivery.

Fixed two source gaps: v3 diagnostic summaries now include all four cameras with
conservative unknown flags; release tools reject enabled modes in every shipped
configuration. These changes are not deployed.

## Live blocker and next approvals

The delivered Tailscale filter excludes **Sentry → Watchtower TCP/22**, allowing
ports 1–21 and 23–65535. A bounded probe showed four SYNs leaving Sentry and none
arriving at Watchtower's Tailscale interface. This fails before SSH authentication.
`SSH-FAILURE-FINDING.md` contains the exact one-device grant and remove-only rollback;
**neither was applied**. Existing admin access works; no new login is needed.

First approve that narrow policy change, then a fresh supervised 30-minute observation
window with new expiring report credentials. After integration passes, separately
resolve camera-4 policy, legitimate readiness/two eligible humans, the camera-1 fault/
repair pilot, new one-model/one-action allowances, fixed timing and owner delivery.

Final live checks: both roots disabled/closed, reporting credentials absent, same
SETUP cycle, 0/2 confirmations, zero normal reports and four technical PENDING rows.
Recorder PID unchanged; 30 Sentry / 34 Watchtower Phase3.1 files preserved. A read-only
API check confirmed expected field types; no fresh video proof was attempted tonight.

## Evidence and revisions

- **198 recovery Python tests**, 12 fake-Gateway Node, 15 bridge Python, 27 application
  Node tests, JS→Python integration and build dry-run passed.
- Desktop/mobile viewer passed; no external requests or page errors.
- **37 release files verified; 17 disabled entrypoints inert**, zero new ledgers.
- Portable demo, tamper rejection, SIGTERM and narrow cleanup verified.

Branch: `demo/sentry-observation-20261008`.
Demo commit: `ee3cbe4a1cafeca3810c525a482747c3656e4ca9`.
Final guarded release: `0267812f747ff4bce7d68aea38aba28236343618`.
Final documentation commit and file/archive hashes: `EXPORT-MANIFEST.json`.
No push or merge; original checkouts preserved.

Detailed evidence: `DEMO-EXECUTION-RESULT.md`, `RESULT.json`, `TEST-RESULTS.txt` and
`PRODUCTION-CANDIDATE.md`. Resume: `recovery/docs/OVERNIGHT-CHECKPOINT.md` in the worktree.

## Stop and cleanup

Completed runs leave no listener or process. Ctrl-C stops a foreground run. The
walkthrough includes a tested PID-scoped SIGTERM command. Remove one inactive run:

```sh
python3 -B -m recovery.demo.cleanup --run "$PWD/.local/observation-demo/REPLACE_WITH_RUN_ID"
```

Cleanup rejects other paths, symlinks and active runs. No live rollback is needed
for this task. Retain existing production backups; never restore an old database,
reset a consumed allowance or rerun an old pilot helper.
