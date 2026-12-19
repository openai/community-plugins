#!/usr/bin/env python3
"""Validate a one-day human + AI plan.

Zero dependencies, Python 3.9+.

Input JSON shape:
{
  "date": "2026-12-17",               # optional, informational
  "tasks": [
    {
      "id": "pick-photos",
      "title": "Pick three portfolio pieces",
      "owner": "human",               # human | ai | fixed | rest
      "start": "13:00",
      "end": "13:15",
      "deadline": "17:00",            # optional HH:MM
      "depends_on": ["other-id"],     # optional
      "status": "planned"             # optional: planned|done|in_progress|blocked|unscheduled
    }
  ]
}

Rules checked:
- required fields, known owners, HH:MM times, positive durations
  (tasks with status "blocked" or "unscheduled" may omit start/end)
- no overlap on the same lane; "fixed" and "rest" occupy the human lane,
  "ai" is its own lane, so human and AI work may run in parallel
- a task must not start before every dependency ends; depending on a
  blocked/unscheduled task is reported as a waiting issue
- a task must end by its deadline

Exit code 0 = no issues, 1 = issues found, 2 = unreadable input.
"""

import argparse
import json
import sys

OWNERS = {"human", "ai", "fixed", "rest"}
LANE = {"human": "human", "fixed": "human", "rest": "human", "ai": "ai"}
UNSCHEDULED_STATUSES = {"blocked", "unscheduled"}


def parse_time(value):
    """Return minutes since midnight for 'HH:MM', or None if invalid."""
    if not isinstance(value, str):
        return None
    parts = value.strip().split(":")
    if len(parts) != 2:
        return None
    try:
        hours, minutes = int(parts[0]), int(parts[1])
    except ValueError:
        return None
    if not (0 <= hours <= 23 and 0 <= minutes <= 59):
        return None
    return hours * 60 + minutes


