#!/usr/bin/env python3

import argparse
import datetime
import os
import sqlite3
import sys
import uuid

DB_PATH = os.environ.get(
    "WATCHTOWER_DB",
    "/opt/ddk-watchtower/data/watchtower.db"
)

SYSTEMS = (
    "argus-ser5",
    "ranger-ser5",
    "sentry-ser5",
)

REQUIRED_CHECKS = (
    "hardware_complete",
    "camera_1_live",
    "camera_2_live",
    "camera_3_live",
    "camera_4_live",
    "recording_1_growing",
    "recording_2_growing",
    "recording_3_growing",
    "recording_4_growing",
    "telegram_ready",
)

VALID_CHECK_STATUS = {
    "PASS",
    "FAIL",
    "PENDING",
}

NON_DEPLOYED_STATES = {
    "TEARDOWN",
    "TRANSIT",
    "UNKNOWN",
}

MAX_PROBE_AGE_SECONDS = 8 * 60


def utcnow():
    return (
        datetime.datetime.now(datetime.timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def parse_ts(value):
    if not value:
        return None

    return datetime.datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )


def connect():
    conn = sqlite3.connect(
        DB_PATH,
        timeout=30,
    )

    conn.row_factory = sqlite3.Row

    conn.execute(
        "PRAGMA busy_timeout=30000"
    )

    conn.execute(
        "PRAGMA journal_mode=WAL"
    )

    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS operational_state (
            scope TEXT PRIMARY KEY,
            state TEXT NOT NULL,
            changed_at TEXT NOT NULL,
            changed_by TEXT,
            note TEXT
        );

        CREATE TABLE IF NOT EXISTS operational_state_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            scope TEXT NOT NULL,
            old_state TEXT,
            new_state TEXT NOT NULL,
            changed_at TEXT NOT NULL,
            changed_by TEXT,
            note TEXT
        );

        CREATE TABLE IF NOT EXISTS blue_setup_cycles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cycle_id TEXT NOT NULL UNIQUE,
            system_name TEXT NOT NULL,
            started_at TEXT NOT NULL,
            started_by TEXT,
            completed_at TEXT,
            note TEXT
        );

        CREATE INDEX IF NOT EXISTS idx_blue_cycles_system
            ON blue_setup_cycles(system_name, id);

        CREATE TABLE IF NOT EXISTS blue_readiness_checks (
            cycle_id TEXT NOT NULL,
            system_name TEXT NOT NULL,
            check_key TEXT NOT NULL,
            status TEXT NOT NULL,
            source TEXT,
            updated_at TEXT NOT NULL,
            updated_by TEXT,
            note TEXT,

            PRIMARY KEY (
                cycle_id,
                system_name,
                check_key
            )
        );

        CREATE TABLE IF NOT EXISTS blue_confirmations (
            cycle_id TEXT NOT NULL,
            system_name TEXT NOT NULL,
            confirmer_id TEXT NOT NULL,
            confirmer_name TEXT,
            confirmed_at TEXT NOT NULL,

            PRIMARY KEY (
                cycle_id,
                system_name,
                confirmer_id
            )
        );
        """
    )

    return conn


def validate_system(system):
    if system not in SYSTEMS:
        raise RuntimeError(
            "System must be one of: "
            + ", ".join(SYSTEMS)
        )


def scope_for(system):
    return f"blue_moon:{system}"


def legacy_state(conn):
    row = conn.execute(
        """
        SELECT state
        FROM operational_state
        WHERE scope='blue_moon_portable'
        """
    ).fetchone()

    return (
        row["state"]
        if row
        else "UNKNOWN"
    )


def ensure_system_states(conn):
    inherited = legacy_state(conn)

    if inherited not in {
        "DEPLOYED",
        "SETUP",
        "TEARDOWN",
        "TRANSIT",
        "UNKNOWN",
    }:
        inherited = "UNKNOWN"

    now = utcnow()

    for system in SYSTEMS:
        scope = scope_for(system)

        exists = conn.execute(
            """
            SELECT 1
            FROM operational_state
            WHERE scope=?
            """,
            (scope,),
        ).fetchone()

        if exists:
            continue

        conn.execute(
            """
            INSERT INTO operational_state (
                scope,
                state,
                changed_at,
                changed_by,
                note
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                scope,
                inherited,
                now,
                "migration",
                "Inherited initial state from legacy blue_moon_portable state",
            ),
        )

        conn.execute(
            """
            INSERT INTO operational_state_history (
                scope,
                old_state,
                new_state,
                changed_at,
                changed_by,
                note
            )
            VALUES (?, NULL, ?, ?, ?, ?)
            """,
            (
                scope,
                inherited,
                now,
                "migration",
                "Per-system Blue Moon state initialized",
            ),
        )

    conn.commit()


