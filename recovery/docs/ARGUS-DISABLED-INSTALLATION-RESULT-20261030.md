# Argus normal-path installation — October 30, 2026

**Section A is complete. Argus is ready for normal shutdown and packing.**
The new observation path is installed on Argus and Watchtower, with every new
execution control disabled. No normal recording report, new credential, live
lease, camera action, additional model call or notification was created by this
installation. The next genuine boot observation remains unperformed.

Addam authorized the installation and GitHub push, identified tonight's deployment
site as the next genuine boot, and approved existing Watchtower owner/staff alert
routes for the finite observation window. This does not activate recurring
monitoring or repairs. The owner will message before site power-on.

## Source and exact installed changes

- Worktree: `/home/astro/Projects/bmes-argus-anthropic-20261030`.
- Branch: `prepare/argus-anthropic-20261030`.
- Installed candidate: `73d0c5351480875b44b8f9ebbb908c8da29a9cdd`.
- Candidate archive SHA256:
  `20626828d150db24bde104b5d769364cc7d574369393e5fa8521402cc1b681ef`.
- GitHub branch push was executed and the remote ref independently matched that
  full commit. Subsequent handoff/helper commits do not change installed source.

Argus account is `bmesecurity`, UID 1000, host `bmesecurity-SER`, SSH alias `argus`
at `100.69.40.117`. Watchtower login is `astro@100.96.25.43`; receiver runtime is
`ddk-watchtower`, UID 999/GID 988. These verified accounts supersede generic SSH
username assumptions.

All **319** archive source files matched Git before installation and their
installed hashes afterward on both hosts. The shared recording manifest has 12
modules; cleanup is separately included in the full manifest.

| Host / path | Installed purpose |
| --- | --- |
| Argus `/opt/bmes-argus-observation/candidates/73d0c5351480875b44b8f9ebbb908c8da29a9cdd` | Root-owned immutable candidate, disabled |
| Argus `/var/lib/bmes-argus-observation/` | Disabled startup configuration, protected control/state and synthetic fixture audit |
| Argus `/home/bmesecurity/argus-normal-observation/` | Disabled sender configuration; empty scoped SSH directory |
| Watchtower `/opt/ddk-watchtower/argus-normal-observation/` | Root-owned combined candidate and disabled relay policy |
| Watchtower receiver and guard | Reviewed Argus patches only |
| Watchtower normal policy | Added only disabled `argus_normal_recording` section |
| Receiver and scheduled-monitor `40-sentry-repair-candidate.conf` drop-ins | Combined candidate PYTHONPATH |

Exact configuration/application hashes:

| File | SHA256 |
| --- | --- |
| Argus `startup-config.json` | `e491277d7933013c15ff5fd9e4c4fbd14d5d4c38eb27b1d4023c302d7aca3450` |
| Argus `transport-send.json` | `19683eb636b2bbcb15278e5285d0ea2e30bf9c89444c14e0a2d319bfdaa92b3c` |
| Watchtower `/opt/ddk-watchtower/app/field_report_receiver.py` | `170bf46cba0c75138a6cefccc8e9f2d2e0529bac237c4221a11246df0324ea49` |
| Watchtower `/opt/ddk-watchtower/app/blue_field_guard.py` | `15b0fd19a8e6891a3ea2801ba86eace247a9bab88d126957737b3f6af9dc7723` |
| Watchtower `/etc/ddk-watchtower/blue-field-policy.json` | `ae5d1884c7ea895faa2c772ae2cd08b0f10c253b4c53b6a2bf4893c7003b2b09` |
| Each of the two changed PYTHONPATH drop-ins | `d255f910c495bb8691287d498fcf3ace7a46c02d9dfff04ebede7e3504b8ab38` |
| Watchtower `transport-relay.json` | `29b86229638e5604643b7fecd55cd500e8da9e775fa246fdbc98db8c3c20a398` |

Five additive Argus tables were migrated as UID 999: `argus_normal_state`,
`argus_normal_reports`, `argus_normal_audit`, `argus_normal_history`, and
`argus_normal_closures`. All remain empty. No existing database row was restored
or rewritten by installation.

## Actual installation verification

Argus root and actual UID 1000 imports passed. Disabled supervisor and sender CLIs
returned disabled before collection, key access or SSH. Watchtower UID 999 imports
passed and all eight existing shared Sentry dependencies matched their prior bytes.
Its disabled relay returned in 0.168 seconds with stdin held open, without reading
input or accessing credentials.

| Actual host test | Result | Captured loaded-unit resources |
| --- | --- | --- |
| Argus exact installed runtime with off-path synthetic fixture | Five cases PASS; 0.278628s | CPU 193345000ns; peak 20942848 bytes |
| Watchtower receiver/guard/transport isolated suite under UID 999 | 49 cases PASS; 2.376s | CPU 1041021000ns; peak 40714240 bytes |

