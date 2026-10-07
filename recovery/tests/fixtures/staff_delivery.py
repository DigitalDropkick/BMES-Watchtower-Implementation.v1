# Source-derived isolated delivery fixture; no credentials, users, listener or startup.
# Source SHA256: 25d55c521c749489635a7a2f2f6d261596fca322617c89cbeb93fe8dfd711a74
import datetime as dt
GROUP = "blue_moon_portable"

def stamp(value=None):
    return (value or dt.datetime.now(dt.timezone.utc)).replace(
        microsecond=0).isoformat().replace("+00:00", "Z")

def parsed(value):
    value = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if value.tzinfo is None:
        raise ValueError("UTC timestamp required")
    return value

def initialize(conn):
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS blue_alert_recipients (
            user_id TEXT PRIMARY KEY,
            enabled INTEGER NOT NULL DEFAULT 1,
            chat_id TEXT,
            started_at TEXT,
            last_seen_at TEXT,
            blocked INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS blue_alert_deliveries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_id INTEGER NOT NULL,
            user_id TEXT NOT NULL,
            queued_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            attempts INTEGER NOT NULL DEFAULT 0,
            last_attempt_at TEXT,
            next_attempt_at TEXT,
            sent_at TEXT,
            remote_message_id TEXT,
            last_error TEXT,
            UNIQUE(event_id, user_id)
        );
        CREATE INDEX IF NOT EXISTS blue_alert_pending
            ON blue_alert_deliveries(status, next_attempt_at);
    """)
    conn.commit()

def deliver(conn, token, primary_chat_id, should_queue, formatter, sender=None):
    """Additive staff route. The original owner outbox remains authoritative."""
    sender = sender or send
    initialize(conn)
    current = conn.execute(
        "SELECT * FROM topology_group_current WHERE group_name=?", (GROUP,)).fetchone()
    event = conn.execute("""
        SELECT * FROM topology_group_events WHERE group_name=? ORDER BY id DESC LIMIT 1
    """, (GROUP,)).fetchone()
    now = dt.datetime.now(dt.timezone.utc)
    if not current or not event or current["state"] != event["new_state"]:
        return
    try:
        age = (now - parsed(current["last_evaluated_at"])).total_seconds()
    except (ValueError, TypeError, AttributeError):
        return
    if not 0 <= age <= 300:
        return  # Do not replay old evidence as a current incident.
    eid = event["id"]
    recovery = event["new_state"] == "healthy"
    eligible = should_queue(current, event) if not recovery else True
    with conn:
        conn.execute("""
            UPDATE blue_alert_deliveries SET status='superseded'
            WHERE status='pending' AND event_id<>?
        """, (eid,))
        if eligible:
            for recipient in conn.execute("""
                SELECT r.* FROM blue_alert_recipients r
                JOIN blue_telegram_users u ON u.user_id=r.user_id
                WHERE r.enabled=1 AND u.enabled=1 AND r.chat_id IS NOT NULL
                  AND r.chat_id=r.user_id AND r.chat_id<>?
                  AND u.role IN ('viewer','station','confirmer','admin')
            """, (str(primary_chat_id),)).fetchall():
                if recovery:
                    prior = conn.execute("""
                        SELECT 1 FROM blue_alert_deliveries d
                        JOIN topology_group_events e ON e.id=d.event_id
                        WHERE d.user_id=? AND d.sent_at IS NOT NULL
                          AND e.group_name=? AND e.new_state<>'healthy' AND e.id<?
                          AND e.id>COALESCE((SELECT MAX(id) FROM topology_group_events
                              WHERE group_name=? AND new_state='healthy' AND id<?),0)
                        LIMIT 1
                    """, (recipient["user_id"], GROUP, eid, GROUP, eid)).fetchone()
                    if not prior:
                        continue
                conn.execute("""
                    INSERT OR IGNORE INTO blue_alert_deliveries(event_id,user_id,queued_at)
                    VALUES (?,?,?)
                """, (eid, recipient["user_id"], stamp(now)))
    if not eligible:
        return
    rows = conn.execute("""
        SELECT d.*,r.chat_id FROM blue_alert_deliveries d
        JOIN blue_alert_recipients r ON r.user_id=d.user_id
        JOIN blue_telegram_users u ON u.user_id=d.user_id
        WHERE d.event_id=? AND d.status='pending' AND r.enabled=1 AND r.blocked=0
          AND u.enabled=1 AND r.chat_id=r.user_id AND r.chat_id<>?
          AND u.role IN ('viewer','station','confirmer','admin')
          AND (d.next_attempt_at IS NULL OR d.next_attempt_at<=?)
        ORDER BY d.id LIMIT 4
    """, (eid, str(primary_chat_id), stamp(now))).fetchall()
    if recovery:
        message = ("BLUE MOON: REPORTED INCIDENT CLEARED\n\n" + event["summary"]
                   + "\n\nThis is a monitoring recovery, not a new setup or recording approval.")
    else:
        message = (formatter(event) + "\n\nAction: contact Addam and the person onsite. "
                   "Check case power, router internet and the local recorder. "
                   "Connectivity loss alone does not prove recording stopped. "
                   "An alert receipt does not clear the fault.")
    message = (f"Event {eid} | {event['observed_at']}\n" + message)[:4000]
    for row in rows:
        attempt = dt.datetime.now(dt.timezone.utc)
        # A short database lease prevents simultaneous runs sending this row together.
        with conn:
            claimed = conn.execute("""
                UPDATE blue_alert_deliveries SET attempts=attempts+1,
                    last_attempt_at=?,next_attempt_at=?
                WHERE id=? AND status='pending'
                  AND (next_attempt_at IS NULL OR next_attempt_at<=?)
            """, (stamp(attempt), stamp(attempt + dt.timedelta(seconds=90)),
                  row["id"], stamp(attempt))).rowcount
        if not claimed:
            continue
        try:
            remote_id = sender(token, row["chat_id"], message)
        except Exception as exc:
            delay = min(3600, 120 * (2 ** min(row["attempts"], 5)))
            if isinstance(exc, DeliveryError) and exc.retry_after is not None:
                delay = max(delay, exc.retry_after)
            error = str(exc) if isinstance(exc, DeliveryError) else type(exc).__name__
            with conn:
                conn.execute("""
                    UPDATE blue_alert_deliveries SET last_error=?,next_attempt_at=?
                    WHERE id=?
                """, (error[:120], stamp(attempt + dt.timedelta(seconds=delay)), row["id"]))
                if isinstance(exc, DeliveryError) and exc.blocked:
                    conn.execute("UPDATE blue_alert_recipients SET blocked=1 WHERE user_id=?",
                                 (row["user_id"],))
        else:
            with conn:
                conn.execute("""
                    UPDATE blue_alert_deliveries SET status='sent',sent_at=?,
                        remote_message_id=?,last_error=NULL,next_attempt_at=NULL
                    WHERE id=?
                """, (stamp(), str(remote_id), row["id"]))