def set_operational_state(
    conn,
    system,
    state,
    actor,
    note=None,
):
    scope = scope_for(system)

    old = conn.execute(
        """
        SELECT state
        FROM operational_state
        WHERE scope=?
        """,
        (scope,),
    ).fetchone()

    old_state = (
        old["state"]
        if old
        else None
    )

    now = utcnow()

    conn.execute(
        """
        INSERT INTO operational_state (
            scope,
            state,
            changed_at,
            changed_by,
            note
        )
        VALUES (?, ?, ?, ?, ?)

        ON CONFLICT(scope) DO UPDATE SET
            state=excluded.state,
            changed_at=excluded.changed_at,
            changed_by=excluded.changed_by,
            note=excluded.note
        """,
        (
            scope,
            state,
            now,
            actor,
            note,
        ),
    )

    conn.execute(
        """
        INSERT INTO operational_state_history (
            scope,
            old_state,
            new_state,
            changed_at,
            changed_by,
            note
        )
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            scope,
            old_state,
            state,
            now,
            actor,
            note,
        ),
    )

    conn.commit()


def active_cycle(conn, system):
    return conn.execute(
        """
        SELECT *
        FROM blue_setup_cycles
        WHERE system_name=?
          AND completed_at IS NULL
        ORDER BY id DESC
        LIMIT 1
        """,
        (system,),
    ).fetchone()


def latest_cycle(conn, system):
    return conn.execute(
        """
        SELECT *
        FROM blue_setup_cycles
        WHERE system_name=?
        ORDER BY id DESC
        LIMIT 1
        """,
        (system,),
    ).fetchone()


def host_reachability(conn, system):
    rows = conn.execute(
        """
        SELECT
            observed_at,
            success,
            latency_ms,
            detail
        FROM probe_runs
        WHERE target_type='tailscale_tsmp'
          AND target_name=?
        ORDER BY id DESC
        LIMIT 3
        """,
        (system,),
    ).fetchall()

    if not rows:
        return {
            "ok": False,
            "state": "UNKNOWN",
            "reason": "no probe history",
        }

    latest = rows[0]

    observed = parse_ts(
        latest["observed_at"]
    )

    if not observed:
        return {
            "ok": False,
            "state": "UNKNOWN",
            "reason": "invalid timestamp",
        }

    now = datetime.datetime.now(
        datetime.timezone.utc
    )

    age = int(
        (now - observed).total_seconds()
    )

    failures = sum(
        1
        for row in rows
        if row["success"] == 0
    )

    if age > MAX_PROBE_AGE_SECONDS:
        return {
            "ok": False,
            "state": "UNKNOWN",
            "reason": f"probe is {age}s old",
        }

    if latest["success"] == 1:
        return {
            "ok": True,
            "state": "REACHABLE",
            "age_seconds": age,
            "latency_ms":
                latest["latency_ms"],
            "failures_last_3":
                failures,
        }

    return {
        "ok": False,
        "state": "UNREACHABLE",
        "age_seconds": age,
        "failures_last_3":
            failures,
        "detail":
            latest["detail"],
    }


def begin_setup(
    conn,
    system,
    actor,
    note,
):
    validate_system(system)

    old = active_cycle(
        conn,
        system,
    )

    if old:
        raise RuntimeError(
            f"{system} already has active setup cycle "
            f"{old['cycle_id']}"
        )

    cycle_id = str(
        uuid.uuid4()
    )

    now = utcnow()

    conn.execute(
        """
        INSERT INTO blue_setup_cycles (
            cycle_id,
            system_name,
            started_at,
            started_by,
            note
        )
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            cycle_id,
            system,
            now,
            actor,
            note,
        ),
    )

    for check in REQUIRED_CHECKS:
        conn.execute(
            """
            INSERT INTO blue_readiness_checks (
                cycle_id,
                system_name,
                check_key,
                status,
                source,
                updated_at,
                updated_by,
                note
            )
            VALUES (?, ?, ?, 'PENDING', ?, ?, ?, NULL)
            """,
            (
                cycle_id,
                system,
                check,
                "setup",
                now,
                actor,
            ),
        )

    conn.commit()

    set_operational_state(
        conn,
        system,
        "SETUP",
        actor,
        note or "Setup cycle started",
    )

    print(
        f"{system}: setup started"
    )

    print(
        f"cycle_id={cycle_id}"
    )


