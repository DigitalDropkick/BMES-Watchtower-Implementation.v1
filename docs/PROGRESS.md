# Scoped implementation record

2026-09-23 — scope narrowed to the separate bmes-controls Worker app. Addam confirmed using the existing private, initially empty `DigitalDropkick/BMES-Watchtower-Implementation.v1` repository. No separate competing repository/deployment was created. Local empty baseline was inspected before edits. Source is on main as explicitly requested.

- [x] Read recovery handoff; preserve earlier workspace and recovery bundle.
- [x] Verify Watchtower and Sentry bot identities with read-only getMe.
- [x] Read actual Watchtower roster; preserve admin/station/viewer scope.
- [x] Implement server Telegram OIDC checks, secure sessions and fail-closed authorization.
- [x] Build three large responsive case cards and authenticated original setup guide.
- [x] Keep unverified links and live status unavailable; expose no fake action handlers.
- [x] 12 security/authorization tests passed; original guide hash and Wrangler 4.136.3 dry-run build passed. Dependency audit: zero vulnerabilities after selecting current Wrangler tooling.
- [ ] Push runnable first version and immediately report exact build settings.
- [ ] Continue link verification, browser acceptance and defect review.
- [ ] Record final evidence and outstanding human/configuration gates.

BotFather allowed-origin registration, Worker secrets, actual staff login and physical-device testing remain external gates. Addam owns the Cloudflare Git connection and routes. No manual deployment or webhook change is authorized by this narrowed task.
