"""Correlated camera-action receipts and deterministic pilot classification.

The receipt proves what the constrained executor reported doing. Only independent
post-action recording evidence can verify recording; neither alone is a pilot PASS.
"""
from dataclasses import dataclass
import json
import math
import uuid

ACTION = "start_camera1_recording"
IDENTITY = ("id", "token", "incident", "system", "deployment", "component", "fault", "action", "policy")
FIELDS = set(IDENTITY) | {"receipt_version", "allowance_id", "outcome", "action_attempted",
                          "reason", "action_started_at", "action_finished_at"}


@dataclass(frozen=True)
class RepairResult:
    outcome: str
    receipt: dict | None = None
    not_dispatched: bool = False


def receipt(job, allowance):
    return {**{k: job[k] for k in IDENTITY}, "receipt_version": 1, "allowance_id": allowance,
            "outcome": "unknown", "action_attempted": False, "reason": "precondition_unavailable",
            "action_started_at": None, "action_finished_at": None}


def validate(value, job, allowance):
    if (not isinstance(value, dict) or set(value) != FIELDS or type(value["receipt_version"]) is not int
            or value["receipt_version"] != 1 or any(value[k] != job[k] for k in IDENTITY)
            or value["action"] != ACTION or value["component"] != "camera1"
            or value["fault"] != "manual_recording_stopped"
            or str(uuid.UUID(allowance)) != allowance or value["allowance_id"] != allowance
            or type(value["action_attempted"]) is not bool):
        raise ValueError("uncorrelated repair receipt")
    attempted, outcome, reason = (value[k] for k in ("action_attempted", "outcome", "reason"))
    if (attempted, outcome, reason) not in {
            (True, "success", "api_accepted"), (True, "unknown", "execution_uncertain"),
            (False, "failed", "fault_no_longer_confirmed"),
            (False, "unknown", "precondition_unavailable"), (False, "unknown", "cancelled_before_action")}:
        raise ValueError("inconsistent repair receipt")
    start, end = value["action_started_at"], value["action_finished_at"]
    if not attempted:
        if start is not None or end is not None:
            raise ValueError("unattempted action timing")
    else:
        finite = lambda n: type(n) in (float, int) and math.isfinite(n)
        if (not finite(start) or not job["started"]-2 <= start < min(job["expires"], job["deadline"])+2
                or (end is not None and (not finite(end) or not start <= end <= job["expires"]+2))
                or (outcome == "success" and end is None)):
            raise ValueError("invalid action timing")
    return value


def pilot_outcome(db, incident):
    """Read-only derivation from retained jobs, accepted receipts and verification.

Old installed ledgers need no alteration to be inspected. Late receipts are kept
as audit evidence but never turn an unknown/cancelled/expired pilot into a PASS.
"""
    jobs = db.execute("SELECT * FROM jobs WHERE incident=? ORDER BY rowid", (incident["id"],)).fetchall()
    repairs = [j for j in jobs if j["kind"] == "repair" and j["action"] == ACTION]
    if not repairs and incident["fault"] != "manual_recording_stopped":
        return None
    state = incident["state"]
    result = {"incident": incident["id"], "outcome": "PENDING", "reason": "awaiting_independent_evidence",
              "recording_verified": state == "resolved"}
    if state == "cancelled":
        return {**result, "outcome": "CANCELLED", "reason": "operator_cancelled"}
    if state == "escalated":
        uncertain = any(j["outcome"] == "unknown" or (j["outcome"] == "deadline" and j["started"] is not None) for j in repairs)
        return {**result, "outcome": "UNKNOWN" if uncertain else "FAIL", "reason": incident["escalation"]}
    if state != "resolved":
        return result
    saved = None
    if len(repairs) == 1 and db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='repair_receipts'").fetchone():
        saved = db.execute("SELECT payload,accepted FROM repair_receipts WHERE job=?", (repairs[0]["id"],)).fetchone()
    if saved and saved["accepted"]:
        r = json.loads(saved["payload"])
        if r["action_attempted"] is True and r["outcome"] == repairs[0]["outcome"] == "success":
            return {**result, "outcome": "PASS", "reason": "action_and_post_action_recording_verified"}
        if r["action_attempted"] is False:
            return {**result, "outcome": "NOT_DEMONSTRATED", "reason": "action_not_attempted"}
    return {**result, "outcome": "NOT_DEMONSTRATED", "reason": "no_confirmed_controller_action"}
