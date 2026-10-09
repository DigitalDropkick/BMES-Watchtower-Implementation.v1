"""Pure, retrospective qualification of correlated observation receipts.

No host calls, clock reads, HMAC keys, state writes or live authority. The receiver
authenticates reports; this code checks the retained receipt/payload correlation
and evaluates each report at its original arrival time. Never sort away an error,
drop an intervening negative report, or join across the deliberate expiry pause.
Sampled qualification is not a claim about every frame or physical scene usability.
"""
from .normal_evidence import assess, finite, ts, validate

CAMERAS = (1, 2, 3, 4)
MIN_SEQUENCE_SECONDS = 900  # Proposed: one configured maximum segment duration.


def qualification(rows, policy, window_start, window_deadline):
    """Find exact contiguous positive ranges containing all four natural rollovers.

    Every supplied entry is retained in the audit. Invalid/negative reports reset
    the candidate range. A later range may qualify within the SAME absolute window;
    earlier failures remain visible. Unknown, stale, replayed or late entries cannot
    advance a candidate. Receipt IDs need not be adjacent in a shared database.
    """
    if (not finite(window_start) or not finite(window_deadline)
            or not 0 < window_deadline - window_start <= 1800
            or not 0 < policy['report_fresh_seconds'] <= 180):
        raise ValueError('qualification requires fixed bounded window and freshness')
    gap_limit = policy['report_fresh_seconds']
    audit, edges, runs = [], [], []
    run, previous = None, None
    high_id, high_observed, high_received = 0, float('-inf'), float('-inf')
    seen_media = {c: {} for c in CAMERAS}
    for ordinal, row in enumerate(rows, 1):
        item = {'ordinal': ordinal, 'report_id': None, 'valid_correlation': False,
                'normal_states': {c: 'unknown' for c in CAMERAS},
                'states': {c: 'unknown' for c in CAMERAS}, 'break_reasons': []}
        current = None
        try:
            result = row['result']; receipt = result['receipt']; payload = result['payload']
            item['report_id'] = receipt['report_id']
            number = row['collection_number']
            if type(number) is not int or number < 1:
                raise ValueError('collection ordinal missing')
            observed, received = ts(payload['observed_at']), ts(receipt['received_at'])
            digest = validate(payload, policy, received)
            if (row.get('exit_code') != 0 or row.get('stop_reason') is not None
                    or result.get('delivered') is not True or receipt.get('accepted') is not True
                    or receipt.get('http_status') != 202
                    or receipt.get('observed_at') != payload['observed_at']
                    or digest != result.get('digest') or digest != receipt.get('digest')
                    or type(receipt['report_id']) is not int or receipt['report_id'] <= high_id
                    or observed <= high_observed or received <= high_received
                    or not window_start <= ts(payload['measurement_started_at']) < observed <= received < window_deadline):
                raise ValueError('receipt/window/order mismatch')
            high_id, high_observed, high_received = receipt['report_id'], observed, received
            states = assess(payload, policy, received)
            item['normal_states'] = states.copy()
            samples = {c['id']: c['media_sample'] for c in payload['cameras']}
            for c in payload['cameras']:
                s = samples[c['id']]
                if s:
                    known = seen_media[c['id']].get(s['clip_ref'])
                    if known is not None and known != s['recording_started_at']:
                        raise ValueError('clip identity/timestamp changed')
                    seen_media[c['id']][s['clip_ref']] = s['recording_started_at']
                if states[c['id']] == 'recording' and (
                        ts(c['growth_observed_at']) - ts(c['growth_started_at']) < 30
                        or c['recording_fresh'] is not True
                        or c['latest_recording_started_at'] is None
                        or ts(s['recording_started_at']) < ts(c['latest_recording_started_at'])):
                    states[c['id']] = 'unknown'
                    item['break_reasons'].append('insufficient_growth_or_old_sample_slot_%s' % c['id'])
            current = {'id': receipt['report_id'], 'number': number, 'observed': observed, 'received': received,
                       'start': ts(payload['measurement_started_at']), 'states': states,
                       'samples': samples, 'payload': payload}
            item.update(valid_correlation=True, collection_number=number, states=states, observed_at=payload['observed_at'],
                        received_at=receipt['received_at'], digest=digest,
                        warnings={c: s['warnings'] if s else None for c, s in samples.items()})
        except (ValueError, TypeError, KeyError, OverflowError):
            item['break_reasons'].append('invalid_receipt_report_binding_or_time')
        connected = False
        rollovers = []
        if current and previous:
            connected = (0 < current['observed'] - previous['observed'] <= gap_limit
                         and 0 < current['received'] - previous['received'] <= gap_limit
                         and current['number'] == previous['number'] + 1
                         and current['start'] > previous['observed'])
            if not connected:
                item['break_reasons'].append('gap_or_overlapping_measurement')
            else:
                for c in CAMERAS:
                    if current['states'][c] != 'recording' or previous['states'][c] != 'recording':
                        continue
                    old, new = previous['samples'][c], current['samples'][c]
                    if new['clip_ref'] != old['clip_ref']:
                        if (ts(new['recording_started_at']) <= ts(old['recording_started_at'])
                                or ts(new['recording_started_at']) <= ts(old['checked_at'])):
                            item['break_reasons'].append('nonforward_media_slot_%s' % c)
                            current['states'][c] = item['states'][c] = 'unknown'
                        else:
                            edge = {'camera': c, 'from_report_id': previous['id'],
                                    'to_report_id': current['id'], 'from_clip_ref': old['clip_ref'],
                                    'to_clip_ref': new['clip_ref'],
                                    'previous_sample_checked_at': old['checked_at'],
                                    'recording_started_at': new['recording_started_at']}
                            edges.append(edge); rollovers.append(edge)
        positive = current is not None and all(s == 'recording' for s in current['states'].values())
        if not positive:
            item['break_reasons'].append('not_all_four_recording')
            run = None
        else:
            if run is None or not connected:
                run = {'report_ids': [], 'start_observed_at': item['observed_at'],
                       'end_observed_at': item['observed_at'], 'span_seconds': 0,
                       'rollover_cameras': [], 'rollovers': [], 'qualified': False}
                runs.append(run)
                # Never credit a rollover from outside this candidate range.
                rollovers = []
            run['report_ids'].append(current['id']); run['end_observed_at'] = item['observed_at']
            run['span_seconds'] = current['observed'] - ts(run['start_observed_at'])
            run['rollovers'].extend(rollovers)
            run['rollover_cameras'] = sorted({r['camera'] for r in run['rollovers']})
            run['qualified'] = run['span_seconds'] >= MIN_SEQUENCE_SECONDS and run['rollover_cameras'] == list(CAMERAS)
        audit.append(item); previous = current
    return {'schema_version': 2, 'claim': 'consecutive sampled qualification only',
            'required_span_seconds': MIN_SEQUENCE_SECONDS, 'maximum_report_gap_seconds': gap_limit,
            'correlated_reports_valid': bool(audit) and all(r['valid_correlation'] for r in audit),
            'all_supplied_reports_positive': bool(audit) and all(
                all(s == 'recording' for s in r['states'].values()) and not r['break_reasons'] for r in audit),
            'last_report_normal_states_at_arrival': audit[-1]['normal_states'] if audit else {c: 'unknown' for c in CAMERAS},
            'last_report_qualification_states': audit[-1]['states'] if audit else {c: 'unknown' for c in CAMERAS},
            'consecutive_sampled_qualification': any(r['qualified'] for r in runs),
            'qualifying_ranges': [r for r in runs if r['qualified']],
            'candidate_ranges': runs, 'per_camera_rollover_observations': edges, 'reports': audit}
