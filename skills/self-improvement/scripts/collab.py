"""Append-only local feedback and outcome log. Never changes rules or Memory."""
import argparse
from datetime import date
import json
from pathlib import Path
import re

LOG = Path.home()/".codex/learnings/collab.jsonl"
CAUSES = ("missing", "execution", "conflict", "context", "unclear")
TERMINAL = ("verified", "retired", "reverted")


def identifier(s):
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,47}",s):
        raise argparse.ArgumentTypeError("use a short anonymous lowercase ID")
    return s


def summary(events,today):
    recent = [e for e in events if 0 <= (today-date.fromisoformat(e["date"])).days < 30]
    tasks = len({e["task"] for e in recent})
    ready = any(e["remember"] for e in events) or (len(recent)>=3 and tasks>=2)
    e = events[-1]
    return dict(count=len(recent),tasks=tasks,candidate=ready,note=e["note"],
                cause=e.get("cause","unclear"),last_task=e["task"],last_event=e["event"],
                status="pending" if ready else "collecting")


def read_log(path,today):
    active, seen, outcomes = {}, set(), {}
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            e = json.loads(line)
            key = e["key"]
            if e["action"]=="add":
                uid = (key,e["task"],e["event"])
                if uid not in seen:
                    active.setdefault(key,[]).append(e)
                    seen.add(uid)
            elif e["action"]=="close":
                # Legacy promoted entries did not establish effectiveness.
                status = "observing" if e["status"]=="promoted" else e["status"]
                outcomes[key] = dict(status=status,note=e["note"],date=e["date"])
                active.pop(key,None)
            else:
                raise ValueError("unknown record type")
    view = {k:summary(events,today) for k,events in active.items()}
    for key,last in outcomes.items():
        if key in view:
            view[key]["previous"] = last
            if last["status"]=="observing":
                view[key]["status"] = "recurrence"
        elif last["status"]=="observing":
            view[key] = last
    return view, seen, active, outcomes


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="action",required=True)
    commands.add_parser("review").add_argument("--history",action="store_true")
    add = commands.add_parser("add")
    close = commands.add_parser("close")
    for p in (add,close):
        p.add_argument("key",type=identifier)
    add.add_argument("task",type=identifier)
    add.add_argument("event",type=identifier)
    add.add_argument("--remember",action="store_true")
    add.add_argument("--cause",choices=CAUSES,default="unclear")
    close.add_argument("status",choices=("observing",)+TERMINAL)
    for p in (add,close):
        p.add_argument("note")
    a = parser.parse_args()
    today = date.today()
    try:
        view,seen,active,outcomes = read_log(LOG,today)
    except (ValueError, KeyError, TypeError, OSError):
        parser.error("unreadable collaboration log: no changes made")
    if a.action=="review":
        if a.history:
            view = {**outcomes,**view}
        print(json.dumps(view,ensure_ascii=False))
        return
    if not 1<=len(a.note.strip())<=100 or not a.note.isprintable():
        parser.error("use a short single-line note")
    row = dict(vars(a),date=today.isoformat())
    state = view.get(a.key,{}).get("status")
    if a.action=="add":
        if (a.key,a.task,a.event) in seen:
            print("duplicate")
            return
        events = active.get(a.key,[])
        result = summary(events+[row],today)
        result["new_candidate"] = result["candidate"] and not view.get(a.key,{}).get("candidate",False)
        if state in ("observing","recurrence"):
            result["status"] = "recurrence"
    else:
        allowed = {"collecting":("retired",), "pending":("retired","observing"),
                   "observing":TERMINAL, "recurrence":("reverted","retired","observing")}
        if a.status not in allowed.get(state,()):
            parser.error("invalid transition: check review before closing")
        result = {"status":a.status}
    LOG.parent.mkdir(parents=True,exist_ok=True)
    with LOG.open("a",encoding="utf-8") as f:
        f.write(json.dumps(row,ensure_ascii=False)+"\n")
    print(json.dumps(result,ensure_ascii=False))


if __name__=="__main__":
    main()
