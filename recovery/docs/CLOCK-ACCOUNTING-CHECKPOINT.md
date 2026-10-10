> Current installed review — October 10, 2026: Section A is complete. Read
> [CLOCK-ACCOUNTING-INSTALLATION-RESULT-20261010.md](CLOCK-ACCOUNTING-INSTALLATION-RESULT-20261010.md)
> and [CLOCK-ACCOUNTING-INSTALLATION-CHECKPOINT.md](CLOCK-ACCOUNTING-INSTALLATION-CHECKPOINT.md).
> Candidate 4559a13fb59a05196a85a51da77db4a2acb99cc1 is installed DISABLED on three roles.
> Five finite actual-account synthetic cases and full read-only driver rehearsal
> matched expectations. Prepared 57b6d732-bc42-4f0e-ad78-58656a98a13c is UNUSED.
> No live approval, lease, credentials or allowance exists. Section B is not authorized.
> Closed 61034f49 stays consumed. No restoration-ready confirmation is requested now.
> Historical preparation and closure instructions below are retained, not executable authority.

# Clock/accounting preparation checkpoint — October 10, 2026

PREPARATION COMPLETE. Candidate not installed; no live activation authorized.
Read `CLOCK-ACCOUNTING-PREPARATION-RESULT-20261010.md` and
`NEXT-CLOCK-CANDIDATE-SCOPE.md` first.

Worktree `/home/astro/Projects/bmes-observation-demo-20261008`.
Branch `prepare/sentry-clock-accounting-20261010`.
Base `4e0c5601e4f212f8c27d239d17f9c725d14f9b3d`.
Source `4559a13fb59a05196a85a51da77db4a2acb99cc1`; following documentation commit
is recorded exactly in the Desktop export's EXPORT-MANIFEST.json and `git log -2`.
Installed source remains 737379ca322a9d3fcffa55561e12140c81984b31; all 60 hashes per
role match. Closed/consumed pilot 61034f49-7ccf-4f14-8303-23ce82a8611a is never reused.
All retained candidate files/modes/ownership, markers, revoked access and audit
state were preserved. No new claims, credentials, recording, model, repairs or sends.

Old bound 2.5708184242248535 = descriptive midpoint 0.8658030033111572 plus
uncertainty 1.7050154209136963. Full SSH setup/teardown was timed; raw historical
triples are missing, so exact original network/auth/scheduling contribution cannot
be recovered. Do not call this measured 2.571s clock skew.
New fixed 3-exchanges/host check authenticates first, retains all samples/failures,
rejects contradictory/stepped/late results, gates the padded all-sample interval hull
at unchanged 2s. Initial actual read-only bound 0.249878275; exact-packaged final
bound 0.180654181. Fresh check before claim AND new check before future stop; 10s
freshness at dispatch. No prior rehearsal/readiness substitutes for either.

Resource fix holds the completed cgroup until metrics fsync and separate ACK,
then records final CPU/status and stops exact unit. Original 90s/2s, caps/sandbox
remain; administrative reserve 140s. Local first RemainAfterExit-only failure retained;
corrected actual local systemd rehearsal PASS: peak 15,265,792B, CPU 60,217,000ns at
capture / 66,003,000ns final. Actual Sentry account/sandbox/timeout fixtures remain
pending separate disabled-installation approval. Do not claim those were tested.
45 focused and 356 full Python tests PASS; diff/whitespace/package hashes checked.
Release 62 files + manifest SHA256 e2b2e1de0a85aa34d7f62799477ca6b81f7cbeec090a03abc9104cf47d12233d.

Current SETUP cycle 4527399c-cf39-4aed-ab6a-6956b4dc573f unchanged, 0/2 confirmations,
6 manual PASS / 4 technical PENDING, 34 reports. Camera1 Manual2 / Camera4 Constant6 preserved.
Existing guard timestamp refresh is normal; reference the FINAL old closure audit,
not its intermediate PASS snapshot. Normal policy disabled; owner TCP/22 grant intact.

Private evidence `.local/clock-prep-20261010-hs_zezsz/`; never export wholesale.
Desktop `/home/astro/Desktop/BMES-Clock-Accounting-Preparation-20261010/` plus ZIP.
Next: owner review/approval of disabled installation and harmless host accounting fixtures;
complete/review that milestone before any new window and readiness request.
No second human approver is needed for the intended scoped owner exception.

Safe resume:
```bash
cd /home/astro/Projects/bmes-observation-demo-20261008
git status --short --branch
git log -2 --oneline
python3 -B -m unittest recovery.tests.test_clock_check recovery.tests.test_resource_capture recovery.tests.test_replacement_activation -q
```
No live rollback needed. Preserve both commits/old roots; no reset, amend, push or merge.
