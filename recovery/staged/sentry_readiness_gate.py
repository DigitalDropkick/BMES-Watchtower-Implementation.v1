"""App-local bootstrap for fresh Sentry confirmation checks, without a bot restart.

telegram_control launches blue_readiness.py in a fresh subprocess without
PYTHONPATH. The root-owned normal policy pins the reviewed candidate import root.
No other system's readiness acquires this dependency.
"""
import importlib
import json
from pathlib import Path
import re
import sys

POLICY=Path('/etc/ddk-watchtower/blue-field-policy.json')


def missing(conn, system):
    if system != 'sentry-ser5': return []
    try:
        policy=json.loads(POLICY.read_bytes());normal=policy['normal_recording']
        root=normal['runtime_source']
        if not re.fullmatch(r'/opt/ddk-watchtower/repair-candidates/[0-9a-f]{40}',root):
            raise ValueError('unapproved source root')
        sys.path.insert(0,root)
        try:
            hook=importlib.import_module('recovery.staged.sentry_normal_guard')
            if not Path(hook.__file__).resolve().is_relative_to(root):
                raise ValueError('wrong loaded evaluator')
            return hook.readiness_missing(conn,system,policy)
        finally:
            sys.path.remove(root)
    except (ImportError,OSError,ValueError,KeyError,TypeError):
        return ['fresh_recording_policy_unavailable']
