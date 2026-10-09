"""Strict shared-source path for the three already approved Watchtower units."""
import re


def drop_in(unit, candidate):
    if unit not in {'ddk-watchtower.service', 'ddk-watchtower-field-receiver.service',
                    'bmes-controls-bridge.service'}:
        raise ValueError('unapproved service')
    if not re.fullmatch('/opt/ddk-watchtower/repair-candidates/[0-9a-f]{40}', candidate):
        raise ValueError('reviewed candidate root required')
    # Bridge.native loads an app file dynamically, which does not add its parent
    # to sys.path. The bot and receiver already run scripts from that directory.
    path = candidate + (':/opt/ddk-watchtower/app' if unit == 'bmes-controls-bridge.service' else '')
    return '[Service]\nEnvironment="PYTHONPATH=' + path + '"\n'