def fmt(minutes):
    return "%02d:%02d" % (minutes // 60, minutes % 60)


def validate(plan):
    """Return a list of issue dicts: {code, task, message}."""
    issues = []

    def add(code, task_id, message):
        issues.append({"code": code, "task": task_id, "message": message})

    if not isinstance(plan, dict) or not isinstance(plan.get("tasks"), list):
        add("shape", None, "Input must be a JSON object with a 'tasks' list.")
        return issues

    tasks = {}
    for index, raw in enumerate(plan["tasks"]):
        if not isinstance(raw, dict):
            add("shape", None, "Task #%d is not an object." % (index + 1))
            continue
        task_id = raw.get("id")
        if not task_id or not isinstance(task_id, str):
            add("missing_id", None, "Task #%d has no string 'id'." % (index + 1))
            continue
        if task_id in tasks:
            add("duplicate_id", task_id, "Duplicate task id '%s'." % task_id)
            continue
        owner = raw.get("owner")
        if owner not in OWNERS:
            add("unknown_owner", task_id,
                "Task '%s' has unknown owner %r (expected human/ai/fixed/rest)."
                % (task_id, owner))
        status = raw.get("status", "planned")
        start = parse_time(raw.get("start"))
        end = parse_time(raw.get("end"))
        if status in UNSCHEDULED_STATUSES:
            if raw.get("start") is not None and start is None:
                add("bad_time", task_id,
                    "Task '%s' has an invalid start time %r." % (task_id, raw.get("start")))
            if raw.get("end") is not None and end is None:
                add("bad_time", task_id,
                    "Task '%s' has an invalid end time %r." % (task_id, raw.get("end")))
        else:
            if start is None:
                add("bad_time", task_id,
                    "Task '%s' needs a valid start time (HH:MM), got %r."
                    % (task_id, raw.get("start")))
            if end is None:
                add("bad_time", task_id,
                    "Task '%s' needs a valid end time (HH:MM), got %r."
                    % (task_id, raw.get("end")))
            if start is not None and end is not None and end <= start:
                add("non_positive_duration", task_id,
                    "Task '%s' ends at or before it starts (%s-%s)."
                    % (task_id, fmt(start), fmt(end)))
        deadline = None
        if raw.get("deadline") is not None:
            deadline = parse_time(raw.get("deadline"))
            if deadline is None:
                add("bad_time", task_id,
                    "Task '%s' has an invalid deadline %r." % (task_id, raw.get("deadline")))
        depends_on = raw.get("depends_on") or []
        if not isinstance(depends_on, list) or not all(
                isinstance(dep, str) for dep in depends_on):
            add("shape", task_id,
                "Task '%s' has a 'depends_on' that is not a list of task ids." % task_id)
            depends_on = []
        tasks[task_id] = {
            "id": task_id,
            "title": raw.get("title", task_id),
            "owner": owner,
            "status": status,
            "start": start,
            "end": end,
            "deadline": deadline,
            "depends_on": depends_on,
        }

    scheduled = [t for t in tasks.values()
                 if t["start"] is not None and t["end"] is not None
                 and t["end"] > t["start"] and t["owner"] in OWNERS]

    # Same-lane overlaps.
    for lane in ("human", "ai"):
        lane_tasks = sorted(
            (t for t in scheduled if LANE[t["owner"]] == lane),
            key=lambda t: (t["start"], t["end"], t["id"]))
        for earlier, later in zip(lane_tasks, lane_tasks[1:]):
            if later["start"] < earlier["end"]:
                add("overlap", later["id"],
                    "Overlap on the %s lane: '%s' (%s-%s) runs into '%s' (%s-%s)."
                    % (lane, earlier["id"], fmt(earlier["start"]), fmt(earlier["end"]),
                       later["id"], fmt(later["start"]), fmt(later["end"])))

    # Dependencies and deadlines.
    for task in tasks.values():
        for dep_id in task["depends_on"]:
            dep = tasks.get(dep_id)
            if dep is None:
                add("unknown_dependency", task["id"],
                    "Task '%s' depends on unknown task '%s'." % (task["id"], dep_id))
                continue
            if dep["status"] in UNSCHEDULED_STATUSES or dep["end"] is None:
                if task["status"] not in UNSCHEDULED_STATUSES:
                    add("waiting_on_blocked", task["id"],
                        "Task '%s' is scheduled but waits on '%s', which is %s. "
                        "Mark '%s' as blocked/unscheduled or resolve '%s' first."
                        % (task["id"], dep_id, dep["status"], task["id"], dep_id))
                continue
            if task["start"] is not None and task["start"] < dep["end"]:
                add("dependency_order", task["id"],
                    "Task '%s' starts at %s before its dependency '%s' ends at %s."
                    % (task["id"], fmt(task["start"]), dep_id, fmt(dep["end"])))
        if task["deadline"] is not None:
            if task["status"] in UNSCHEDULED_STATUSES:
                add("deadline_missed", task["id"],
                    "Task '%s' is %s and cannot meet its %s deadline as planned."
                    % (task["id"], task["status"], fmt(task["deadline"])))
            elif task["end"] is not None and task["end"] > task["deadline"]:
                add("deadline_missed", task["id"],
                    "Task '%s' ends at %s, after its %s deadline."
                    % (task["id"], fmt(task["end"]), fmt(task["deadline"])))

    return issues


def summarize(plan):
    """Minutes of added human work (owner=human) and planned AI work."""
    human = ai = 0
    for raw in plan.get("tasks", []) if isinstance(plan, dict) else []:
        if not isinstance(raw, dict):
            continue
        start, end = parse_time(raw.get("start")), parse_time(raw.get("end"))
        if start is None or end is None or end <= start:
            continue
        if raw.get("status", "planned") in UNSCHEDULED_STATUSES | {"done"}:
            continue
        if raw.get("owner") == "human":
            human += end - start
        elif raw.get("owner") == "ai":
            ai += end - start
    return {"human_added_minutes": human, "ai_planned_minutes": ai}


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Validate a one-day human + AI plan (JSON).")
    parser.add_argument("path", nargs="?", default="-",
                        help="Plan JSON file, or '-' / omitted for stdin.")
    parser.add_argument("--json", action="store_true",
                        help="Print machine-readable JSON instead of text.")
    args = parser.parse_args(argv)

    try:
        if args.path == "-":
            text = sys.stdin.read()
        else:
            with open(args.path, "r", encoding="utf-8") as handle:
                text = handle.read()
        plan = json.loads(text)
    except (OSError, ValueError) as error:
        if args.json:
            print(json.dumps({"ok": False, "issues": [
                {"code": "unreadable", "task": None, "message": str(error)}]}))
        else:
            print("Could not read plan: %s" % error)
        return 2

    issues = validate(plan)
    summary = summarize(plan)
    if args.json:
        print(json.dumps({"ok": not issues, "summary": summary, "issues": issues},
                         ensure_ascii=False, indent=2))
    else:
        print("Human added work: %d min · AI planned work: %d min"
              % (summary["human_added_minutes"], summary["ai_planned_minutes"]))
        if not issues:
            print("OK: no overlaps, dependency or deadline problems found.")
        else:
            print("%d issue(s):" % len(issues))
            for issue in issues:
                print("- [%s] %s" % (issue["code"], issue["message"]))
    return 0 if not issues else 1


if __name__ == "__main__":
    sys.exit(main())
