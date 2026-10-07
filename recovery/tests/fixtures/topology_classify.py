# Source-derived classification fixture. No database, hosts or live startup.
# Source SHA256: 3adc313b036135f61a11453ec765efba486398e5c1fa75874d96886059585a26
def classify_group(group_name, group, states, operational_state=None):
    policy = group.get('policy', 'informational')
    threshold = int(group.get('outage_threshold', 999))
    counts = {'healthy': 0, 'flaky': 0, 'unreachable': 0, 'unknown': 0}
    for member in states:
        counts[member['state']] += 1
    bad = counts['unreachable']
    flaky = counts['flaky']
    unknown = counts['unknown']
    label = group.get('label', group_name)
    if policy == 'always_on':
        if bad >= threshold:
            return ('group_outage', 'critical', counts, f'{label}: {bad} members are persistently unreachable. This pattern suggests a shared dependency or site-level failure.')
        if bad >= 1:
            return ('member_outage', 'warning', counts, f'{label}: {bad} member(s) are persistently unreachable while the rest of the group remains available.')
        if flaky >= 1:
            return ('transient_degradation', 'info', counts, f'{label}: {flaky} member(s) recently missed a probe but have not met the persistent-failure threshold.')
        if unknown >= 1:
            return ('insufficient_evidence', 'warning', counts, f'{label}: current probe evidence is incomplete for {unknown} member(s).')
        return ('healthy', 'info', counts, f'{label}: all monitored members are healthy.')
    if policy == 'scheduled':
        if bad >= threshold:
            return ('scheduled_group_unreachable', 'info', counts, f'{label}: {bad} systems are unreachable. Automatic outage alerting is intentionally suppressed until the Friday-to-Monday schedule is encoded with exact cutoff times.')
        if bad or flaky:
            return ('scheduled_group_degraded', 'info', counts, f'{label}: partial unreachability observed. Recorded for context; not alert-eligible yet.')
        if unknown >= 1:
            return ('scheduled_insufficient_evidence', 'info', counts, f'{label}: current reachability evidence is stale or unavailable for {unknown} system(s). No outage conclusion is being made.')
        return ('healthy', 'info', counts, f'{label}: all currently probed systems are reachable.')
    if policy == 'deployment_aware':
        op_context = operational_state or {}
        op_systems = op_context.get('systems', {})
        field_systems = op_context.get('field_states', {})
        deployed = 0
        deployed_healthy = 0
        deployed_unreachable = 0
        deployed_flaky = 0
        deployed_unknown = 0
        deployed_field_degraded = []
        deployed_field_visibility = []
        setup = 0
        setup_incomplete = 0
        expected_offline = 0
        state_unknown = 0
        system_results = []
        for member in states:
            name = member['name']
            network_state = member['state']
            op_state = op_systems.get(name, {}).get('state', 'UNKNOWN').upper()
            field_info = field_systems.get(name, {})
            field_state = field_info.get('field_state', 'unknown')
            field_summary = field_info.get('summary')
            effective = 'context'
            if op_state == 'DEPLOYED':
                deployed += 1
                if network_state == 'healthy':
                    deployed_healthy += 1
                    effective = 'deployed_healthy'
                elif network_state == 'unreachable':
                    deployed_unreachable += 1
                    effective = 'deployed_unreachable'
                elif network_state == 'flaky':
                    deployed_flaky += 1
                    effective = 'deployed_flaky'
                else:
                    deployed_unknown += 1
                    effective = 'deployed_unknown'
                if field_state == 'field_degraded':
                    deployed_field_degraded.append(name)
                elif field_state in ('report_stale', 'no_report', 'unknown'):
                    deployed_field_visibility.append(name)
                elif field_state not in ('healthy', 'expected_inactive'):
                    deployed_field_visibility.append(name)
            elif op_state == 'SETUP':
                setup += 1
                if network_state != 'healthy':
                    setup_incomplete += 1
                effective = 'setup'
            elif op_state in ('TEARDOWN', 'TRANSIT'):
                expected_offline += 1
                effective = 'expected_offline'
            else:
                state_unknown += 1
                effective = 'state_unknown'
            system_results.append({'name': name, 'operational_state': op_state, 'network_state': network_state, 'field_state': field_state, 'field_summary': field_summary, 'effective_state': effective})
        if deployed_unreachable >= 2:
            return ('deployment_outage', 'critical', counts, f'{label}: {deployed_unreachable} actively DEPLOYED security systems are persistently unreachable.')
        if deployed_unreachable == 1:
            failed = [row['name'] for row in system_results if row['effective_state'] == 'deployed_unreachable'][0]
            return ('deployment_member_outage', 'warning', counts, f'{label}: {failed} is DEPLOYED and persistently unreachable.')
        if len(deployed_field_degraded) >= 2:
            return ('deployment_application_outage', 'critical', counts, f'{label}: multiple DEPLOYED systems report application or recording degradation: ' + ', '.join(deployed_field_degraded) + '.')
        if len(deployed_field_degraded) == 1:
            failed = deployed_field_degraded[0]
            info = field_systems.get(failed, {})
            detail = info.get('summary')
            return ('deployment_application_degraded', 'warning', counts, f'{label}: {failed} is DEPLOYED and reachable, but field evidence is degraded. ' + (detail or ''))
        if deployed_field_visibility:
            return ('deployment_observability_degraded', 'warning', counts, f'{label}: DEPLOYED system(s) lack current field evidence: ' + ', '.join(deployed_field_visibility) + '.')
        if deployed_unknown >= 1:
            return ('deployment_insufficient_evidence', 'warning', counts, f'{label}: at least one DEPLOYED system lacks current reachability evidence.')
        if deployed_flaky >= 1:
            return ('deployment_transient_degradation', 'info', counts, f'{label}: an actively DEPLOYED system recently missed a probe but has not met the persistent failure threshold.')
        if setup_incomplete >= 1:
            return ('deployment_setup_in_progress', 'info', counts, f'{label}: setup is underway and {setup_incomplete} SETUP system(s) are not yet fully reachable.')
        if state_unknown >= 1:
            return ('deployment_state_needed', 'info', counts, f'{label}: {state_unknown} portable system(s) have UNKNOWN operational state.')
        return ('healthy', 'info', counts, f'{label}: all actively DEPLOYED systems have healthy network and field evidence. {expected_offline} system(s) are in TRANSIT/TEARDOWN and {setup} system(s) are in SETUP.')
    return ('informational', 'info', counts, f'{label}: context-only group; no outage interpretation.')