def set_check(
    conn,
    system,
    check,
    status,
    actor,
    note,
):
    validate_system(system)

    if check not in REQUIRED_CHECKS:
        raise RuntimeError(
            "Unknown check. Valid checks:\n  "
            + "\n  ".join(REQUIRED_CHECKS)
        )

    status = status.upper()

    if status not in VALID_CHECK_STATUS:
        raise RuntimeError(
            "Status must be PASS, FAIL, or PENDING"
        )

    cycle = active_cycle(
        conn,
        system,
    )

    if not cycle:
        raise RuntimeError(
            f"{system} has no active setup cycle"
        )

    conn.execute(
        """
        UPDATE blue_readiness_checks
        SET
            status=?,
            source='manual',
            updated_at=?,
            updated_by=?,
            note=?
        WHERE cycle_id=?
          AND system_name=?
          AND check_key=?
        """,
        (
            status,
            utcnow(),
            actor,
            note,
            cycle["cycle_id"],
            system,
            check,
        ),
    )

    if status != "PASS":
        conn.execute(
            """
            DELETE FROM blue_confirmations
            WHERE cycle_id=?
              AND system_name=?
            """,
            (
                cycle["cycle_id"],
                system,
            ),
        )

    conn.commit()

    print(
        f"{system}: {check} -> {status}"
    )


def technical_gate(
    conn,
    system,
):
    cycle = active_cycle(
        conn,
        system,
    )

    missing = []

    if not cycle:
        return False, [
            "no active setup cycle"
        ]

    host = host_reachability(
        conn,
        system,
    )

    if not host["ok"]:
        missing.append(
            "host not reachable"
        )

    rows = conn.execute(
        """
        SELECT
            check_key,
            status
        FROM blue_readiness_checks
        WHERE cycle_id=?
          AND system_name=?
        """,
        (
            cycle["cycle_id"],
            system,
        ),
    ).fetchall()

    check_map = {
        row["check_key"]:
            row["status"]
        for row in rows
    }

    for key in REQUIRED_CHECKS:
        if check_map.get(key) != "PASS":
            missing.append(
                f"{key}="
                f"{check_map.get(key, 'MISSING')}"
            )

    return (
        len(missing) == 0,
        missing,
    )


