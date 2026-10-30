# Argus build 7190: enabled schedule with no entries

**Confirmed source finding:** `settings.schedule=true` permits scheduled entries
to run; it does not create an entry or independently disable Constant recording.
For the inspected build, an empty global recording-schedule list is inert even
when a camera's schedule flag is enabled. This supports a narrow future evidence
classification correction, without changing any camera setting.

The source is the retained assembly extracted from Argus's actual installed
recorder. CoreLogic SHA256:
`0b87785114841b082506649ceae3c2a71e7cfb74368525e37ea60f5975efc5c1`.
The containing `/opt/AgentDVR/Agent` SHA256 was
`408209c1287cbb555ac9bd662e9198306ca4f7fe8197b3b896e5b7fe3b0749b5`.
This is an analysis of that build, not an assumption from current vendor docs.

The relevant method definitions and IL flow are:

| Installed method | Evidence |
| --- | --- |
| `Statics.LoadObjects` async `MoveNext`, MethodDef 10495, IL `0664`–`0673` | Reads `objects.schedule.entries`, converts it to a list, and assigns shared `_schedule`. |
| `Statics.get_Schedule`, MethodDef 10119 | Returns that shared `_schedule` list. |
| `ScheduleController.get_Schedule`, MethodDef 16791; predicate 16794 | Selects entries from the shared list for this control's exact object ID and object type. The camera recording schedule is not an independent hidden per-camera entry list. |
| `ScheduleController.get_ScheduleActive`, MethodDef 16787 | Returns the camera's `settings.schedule` boolean. |
| `ScheduleController.CheckSchedule` async `MoveNext`, MethodDef 16818 | An inactive flag returns immediately. Otherwise it initializes enable/disable flags false, selects entries, and calls `ActionSchedule` only inside the selected-entry loop. Empty selection leaves both flags false and invokes neither Enable nor Disable. |
| `ScheduleController.ApplySchedule` async `MoveNext`, MethodDef 16816 | Also initializes enable/disable false and derives actions only from selected entries. Empty selection performs neither Enable nor Disable. |
| `Statics.SaveObjects`, MethodDef 10163, IL `00ac`–`00bc` | Serializes shared `_schedule` back into `objects.schedule.entries`. |

The retained real metadata at `2026-10-30T17:40:32.747665+00:00` reports build
7190, **zero global schedule entries**, and `schedule_enabled=true` on all 14
configured slots: 4, 5, 6, 7, 11–20. The approved later mode-only transaction
changed exactly the six record-mode fields for slots 11–16; its comparison
preserved every other object field, including schedules. No fresh host call,
API request or source installation was performed for this investigation.

The current finite collector/adapter deliberately remains unchanged. Its
`Constant && schedule_enabled == false && global_entries == 0` classification
is conservative for this observed enabled-but-empty configuration. Existing
reports and their resulting unknown policy confidence must retain that original
interpretation; do not rewrite consumed trial evidence to claim a later fix.

The smallest justified future rule is:

- Require the inspected build contract, actual integer Constant mode 6, an actual
  boolean schedule-enabled value, and a verified schedule object with an actual
  empty `entries` list.
- In that exact case, either boolean flag value is compatible with configured
  continuous recording. Missing/malformed flags or schedule data remain unknown;
  a nonempty schedule is not approved by this finding, even if currently disabled.
- Keep source/inventory binding and independent byte-growth/video validation.
  Configured continuous policy does not prove recording continuity, clean frames,
  recovery, coverage suitability or absence of other administrative actions.

Before adopting the rule, add regression cases for both flags with empty entries,
nonempty entries, missing/malformed entry lists, nonboolean flags and non-Constant
modes. Re-evaluate only a new approved observation, not the closed observation's
stored result. No setting change or recorder restart is needed for this correction.

Private provenance remains in the Argus development worktree at
`.local/argus-20261030/CoreLogic-7190.dll`, `recorder-camera-structure.json` and
`recorder-inventory-storage-private.json`. Derived IL files are retained under
the policy worktree's `.local/argus-policy-20261030/schedule-method-*.il`.
Do not export the private directory or raw recorder configuration.
