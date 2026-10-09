# BMES observation and recovery demonstration

This is an isolated runnable demonstration using the actual production receiver
method, normal evaluator/guard, durable incident controller, fixed-action worker,
receipt validation, independent verifier and notification outbox. **All measurements
are synthetic. Model replies, recorder API calls and deliveries are local substitutes.**
No real recording, recovery or live integration is proven by this demo.

## Launch on the Acer

```sh
cd /home/astro/Projects/bmes-observation-demo-20261008
python3 -B -m recovery.demo
```

The default takes a few seconds. It explicitly advances a simulated clock by 181s.
To prove expiry against actual elapsed time instead, run:

```sh
python3 -B -m recovery.demo --realtime
```

That takes about three minutes. It really stops synthetic reporting for 181 seconds,
then runs the guard and submits a fresh signed report. No production timestamp is
changed. Every run creates a new private directory and separate SQLite databases,
leaves prior runs intact, and closes its temporary loopback listener when finished.

Open the newest saved viewer:

```sh
demo_run=$(cat .local/observation-demo/LATEST)
xdg-open "$PWD/.local/observation-demo/$demo_run/index.html"
```

The viewer works offline, including when copied to the Desktop export. It makes no
network requests and provides no production controls. It displays saved evaluated
results, not a live feed. `RESULT.json` beside it holds the evidence and source hashes;
`OBSERVATION.json` is saved immediately after the first milestone even if a later
recovery scenario fails. CLI assertions must all pass before COMPLETE/LATEST is set.

Runtime requirements: existing Python 3.12+ and GNU `patch`, no new Python packages,
no credentials, no browser server, no paid service. Optional UI regression uses the
repository's existing Playwright package and installed Google Chrome. The user-facing
demo itself only needs a normal browser to open the saved HTML.

## Short walkthrough

1. Select **No report yet**: all four recording rows are PENDING.
2. Select **Invalid reports rejected**: bad HMAC, future observation and missing
   inventory are rejected before any accepted row is created.
3. Select **Fresh evidence**: real loopback HTTP 202, matching full-payload digest,
   retained subsecond timestamps, four technical PASS values.
4. Select **Reports paused; evidence expired**: same retained report, age >180s,
   all four recording rows return to PENDING. No timestamps or database rows are
   edited to force this transition.
5. Select **Fresh reports resume**: a newer signed report restores the four PASS
   values. The six human checks and zero confirmations remain unchanged throughout.
6. Inspect **Camera 4 measurement unavailable**, **Camera 1 stopped** and **New bytes
   with old video**: unknown stays PENDING, a genuine synthetic stopped measurement
   becomes FAIL, and stale optional playback cannot hide a valid negative report.
7. Review the recovery table: actual detection → diagnosis contract → durable worker
   allowance/receipt → independent post-action proof → local notification preview.
   Other cases demonstrate false-success rejection, deadline escalation without a
   responsive model, unknown remote outcome with no retry, cancellation, bounded
   failed delivery and durable state after reopening the controller.

The source-derived receiver method is checked against the normalized AST hash of
the installed Watchtower method. Its local database/auth/policy/listener and optional
logical clock are deliberately isolated. The normal guard calculation runs directly;
its returned guard state is retained in a demo-only table rather than invoking the
whole production monitoring sweep. Human readiness fixtures are synthetic.

The recovery scenarios set DEPLOYED **only in their disposable synthetic database**
to exercise the existing production gate. No real operational state or human approval
is modified. Worker mode `pilot` is confined to a disposable test config and uses an
injected Python fake recorder API; no action transport is constructed. The model is a
fixed schema-valid fixture. The local notification sink writes message previews to
`notification-preview.jsonl` and never constructs a Telegram request.

## Stop and clean up

A normal completed demo leaves **no running process or listener**. Stop a foreground
run with **Ctrl-C**. If you intentionally launch in the background, retain its PID:

```sh
python3 -B -m recovery.demo --realtime > /tmp/bmes-local-demo.log 2>&1 &
bmes_demo_pid=$!
# Stop only this process if required; do not use pkill or any production stop command.
kill -TERM "$bmes_demo_pid"
wait "$bmes_demo_pid"
```

The SIGTERM handler unwinds the listener and leaves an INCOMPLETE result. Do not use
an old saved PID after the process has exited. Demo-only synthetic auth material is
removed on a normal or handled interrupted exit. Hard-killed runs may retain the
public synthetic fixture key; it has no external authority.

After retaining the results you want, remove one inactive demo directory:

```sh
python3 -B -m recovery.demo.cleanup --run "$PWD/.local/observation-demo/REPLACE_WITH_RUN_ID"
```

Cleanup validates the exact dedicated path, ownership marker and inactive run lock,
and refuses symlinks or paths outside the demo directory. It never stops a service,
revokes a real credential or removes production data. Do not delete the entire
`.local` tree; it includes unrelated retained audit artifacts.

## Retained portable source

The Desktop export also includes `BMES-DEMO-SOURCE.tar.gz`. Extract it into a new
user-owned directory, enter that directory and run `python3 -B -m recovery.demo`.
It needs Python 3.12+ and GNU `patch`, but no Git repository, service installation,
Python dependency download, credential or network connection. The included
`DEMO-SOURCE.json` checks every exported source hash before running. The separate
production-candidate archive contains disabled deployment material; it is not the
demo archive and must not be substituted into an existing production root.
