# Read-only audit — September 26–27, 2026

## Access, repositories, live services

Execution: `ddrop-acer-linux`, `astro`, Python 3.12.3, Node 24.15.0.
Original repository `/home/astro/Projects/bmes-controls` was clean. Its HEAD and
read-only `git ls-remote origin refs/heads/main` both returned
`91035608d1997da5ddd9909f5ebe38b00966ebd7`. Remote:
`git@github.com:DigitalDropkick/BMES-Watchtower-Implementation.v1.git`.
No fetch, push, default-branch edit or existing local configuration edit was needed.

Isolated worktree: `/home/astro/Projects/bmes-recovery-20260927`, branch
`overnight/sentry-recovery-20260927`. All source changes are confined to `recovery/`.

Watchtower: `vps-vii-watchtower`, supplied `astro@100.96.25.43` works. Normal
`ddropkick` login was denied public-key authentication. Read-only source/schema/hash
inspection used existing noninteractive `sudo -n -u ddk-watchtower python3 -` access.
`/opt/ddk-watchtower/app` is a deployed directory, not a Git checkout.

Baseline existing services (UTC):

| Service | PID | Active since |
| --- | --- | --- |
| `ddk-watchtower-telegram-control` | 435028 | 2026-09-25 06:13:24 |
| `ddk-watchtower-field-receiver` | 435015 | 2026-09-25 06:13:24 |
| `ddk-watchtower-heartbeat` | 435027 | 2026-09-25 06:13:24 |
| `bmes-controls-bridge` | 435014 | 2026-09-25 06:13:24 |
| `caddy` | 2160 | 2026-09-21 15:54:05 |

`ddk-watchtower.timer` active. Relevant existing tables: correlation/topology events,
notification outboxes, operational state, blue field current/reports/guard events.
No existing durable recovery incident/job ownership/deadline ledger was found.
No rows, polling offsets, subscriptions, permissions or approvals were modified.

Sentry: `bmess2`, `ddropkick@100.122.49.102`. Read-only file/metadata inspection
used existing `sudo -n -u bmess-ii python3 -` access. Recorder runs as `bmess-ii` in
`/home/bmess-ii/agentdvr`. `clawd` and `.openclaw/workspace` are not Git checkouts;
there is no demonstrated repository parity for those live operational scripts.
Configured agent workspace is `/home/bmess-ii/clawd`; gateway binds loopback port
18789, token authentication, chatCompletions enabled. No model request was sent.

| Sentry service | PID | Active since (EDT) |
| --- | --- | --- |
| `agentdvr` | 1541 | 2026-09-22 15:20:11 |
| `bmess-alert-listener` | 1146971 | 2026-09-26 14:24:33 |
| `bmess-tamper-alert` | 1542 | 2026-09-22 15:20:11 |
| `cam-proxy` | 1543 | 2026-09-22 15:20:11 |

This confirms process state, not recording health. At 2026-09-27 02:18:34 UTC,
Watchtower's Sentry lifecycle was DEPLOYED, guard `no_report`, and
`blue_field_current` had zero Sentry rows. No recovery test was performed on cameras.

## Deployed source versus supplied code

| Source | Result |
| --- | --- |
| `blue_staff_alerts.py` | Byte-identical to supplied staff patch; SHA256 `25d55c521c749489635a7a2f2f6d261596fca322617c89cbeb93fe8dfd711a74` |
| `telegram_control.py` | Byte-identical to supplied staff patch; `afba46fd63e084dea783cd3ad46eade874ea4d17d840b55b55aae58062022029` |
| `blue_field_guard.py` | Byte-identical to reviewed ORIGINAL, not prepared fix; `e4d1dc7c6180eb0600690946b2353da81e3996841a0e5f9802c7e335d9f4e8e5` |
| `field_report_receiver.py` | Byte-identical to reviewed ORIGINAL, not prepared fix; `845ba94515532e4345d96c95c67dfaee4078a34c1161700bab5812ba72926841` |
| `blue_readiness.py` | Formatting/comments differ from original; complete Python AST matches original fixture (`5c80b796d6ad5641aef285e7610bd3cb414cddb09b06800467102f8f3811aba8`); prepared fix differs |
| installed `controls_bridge.py` | Byte-identical to repository; `913b480c7f857b66deec340c1f69dc8ba746af4364d87e00e19c480d65d7d55c` |

Readiness installed byte SHA256 is
`fa27d5c233d2bf6320c0678dbb164a1cf8e4b23ff31ec27466654f4468ec5f07`.
The existing repository strict evaluator is reused without editing it. Its SHA256:
`53a83e65acaea3f4d261b71da7e4ac51901d84add079f639a8bcaff315cf423b`.
Installing the old prepared field fix would pause existing services, so it is outside
this overnight deployment boundary and was not performed.

## Staff command trace — preserved

The active agent workspace points to `memory/staff-keywords.md` through its MEMORY.md.
The playbook's SHA256 is
`c18e9f59ea09ec772ed8e6a6c60ff361a1185380043d28c5f5da17b6d799a526`.
These are source-level instructions interpreted by the existing conversational agent,
not a verified deterministic dispatcher or a newly executed Telegram flow.

| Staff wording | Current documented behavior |
| --- | --- |
| Home | People present; stop listener, write `/tmp/sentry_motion_paused`, keep recording, check cameras/disk/grid |
| Away | Wait 30 seconds, remove pause file, start listener, prove recording file growth; explicitly do not run `after_hours_start.sh` |
| Sale | Record everything, paging off, Firefox live view, prove disk writes |
| Sale over | Keep recording with paging off while staff pack; arm only after Away |
| Sale off | Exact alias is absent from the inspected playbook; semantic handling is unverified. It was not renamed, removed or tested live |

Legacy `/home/bmess-ii/clawd/scripts/sale_mode.py` is separate: it backs up and rewrites
camera detector/alert settings, restarts Agent DVR and invokes recording control APIs.
The start/stop wrapper scripts refer to `/home/bmesecurity/...` paths even on Sentry.
These scripts are not safe recovery primitives and were neither invoked nor edited.
`sale_mode.py` SHA256: `6e7022648ddb47a26ce8cc2958b81c58d0ca0e27f83cc674274e0da156375ca9`.
Listener source SHA256: `c75cb84ce12afbdff0f37f9e331ab5bf4c7826e833040af8e1f992a9fe423a38`.

No Argus, Ranger, other client host, router, camera API, video file, Telegram API or
conversational gateway was invoked. Local tests use synthetic identities/evidence.

## Confidentiality observation

A deployed AGENTS.md contained embedded camera credentials, which appeared in the
initial tool output before that file was recognized as sensitive. They are not
reproduced in this report or copied into the repository/release. Subsequent source
inspection used filtered output. Credentials were not changed. Any credential
rotation must be planned separately because it can interrupt camera recording.
