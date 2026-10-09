"""Prepared authenticated reporting through a fixed SSH relay to existing intake.

No listener or network changes are needed. The receiver stays on WT loopback:8792.
Only explicitly approved observation configuration can collect or send. New key
provisioning and forced-command installation are maintenance actions, not automatic.
"""
import argparse
import hashlib
import hmac
import json
from pathlib import Path
import subprocess
import sys
import urllib.request

from .normal_collector import measure
from .normal_evidence import validate
from .recording_evidence import canonical
import time


def lifecycle_module(policy):
    if policy.get('observation_window') and policy.get('maintenance_window'):
        raise ValueError('cannot reuse an observation window for maintenance')
    if policy.get('maintenance_window'):
        from . import maintenance
        return maintenance
    if policy.get('observation_window'):
        from . import observation_window
        return observation_window
    return None


def observe(policy):
    if policy.get("mode") != "observe" or policy.get("policy_status") != "APPROVED":
        return {"disabled": True}
    if Path(policy["disable_file"]).exists():
        return {"disabled": True}
    lifecycle = lifecycle_module(policy)
    windowed = lifecycle is not None
    if windowed:
        lifecycle.preflight_remote(policy)
    payload = measure(Path("/home/bmess-ii/agentdvr"), policy)
    validate(payload, policy, time.time())
    # Match installed receiver's text-key/strip HMAC contract. No existing key
    # is present for Sentry; provisioning is an explicit pending rollout action.
    key = Path(policy["report_secret_file"]).read_text().strip().encode()
    if len(key) < 32:
        raise ValueError("reporting key not provisioned")
    body = canonical(payload).encode()
    envelope = canonical({"payload": payload, "signature": hmac.new(key, body, hashlib.sha256).hexdigest()})
    if Path(policy["disable_file"]).exists():
        return {"disabled": True}
    # Fixed host/account/key/remote command, no SSH agent, no arbitrary command.
    argv = ["ssh", "-T", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", "-o", "StrictHostKeyChecking=yes",
            "-o", "IdentitiesOnly=yes", "-o", "IdentityAgent=none",
            "-i", "/home/bmess-ii/bmes-repair-pilot/ssh/report_ed25519",
            # Watchtower has no ddropkick account. Reuse its supplied non-root
            # account with a NEW forced-command-only key; do not create a user.
            "astro@100.96.25.43", "bmes-sentry-recording-report-v1"]
    if windowed:
        lifecycle.check(policy)
        argv = lifecycle.ssh_argv(policy)
    r = subprocess.run(argv, input=envelope, text=True, capture_output=True, timeout=10)
    if r.returncode or len(r.stdout) > 4096:
        return {"delivered": False}
    value = json.loads(r.stdout)
    result = {"delivered": value.get("accepted") is True, "digest": hashlib.sha256(body).hexdigest()}
    if windowed:
        # Measurement contract only: no signature, keys, paths, names or footage.
        result.update(payload=payload, receipt=value)
    return result


def relay(envelope, policy):
    if policy.get("mode") != "observe" or policy.get("policy_status") != "APPROVED":
        return {"disabled": True}
    if Path(policy["disable_file"]).exists():
        return {"disabled": True}
    lifecycle = lifecycle_module(policy)
    if lifecycle:
        w = lifecycle.check(policy)
        if envelope == {"operation":"preflight", "window_id":w['window_id']}:
            return {"ready":True, "window_id":w['window_id']}
    if not isinstance(envelope, dict) or set(envelope) != {"payload", "signature"}:
        raise ValueError("bad envelope")
    payload = envelope["payload"]
    validate(payload, policy, time.time())
    signature = envelope["signature"]
    import re
    if not isinstance(signature, str) or not re.fullmatch(r"[0-9a-f]{64}", signature):
        raise ValueError("bad signature")
    body = canonical(payload).encode()
    if len(body) > 65536:
        raise ValueError("report too large")
    request = urllib.request.Request("http://127.0.0.1:8792/field/report", data=body, method="POST",
                                     headers={"Content-Type": "application/json", "X-DDK-System": "sentry-ser5", "X-DDK-Signature": signature})
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args):
            return None
    op = urllib.request.build_opener(NoRedirect, urllib.request.ProxyHandler({}))
    if lifecycle:
        lifecycle.check(policy)
    with op.open(request, timeout=5) as response:
        result = json.loads(response.read(4096))
        accepted = response.status == 202 and result.get("ok") is True
        answer = {"accepted": accepted}
        if accepted and lifecycle:
            answer.update(http_status=response.status, **lifecycle.receipt(payload, policy))
        return answer


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('role',choices=['observe','relay']);p.add_argument('--policy',type=Path,required=True)
    a=p.parse_args();policy=json.loads(a.policy.read_bytes())
    if policy.get('mode')!='observe' or policy.get('policy_status')!='APPROVED':
        print('{"disabled":true}');return
    if a.role=='observe':result=observe(policy)
    else:
        raw=sys.stdin.buffer.read(65537)
        if len(raw)>65536:raise ValueError('oversize envelope')
        result=relay(json.loads(raw),policy)
    print(canonical(result))


if __name__=='__main__':
    try:main()
    except Exception:
        print('{"error":"recording_report_unavailable"}');raise SystemExit(1)
