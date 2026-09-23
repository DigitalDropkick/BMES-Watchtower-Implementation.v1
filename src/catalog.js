// Public bot identities only. No bot tokens, personal IDs or group invitations.
// Watchtower and Sentry were verified by getMe on their actual hosts, 2026-09-23.
export const LINKS = {
  watchtower: { url: 'https://t.me/DDKWatchtowerBot', label: 'Watchtower', verifiedAt: '2026-09-23T11:59:46Z', verification: 'Telegram getMe on Watchtower' },
  guide: { url: '/setup-guide.pdf', label: 'Setup guide', verification: 'Original six-step PDF supplied by Addam; SHA256 checked at build' }
};

export const SYSTEMS = [
  { id: 'argus', name: 'Argus', number: '01', chat: { url: 'https://t.me/Bluemoonsecuritybot', verifiedAt: '2026-09-23T12:18:28Z', verification: 'Addam confirmed system mapping; exact Telegram public bot profile resolved' } },
  { id: 'sentry', name: 'Sentry', number: '02', chat: { url: 'https://t.me/BMESS_ii_bot', verifiedAt: '2026-09-23T12:00:27Z', verification: 'Telegram getMe using installed Sentry configuration' } },
  { id: 'ranger', name: 'Ranger', number: '03', chat: { url: 'https://t.me/BmessIII_Bot', verifiedAt: '2026-09-23T12:18:28Z', verification: 'Addam confirmed system mapping; exact Telegram public bot profile resolved' } }
];

export function unavailableSystems(user) {
  return SYSTEMS.filter(s => user.systems.includes(s.id)).map(s => ({ ...s,
    status: { state: 'not_verified', label: 'Status not verified', message: 'Live status is not connected to this app. Open the system chat or Watchtower for help.', observedAt: null, source: null },
    recording: 'Not verified', overnight: 'Not verified', site: 'Site not verified',
    controls: { enabled: false, reason: 'Sale checks and overnight controls are not connected to this app yet.' }
  }));
}

export function observedSystems(user, report) {
  const snapshots = report?.data?.systems;
  if (!Array.isArray(snapshots) || snapshots.length !== user.systems.length ||
      new Set(snapshots.map(s => s.id)).size !== snapshots.length || snapshots.some(s => !user.systems.includes(s.id))) {
    throw new Error('Invalid scoped Watchtower overview');
  }
  return unavailableSystems(user).map(system => {
    const snapshot = snapshots.find(s => s.id === system.id);
    if (!['UNKNOWN', 'SETUP', 'DEPLOYED', 'TEARDOWN', 'TRANSIT'].includes(snapshot.state) ||
        typeof snapshot.recording?.verified !== 'boolean') throw new Error('Invalid Watchtower system report');
    return { ...system,
      status: { state: 'recorded', label: `Recorded: ${snapshot.state.toLowerCase()}`, observedAt: report.observedAt, source: 'Watchtower' },
      recording: snapshot.recording.verified ? 'Evidence verified' : 'Not verified',
      recordingObservedAt: snapshot.recording.observedAt || null
    };
  });
}