Both units used CPUQuota 40%, MemoryMax 512 MiB and strict filesystem isolation.
Argus verified its configured 90-second runtime bound; an actual 90-second timeout
was **not** induced. Its cases covered real disabled rejection, injected bad cap,
injected expiry, create-only claim/duplicate rejection, and loaded accounting with
exact-unit cleanup. Recording/metadata/transport entrypoints were prohibited.
The fixture source SHA256 is
`66ad0dd938bbd4092dbd36f9a7f5e117996e90d8169001a0d27884ad4342be1b`.

The two exact fixture units were stopped and unloaded. Optional MemoryCurrent was
unavailable after exit and was not substituted for peak usage. The synthetic
tests prove installed account/sandbox behavior, not authenticated normal reporting,
camera continuity, a boot baseline or repair.

Only the Watchtower field receiver was briefly restarted. It is active with the
new import path; harmless GET returned its expected POST-only HTTP 501. The
scheduled monitor was not manually started or restarted; its natural 21:23:38Z
run completed with Result=success and ExecMainStatus=0. The bridge retained its
old import path and was not refreshed.

Two bounded preparation failures are retained: a patch dry-run initially used the
wrong strip level, and an Argus supplemental binary check assumed a standalone
CoreLogic.dll. Neither changed live files. Correct strip1/fuzz0 passed; installed
CoreLogic is embedded, and the actual Agent binary was verified instead.

## Preservation and limits

The final Argus preservation audit at 21:22:32.770496Z confirmed recorder PID12409,
Gateway PID1644, six Constant views 11–16 and unchanged unrelated recorder/Gateway
configuration. Watchtower's independent source comparison at 21:25:09.938108Z
confirmed all 319 installed hashes. Human records, Sentry's SETUP cycle and its
four technical PENDING rows were preserved. Argus remains DEPLOYED with the
original `2026-09-22T19:54:17.271969+00:00` timestamp. Existing notification outbox
counts remained 137 and 42 through installation and the later natural monitor run.

No new scoped key/HMAC, live identity, invocation allowance, recurring unit or
observation lease exists. Root/control/report disable markers and repair pause
remain present. All prior consumed trials, isolated diagnostic state and the two
owner-added Tailscale grants are preserved. No further physical access is needed
to finish local tooling; Argus may now be shut down normally for transport.

Earlier actual synthetic Anthropic diagnosis and isolated recording observations
remain documented in `ARGUS-INTEGRATION-RESULT-20261030.md`. Those observations
did not reach the normal Watchtower receiver. Genuine warnings/unknowns for views
14/15 remain; six fresh byte-growth measurements alone do not establish six
playable views or continuous coverage.

## Rollback

Argus installation added files only. Leave the candidate and audit disabled;
no existing Argus service/file needs restoration. Its exact fixture
`bmes-argus-startup-976702df0d4d.service` is already stopped and unloaded.

Watchtower retained root-only backups and a consistent SQLite backup-API audit
copy at `/var/backups/bmes-argus-observation/20261030T2115Z-73d0c5351480/`.
The database copy must never overwrite later reports or human changes.

```sh
ssh astro@100.96.25.43
sudo -n /usr/bin/python3 /var/backups/bmes-argus-observation/20261030T2115Z-73d0c5351480/ROLLBACK.py --execute-hash-guarded-rollback
```

Rollback script SHA256:
`a31aac1b37a207cae74871c76bb755a21ffe802dad5b8d81cdaee3dbb3c6e41e`.
It was syntax-checked and reviewed, **not executed**. It refuses installed-file,
disabled-policy or normal-history drift, restores only the two app files/two
drop-ins, removes only the matching Argus policy section, and refreshes only the
receiver. It retains additive tables, unrelated policy and all audit data.

## Next site step

Message Vega **before powering on at the deployment site**. Complete and verify
the guarded scoped provisioning/cleanup tooling before arming one new absolute
900-second observation window. No current identity or old trial can be reused.
Both cleanup watchdogs and the new reporting route must be checked while recording
collection remains disabled. The genuine early boot capture must complete by
boot+120 seconds; cold-boot SSH/provisioning time is not yet proven. Missing that
bound yields incomplete qualification, never a backdated baseline or a retry.

The finite trial still must demonstrate authenticated normal arrival, exact
five-minute cohort comparison, fresh/stale/fresh evaluation and credential cleanup.
Approximately 900-second encoded segments can remain unknown within this fixed
window. A sampled transition and all-view qualification are distinct results.
No camera stop, repair, further model call or recurring activation is included.
