# Staff acceptance before the meeting

Allow 40–45 minutes after the connected build, runtime secrets and BotFather allowed origin are ready. These checks require real people and the physical staff iPad; automated browser emulation is not a substitute. Stop at a failed access-control check and keep the app unavailable until repaired.

| Time | Check | Pass evidence |
| --- | --- | --- |
| 0–5 min | Open `https://control.bluemoonestatesales.net` on the iPad and phone. Confirm the footer and `/api/health` match the current release. | Clear readable layout, three named cards, no clipped controls, no made-up health. |
| 5–15 min | Sign in using one enrolled viewer, then the existing shared station account. | Each reaches only its authorized case links; role label is correct. No approval, sale-change or arming action is offered. |
| 15–20 min | In a separate browser session, use a real Telegram account that is not enrolled. | Access is denied. After sign-out, direct visits to `/api/systems` and `/setup-guide.pdf` return 401 rather than case data or the PDF. |
| 20–30 min | Open Argus, Sentry, Ranger and Watchtower from their links. Return to the app after each. | Telegram opens the intended bot, with its exact username. A human checks the destination; no message is sent by this app. |
| 30–35 min | Open the setup guide and return to the app. | Original six-step PDF opens and can be read on the actual device. |
| 35–40 min | Cancel a Telegram sign-in and retry; sign out and sign back in. | A cancelled popup recovers. Sign-out removes access. A network failure reports that sign-out could not be confirmed and allows retry. |
| 40–45 min | Record any failures and rehearse the short demonstration. | Include device/browser, timestamp, expected vs observed behavior; omit tokens, cookies and personal profile data. |

## What to demonstrate

“This is one staff entry point for the three portable systems. Telegram proves who is signing in, and a server roster decides what they can access. Each case opens its correct bot chat. Watchtower and the original setup instructions are available here. Status remains visibly unverified until a real backend supplies measured evidence.”

This release does not start/end sales, arm systems, measure recording, deliver notifications, approve plans, or establish current camera health. Its chat links navigate to existing bots; they do not execute bot commands. Do not represent passing browser tests or an open Telegram chat as proof of a recording or delivered alert.

## Results to record

- [ ] Authorized viewer login on the physical iPad.
- [ ] Shared station login and correct existing role.
- [ ] Unauthorized real Telegram account denied.
- [ ] All four intended chat destinations confirmed on the device.
- [ ] Protected PDF readable after sign-in and denied after sign-out.
- [ ] Cancel/retry and sign-out checked on the physical device.

All boxes above remain unverified until Addam or staff performs the check.
