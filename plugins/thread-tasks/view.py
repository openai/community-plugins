"""Render a single thread. The shared UI resource never includes a task snapshot."""
import datetime as dt
from html import escape

LABEL = {"open": "Open", "doing": "In progress", "done": "Done", "later": "Deferred", "dropped": "Dropped"}
EVENT = {"open": "Reopened", "doing": "Started", "done": "Completed", "later": "Deferred", "dropped": "Dropped"}
CLOSED = {"done", "dropped"}


def closed(task):
    return task["changes"][-1]["state"] in CLOSED


def duration(changes):
    if len(changes) < 2 or changes[-1]["state"] not in CLOSED:
        return ""
    # Later edits of a result must not lengthen the interval until closure.
    last = len(changes) - 1
    while last:
        if last >= 2 and changes[last].get("source") == "undo":
            last -= 2
        elif changes[last - 1]["state"] in CLOSED:
            last -= 1
        else:
            break
    delta = dt.datetime.fromisoformat(changes[last]["at"]) - dt.datetime.fromisoformat(changes[0]["at"])
    seconds = int(delta.total_seconds())
    if seconds <= 0:
        return ""
    mins, secs = divmod(seconds, 60)
    hours, mins = divmod(mins, 60)
    pieces = [(hours, "h"), (mins, "m"), (secs if not hours else 0, "s")]
    value = " ".join(f"{v}{unit}" for v, unit in pieces if v)
    return f'<span title="Time to close">{value} elapsed</span>'


def history(changes):
    current = changes[-1]
    multiple_days = changes[0]["at"][:10] != current["at"][:10]
    previous = None
    for c in changes:
        when = dt.datetime.fromisoformat(c["at"])
        clock = when.strftime("%Y-%m-%d · %H:%M" if multiple_days else "%H:%M:%S")
        renamed = previous and previous["text"] != c["text"]
        if not previous:
            event = "Added"
        elif c.get("source") == "undo":
            event = f'Restored “{LABEL[c["state"]]}”'
        elif c["state"] != previous["state"]:
            event = EVENT[c["state"]]
        elif renamed:
            event = "Renamed"
        else:
            event = "Note updated" if c["note"] else "Note removed"
        detail = ""
        if renamed and previous["text"] != current["text"]:
            detail += f'<small>Previously “{escape(previous["text"])}”</small>'
        # A note carried over by an edit belongs to the event that introduced it.
        if c["note"] and c["note"] not in (current["note"], c["text"]) and (not previous or c["note"] != previous["note"]):
            detail += f'<small>{escape(c["note"])}</small>'
        yield f'<li><span>{event}</span><time datetime="{escape(c["at"])}">{clock}</time>{detail}</li>'
        previous = c


def row(t):
    c = t["changes"][-1]
    state, text, note = c["state"], c["text"], c["note"]
    result = f'<p>{escape(note)}</p>' if note and note != text else ""
    return (f'<details class="task {state}"><summary title="{LABEL[state]}" '
            f'data-task="{int(t["id"])}" data-version="{len(t["changes"])}">'
            f'<i role="img" aria-label="{LABEL[state]}"></i><b>{escape(text)}</b></summary>'
            f'<section>{result}<h2>History{duration(t["changes"])}</h2>'
            f'<ol aria-label="Change history">{"".join(history(t["changes"]))}</ol></section></details>')


def view(tasks):
    n = sum(map(closed, tasks))
    groups = {}
    for task in tasks:
        groups.setdefault(task["group"], []).append(task)
    body = []
    for i, group in enumerate(reversed(list(groups.values()))):
        done = sum(map(closed, group))
        expanded = " open" if i == 0 or done < len(group) else ""
        first = group[0]
        at = dt.datetime.fromisoformat(first["changes"][0]["at"])
        date = at.strftime("%Y-%m-%d · %H:%M")
        label = "Latest request" if i == 0 else at.strftime("%Y-%m-%d")
        topic = escape(first["changes"][-1]["text"])
        if i == 1:
            body.append('<h3>Earlier</h3>')
        body.append(f'<details class="group"{expanded}><summary data-group="{int(first["group"])}" title="{date}">'
                    f'<span class="stamp">{label} <time>{at:%H:%M}</time></span>'
                    f'<span class="topic">{topic}</span><span class="subtotal">{done} / {len(group)}</span>'
                    f'</summary>{"".join(map(row, group))}</details>')
    return dict(count=f"{n} of {len(tasks)}", progress=n / max(1, len(tasks)),
                groups="".join(body))
