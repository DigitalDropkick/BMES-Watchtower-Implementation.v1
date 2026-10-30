#!/usr/bin/env python3
"""Host-bound durable diagnostic relay. No repairs or notification transports."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import time

if __package__:
    from .bounded_process import lines
    from .diagnostic_contract import canonical, prompt, validate_job, validate_receipt, validate_result
else:
    from bounded_process import lines
    from diagnostic_contract import canonical, prompt, validate_job, validate_receipt, validate_result

RELEASE_DISABLED = Path(__file__).resolve().parents[1] / "DISABLED"


def checked_binding(config, checker=None):
    from recovery.diagnostic_binding import check_file, SESSION, AGENT
    from recovery.diagnostic_hosts import host_profile
    host = host_profile(config['system'])
    if (config.get('adapter_contract') != 'openclaw-2026.10.1-bmes-v1'
            or config.get('agent_id') != AGENT or config.get('session_key') != SESSION
            or config.get('one_shot') is not True):
        raise ValueError('unbound diagnostic')
    if config['system'] == 'argus-ser5' and (
            config.get('package_root') != host['package_root']
            or config.get('gateway_config') != host['gateway_config']
            or config.get('controlled_pilot') or config.get('owner_maintenance')):
        raise ValueError('wrong diagnostic host or maintenance scope')
    verified = (checker or check_file)(config['binding_file'], config['binding_sha256'])
    if (verified.get('valid') is not True or verified['session_id'] != config['session_id']
            or verified['binding_sha256'] != config['binding_sha256']
            or verified.get('system', 'sentry-ser5') != config['system']):
        raise ValueError('diagnostic binding differs')
    return verified


def execute(job, config, state, emit, transport=lines, clock=time.time, binding_check=None):
    state = Path(state)
    disabled = lambda: config.get("mode") != "pilot" or RELEASE_DISABLED.exists() or (state / "DISABLED").exists()
    if disabled():
        return "disabled"
    if (config.get("approval") is not True or config.get("system") not in {"sentry-ser5", "argus-ser5"} or config.get("tool_free_session_approved") is not True
            or config.get("package_version") not in {"2026.9.3", "2026.10.1"}):
        return "blocked"
    bound = config.get('package_version') == '2026.10.1'
    if config['system'] == 'argus-ser5' and not bound:
        return 'blocked'  # The historical Sentry adapter never gains another host.
    if bound:
        try:
            checked_binding(config, binding_check)
        except (KeyError, TypeError, ValueError, AttributeError, OSError, sqlite3.Error):
            return 'blocked'  # Before creating/reserving a ledger or contacting Gateway.
    try:
        validate_job(job, config, clock())
        if config.get('controlled_pilot'):
            from recovery.pilot_safety import action_allowed
            if config.get('one_shot') is not True or not action_allowed(config, job, clock()):
                return 'blocked'
        digest = hashlib.sha256(canonical(job).encode()).hexdigest()
        state.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd = os.open(state / "diagnostics.sqlite3", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        os.close(fd)
        db = sqlite3.connect(state / "diagnostics.sqlite3", timeout=2, isolation_level=None)
        try:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, digest TEXT, accepted TEXT, result TEXT, outcome TEXT)")
            db.execute("BEGIN IMMEDIATE")
            prior = db.execute("SELECT digest,accepted,result,outcome FROM runs WHERE id=?", (job["id"],)).fetchone()
            if prior:
                db.rollback()
                if prior[0] != digest:
                    return "unknown"
                for saved in prior[1:3]:
                    if saved:
                        emit(json.loads(saved))
                return prior[3]
            # The connection pilot has one durable invocation budget, including
            # a completed prior run. New identifiers cannot replenish that budget.
            if (job["kind"] == "connection_test" or config.get("one_shot") is True) and db.execute("SELECT 1 FROM runs").fetchone():
                db.rollback()
                return "blocked"
            # Uncertain earlier runs fence this session until an operator audits it.
            if db.execute("SELECT 1 FROM runs WHERE outcome='unknown'").fetchone():
                db.rollback()
                return "blocked"
            db.execute("INSERT INTO runs VALUES (?,?,NULL,NULL,'unknown')", (job["id"], digest))
            db.commit()  # Never redispatch after an ambiguous process/SSH failure.
            accepted, result = None, None

            def receive(raw):
                nonlocal accepted, result
                if disabled() or clock() >= min(job["expires"], job["deadline"]):
                    raise ValueError("fenced")
                if config.get('owner_maintenance'):
                    from recovery.owner_maintenance import require_config
                    require_config(config, clock())
                item = json.loads(raw)
                if item.get("type") == "accepted":
                    if accepted is not None or result is not None:
                        raise ValueError("duplicate acceptance")
                    validate_receipt(job, item)
                    accepted = item
                    db.execute("UPDATE runs SET accepted=? WHERE id=?", (canonical(item), job["id"]))
                elif item.get("type") == "result" and set(item) == {"type", "result"}:
                    if accepted is None or result is not None:
                        raise ValueError("invalid sequence")
                    validate_result(job, item["result"])
                    result = item
                    db.execute("UPDATE runs SET result=? WHERE id=?", (canonical(item), job["id"]))
                else:
                    raise ValueError("unrecognized record")
                emit(item)

            if disabled():
                return "unknown"
            envelope = {"job": job, "config": {key: config[key] for key in
                        ("mode", "approval", "tool_free_session_approved", "package_root", "package_version",
                         "agent_id", "gateway_config", "session_id", "system")}, "prompt": prompt(job)}
            if bound:
                envelope['config'].update(binding_file=config['binding_file'], binding_sha256=config['binding_sha256'])
            if config.get('controlled_pilot') and not action_allowed(config, job, clock()):
                return 'unknown'  # Retain the consumed reservation; no model call.
            adapter = 'openclaw_bound_gateway.mjs' if bound else 'openclaw_gateway.mjs'
            code = transport(["/usr/bin/node", str(Path(__file__).with_name(adapter))],
                             canonical(envelope), min(job["expires"], job["deadline"]) - clock(), receive)
            outcome = "success" if code == 0 and accepted and result else "unknown"
            db.execute("UPDATE runs SET outcome=? WHERE id=?", (outcome, job["id"]))
            return outcome
        finally:
            db.close()
    except (KeyError, TypeError, ValueError, OSError, sqlite3.Error, TimeoutError):
        return "unknown"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--state", required=True)
    args = parser.parse_args()
    try:
        config = json.loads(Path(args.config).read_text())
        # Disabled entrypoint does not even wait on stdin.
        if config.get("mode") != "pilot" or RELEASE_DISABLED.exists() or (Path(args.state) / "DISABLED").exists():
            print(canonical({"type": "handshake", "protocol": "bmes-diagnostic-v1", "disabled": True}), flush=True)
            return 0
        raw = sys.stdin.buffer.read(4097)
        if len(raw) > 4096:
            return 1
        job = json.loads(raw)
        if job == {"type": "handshake", "protocol": "bmes-diagnostic-v1"}:
            if config.get('system') == 'argus-ser5' and config.get('package_version') != '2026.10.1':
                raise ValueError('unsupported diagnostic host runtime')
            if config.get('package_version') == '2026.10.1':
                checked_binding(config)
            print(canonical({"type": "handshake", "protocol": "bmes-diagnostic-v1", "disabled": False}), flush=True)
            return 0
        outcome = execute(job, config, args.state, lambda item: print(canonical(item), flush=True))
        return 0 if outcome == "success" else 1
    except Exception:
        return 1  # No private errors, config, SDK text or model prose on stdout.


if __name__ == "__main__":
    sys.exit(main())
