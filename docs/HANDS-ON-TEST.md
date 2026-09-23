# Staff acceptance before the meeting

Allow 40–45 minutes after the connected build, runtime secrets and BotFather allowed origin are ready. These checks require real people and the physical staff iPad; automated browser emulation is not a substitute. Stop at a failed access-control check and keep the app unavailable until repaired.

| Time | Check | Pass evidence |
| --- | --- | --- |
| 0–5 min | Open `https://control.bluemoonestatesales.net` on the iPad and phone. Confirm the footer and `/api/health` match the current release. | Clear readable layout, three named cards, no clipped controls, no made-up health. |
| 5–15 min | Sign in using one enrolled viewer, then the existing shared station account. | Each reaches only its authorized case links; role label is correct. No approval, sale-change or arming action is offered. |
| 15–20 min | In a separate browser session, use a real Telegram account that is not enrolled. | Access is denied. After sign-out, direct visits to `/api/systems` and `/setup-guide.pdf` return 401 rather than case data or the PDF. |
| 20–25 min | Open Argus, Sentry, Ranger and Watchtower from their links, then the guide. | Telegram opens the intended usernames; the original PDF is readable. |
| 25–35 min | Open Watchtower command center. Run overview, a system report, checklist, recent activity and review setup evidence. Repeat on the station. | Results have timestamps and stay within account scope. Missing evidence is explicit. Viewers/station see no state-change or approval buttons. Compare an observation with the existing Watchtower bot. |
| 35–40 min | Cancel a Telegram sign-in and retry; sign out and sign back in. | A cancelled popup recovers. Sign-out removes access. A network failure reports that sign-out could not be confirmed and allows retry. |
| 40–45 min | Record any failures and rehearse the short demonstration. | Include device/browser, timestamp, expected vs observed behavior; omit tokens, cookies and personal profile data. |

## What to demonstrate

“This is one staff entry point for the three portable systems. Telegram proves who is signing in, and server checks decide what they can access. Watchtower commands read the real monitoring and readiness records. Administrators can use the existing setup workflow with explicit confirmations; shared staff devices remain read-only. A recorded state is separate from measured recording evidence.”

This release does not start/end sales, arm systems, send notifications, approve agent plans, or create field evidence. It reevaluates the actual field report and uses existing native Watchtower operations. Do not represent passing browser tests, a connected bridge or an open Telegram chat as proof of a recording or delivered alert.

For an administrator, open a command confirmation and cancel it; confirm the selected case is preserved and no state changes. Only test a real operational change on an explicitly designated idle test case. Do not use teardown/transit/unknown, begin setup or deployment on active coverage for a meeting demonstration. The current roster has only one administrator, so the two-distinct-person deployment gate cannot be completed without the existing access-approval process enrolling another eligible approver. Do not change that policy to make the demo pass.

## Results to record

- [ ] Authorized viewer login on the physical iPad.
- [ ] Shared station login and correct existing role.
- [ ] Unauthorized real Telegram account denied.
- [ ] All four intended chat destinations confirmed on the device.
- [ ] Protected PDF readable after sign-in and denied after sign-out.
- [ ] Cancel/retry and sign-out checked on the physical device.
- [ ] Watchtower read commands verified against actual monitoring observations.
- [ ] Station/viewer scope and absence of mutation controls confirmed.
- [ ] Administrator command cancelled with no resulting state change.

Owner acceptance on September 23: real administrator login works; the Argus app link opens the correct bot; on v0.2.4, command buttons appear, System overview returns a timestamped report, and selected-system statistics update as the owner clicks through. The remaining checks above still require the actual staff/device trials; do not infer viewer, station, notification or camera acceptance from the administrator test.

For adding approved staff during the meeting, see [STAFF-ACCESS.md](STAFF-ACCESS.md).