def confirm(
    conn,
    system,
    confirmer_id,
    confirmer_name,
):
    validate_system(system)

    cycle = active_cycle(
        conn,
        system,
    )

    if not cycle:
        raise RuntimeError(
            f"{system} has no active setup cycle"
        )

    technical_ok, missing = (
        technical_gate(
            conn,
            system,
        )
    )

    if not technical_ok:
        raise RuntimeError(
            "Confirmation blocked. "
            "Technical readiness is not green: "
            + "; ".join(missing)
        )

    conn.execute(
        """
        INSERT OR REPLACE INTO blue_confirmations (
            cycle_id,
            system_name,
            confirmer_id,
            confirmer_name,
            confirmed_at
        )
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            cycle["cycle_id"],
            system,
            confirmer_id,
            confirmer_name,
            utcnow(),
        ),
    )

    conn.commit()

    total = conn.execute(
        """
        SELECT COUNT(*)
        FROM blue_confirmations
        WHERE cycle_id=?
          AND system_name=?
        """,
        (
            cycle["cycle_id"],
            system,
        ),
    ).fetchone()[0]

    print(
        f"{system}: confirmation recorded for "
        f"{confirmer_name or confirmer_id} "
        f"({total}/2)"
    )


def readiness(conn, system):
    validate_system(system)

    cycle = active_cycle(
        conn,
        system,
    )

    if not cycle:
        cycle = latest_cycle(
            conn,
            system,
        )

    host = host_reachability(
        conn,
        system,
    )

    result = {
        "system": system,
        "host": host,
        "cycle": cycle,
        "checks": [],
        "confirmations": [],
        "ready": False,
        "missing": [],
    }

    if not cycle:
        result["missing"].append(
            "no setup cycle"
        )
        return result

    checks = conn.execute(
        """
        SELECT *
        FROM blue_readiness_checks
        WHERE cycle_id=?
          AND system_name=?
        ORDER BY check_key
        """,
        (
            cycle["cycle_id"],
            system,
        ),
    ).fetchall()

    confirmations = conn.execute(
        """
        SELECT *
        FROM blue_confirmations
        WHERE cycle_id=?
          AND system_name=?
        ORDER BY confirmed_at
        """,
        (
            cycle["cycle_id"],
            system,
        ),
    ).fetchall()

    result["checks"] = checks
    result["confirmations"] = confirmations

    if not host["ok"]:
        result["missing"].append(
            "host not reachable"
        )

    check_map = {
        row["check_key"]:
            row["status"]
        for row in checks
    }

    for key in REQUIRED_CHECKS:
        if check_map.get(key) != "PASS":
            result["missing"].append(
                f"{key}="
                f"{check_map.get(key, 'MISSING')}"
            )

    if len(confirmations) < 2:
        result["missing"].append(
            f"human confirmations="
            f"{len(confirmations)}/2"
        )

    result["ready"] = (
        len(result["missing"]) == 0
    )

    return result


def print_status(
    conn,
    system,
):
    validate_system(system)

    ensure_system_states(conn)

    scope = scope_for(system)

    op = conn.execute(
        """
        SELECT *
        FROM operational_state
        WHERE scope=?
        """,
        (scope,),
    ).fetchone()

    result = readiness(
        conn,
        system,
    )

    print()
    print(
        f"=== {system} ==="
    )

    print(
        f"Operational state: "
        f"{op['state']}"
    )

    host = result["host"]

    print(
        f"Host: "
        f"{host['state']}"
    )

    cycle = result["cycle"]

    if not cycle:
        print(
            "Setup cycle: none"
        )
        return

    print(
        f"Setup cycle: "
        f"{cycle['cycle_id']}"
    )

    print()
    print("Checks:")

    for row in result["checks"]:
        print(
            f"  {row['status']:7} "
            f"{row['check_key']}"
        )

    print()
    print(
        "Confirmations: "
        f"{len(result['confirmations'])}/2"
    )

    for row in result["confirmations"]:
        print(
            f"  {row['confirmer_name'] or row['confirmer_id']}"
        )

    print()

    if result["ready"]:
        print(
            "READINESS: GREEN ✅"
        )

    else:
        print(
            "READINESS: NOT GREEN ❌"
        )

        for item in result["missing"]:
            print(
                f"  - {item}"
            )


def deploy(
    conn,
    system,
    actor,
    note,
):
    result = readiness(
        conn,
        system,
    )

    if not result["ready"]:
        print_status(
            conn,
            system,
        )

        raise RuntimeError(
            "Deployment blocked: readiness gate is not green"
        )

    cycle = active_cycle(
        conn,
        system,
    )

    now = utcnow()

    conn.execute(
        """
        UPDATE blue_setup_cycles
        SET completed_at=?
        WHERE cycle_id=?
        """,
        (
            now,
            cycle["cycle_id"],
        ),
    )

    conn.commit()

    set_operational_state(
        conn,
        system,
        "DEPLOYED",
        actor,
        note or "Readiness gate passed",
    )

    print(
        f"{system}: DEPLOYED ✅"
    )


def set_non_deployed_state(
    conn,
    system,
    state,
    actor,
    note,
):
    validate_system(system)

    state = state.upper()

    if state not in NON_DEPLOYED_STATES:
        raise RuntimeError(
            "Use begin for SETUP and deploy for DEPLOYED. "
            "Direct state accepts TEARDOWN, TRANSIT, or UNKNOWN."
        )

    cycle = active_cycle(
        conn,
        system,
    )

    if cycle:
        conn.execute(
            """
            UPDATE blue_setup_cycles
            SET
                completed_at=?,
                note=CASE
                    WHEN note IS NULL OR note=''
                    THEN ?
                    ELSE note || ' | ' || ?
                END
            WHERE cycle_id=?
            """,
            (
                utcnow(),
                f"Setup closed by transition to {state}",
                f"Setup closed by transition to {state}",
                cycle["cycle_id"],
            ),
        )

        conn.commit()

    set_operational_state(
        conn,
        system,
        state,
        actor,
        note,
    )

    print(
        f"{system}: -> {state}"
    )


def initialize_systems(conn):
    ensure_system_states(conn)

    print(
        "Per-system Blue Moon state initialized."
    )

    for system in SYSTEMS:
        row = conn.execute(
            """
            SELECT state
            FROM operational_state
            WHERE scope=?
            """,
            (
                scope_for(system),
            ),
        ).fetchone()

        print(
            f"  {system}: {row['state']}"
        )


def main():
    parser = argparse.ArgumentParser()

    sub = parser.add_subparsers(
        dest="command",
        required=True,
    )

    sub.add_parser("init")

    p_status = sub.add_parser("status")
    p_status.add_argument(
        "system",
        nargs="?",
    )

    p_begin = sub.add_parser("begin")
    p_begin.add_argument("system")
    p_begin.add_argument(
        "--by",
        default="cli",
    )
    p_begin.add_argument(
        "--note",
        default=None,
    )

    p_set = sub.add_parser("set")
    p_set.add_argument("system")
    p_set.add_argument("check")
    p_set.add_argument("status")
    p_set.add_argument(
        "--by",
        default="cli",
    )
    p_set.add_argument(
        "--note",
        default=None,
    )

    p_confirm = sub.add_parser("confirm")
    p_confirm.add_argument("system")
    p_confirm.add_argument("confirmer_id")
    p_confirm.add_argument(
        "--name",
        default=None,
    )

    p_deploy = sub.add_parser("deploy")
    p_deploy.add_argument("system")
    p_deploy.add_argument(
        "--by",
        default="cli",
    )
    p_deploy.add_argument(
        "--note",
        default=None,
    )

    p_state = sub.add_parser("state")
    p_state.add_argument("system")
    p_state.add_argument("state")
    p_state.add_argument(
        "--by",
        default="cli",
    )
    p_state.add_argument(
        "--note",
        default=None,
    )

    args = parser.parse_args()

    conn = connect()

    try:
        ensure_system_states(conn)

        if args.command == "init":
            initialize_systems(conn)

        elif args.command == "status":
            if args.system:
                print_status(
                    conn,
                    args.system,
                )
            else:
                for system in SYSTEMS:
                    print_status(
                        conn,
                        system,
                    )

        elif args.command == "begin":
            begin_setup(
                conn,
                args.system,
                args.by,
                args.note,
            )

        elif args.command == "set":
            set_check(
                conn,
                args.system,
                args.check,
                args.status,
                args.by,
                args.note,
            )

        elif args.command == "confirm":
            confirm(
                conn,
                args.system,
                args.confirmer_id,
                args.name,
            )

        elif args.command == "deploy":
            deploy(
                conn,
                args.system,
                args.by,
                args.note,
            )

        elif args.command == "state":
            set_non_deployed_state(
                conn,
                args.system,
                args.state,
                args.by,
                args.note,
            )

    finally:
        conn.close()


if __name__ == "__main__":
    try:
        main()

    except Exception as exc:
        print(
            "BLUE READINESS ERROR: "
            f"{type(exc).__name__}: {exc}",
            file=sys.stderr,
        )
        sys.exit(1)


