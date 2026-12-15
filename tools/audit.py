"""Read-only local Codex rollout audit. Only aggregates go to stdout."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
import math
import hashlib
from pathlib import Path
import re
import runpy

SIGNAL = runpy.run_path(str(Path(__file__).resolve().parents[1] / "hooks/correction_signal.py"))["signal"]
FIELDS = ("input_tokens", "cached_input_tokens", "output_tokens", "reasoning_output_tokens", "total_tokens")


def stamp(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc)


def dist(values):
    vals = sorted(values)
    return {k: vals[math.ceil(len(vals)*q)-1] for k,q in (("p50",.5),("p90",.9),("max",1))} if vals else {}


def label(v):
    return v if isinstance(v,str) and re.fullmatch(r"(?:gpt-[a-z0-9.-]+|codex-auto-review|low|medium|high|xhigh|ultra|minimal|none)", v) else "unknown"


def audit(home, start, end):
    stats, groups, days = Counter(), defaultdict(Counter), defaultdict(Counter)
    threads, contexts, events, prompts, calls, snapshots = {}, {}, {}, {}, {}, {}
    compacts, turns, token_turns, app_turns = set(), set(), set(), set()
    fingerprints, sizes = set(), {}
    for base in ("sessions", "archived_sessions"):
        for f in sorted((home/base).rglob("*.jsonl")):
            if f.is_symlink():
                continue
            stats["files"] += 1
            turn = thread = None
            sub = False
            try:
                stream = f.open("rb")
            except OSError:
                stats["unreadable"] += 1
                continue
            with stream:
                for raw in stream:
                    try:
                        o = json.loads(raw)
                        when = stamp(o["timestamp"])
                        p,k = o["payload"],o["type"]
                        if not isinstance(p,dict):
                            continue
                    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
                        stats["invalid_lines"] += 1
                        continue
                    if when >= end:
                        continue
                    typ = p.get("type")
                    if k == "session_meta":
                        thread = p.get("id")
                        sub = isinstance(p.get("source"),dict) and "subagent" in p["source"]
                        threads[thread] = sub
                        turn = None
                    if k == "turn_context" or (k=="event_msg" and typ=="task_started"):
                        turn = p.get("turn_id")
                        if k=="turn_context":
                            contexts[turn] = (p.get("model"),p.get("effort"))
                    if start and when < start:
                        continue
                    if k=="token_usage_record":
                        rid = p.get("response_id")
                        u = p.get("usage") or {}
                        if not rid or not all(isinstance(u.get(x),int) and u[x]>=0 for x in FIELDS):
                            stats["unusable_records"] += 1
                            continue
                        if rid in events:
                            stats["duplicate_responses"] += 1
                            continue
                        events[rid] = (when,p.get("thread_id"),p.get("turn_id"),p.get("root_turn_id"),p.get("model"),{x:u[x] for x in FIELDS})
                    elif k=="event_msg" and typ=="token_count":
                        if p.get("info") and turn:
                            token_turns.add(turn)
                        lim = p.get("rate_limits") or {}
                        if lim.get("limit_id") == "codex":
                            for name in ("primary","secondary"):
                                w = lim.get(name) or {}
                                if all(isinstance(w.get(key),(float,int)) for key in ("window_minutes","resets_at","used_percent")):
                                    snapshots[(w["window_minutes"],w["resets_at"],when)] = w["used_percent"]
                    elif k=="compacted":
                        compacts.add((turn,when))
                    elif k=="response_item" and typ in ("function_call","custom_tool_call") and p.get("call_id"):
                        if p["call_id"] not in calls:
                            data = [p.get("namespace"),p.get("name"),p.get("input",p.get("arguments"))]
                            tag = (turn,hashlib.sha256(json.dumps(data,sort_keys=True).encode()).digest())
                            if tag in fingerprints:
                                stats["same_call_in_turn"] += 1
                            fingerprints.add(tag)
                            calls[p["call_id"]] = turn
                    elif k=="response_item" and typ in ("function_call_output","custom_tool_call_output") and p.get("call_id"):
                        out = p.get("output")
                        if isinstance(out,list):
                            out = "".join(c.get("text","") for c in out if isinstance(c,dict))
                        if isinstance(out,str):
                            sizes[p["call_id"]] = len(out)
                    elif k=="response_item" and p.get("role")=="user" and not sub and turn:
                        x = "\n".join(c.get("text","") for c in p.get("content",[]) if isinstance(c,dict)).strip()
                        if x and not x.startswith(("<","# AGENTS.md instructions")):
                            prompts[turn] = SIGNAL(x) or prompts.get(turn)
    inputs, per_turn, timestamps = [], Counter(), []
    for when, tid, turn, root, model, usage in events.values():
        default, effort = contexts.get(turn,(None,None))
        model = label(model or default)
        role = "auto_review" if model=="codex-auto-review" else ("subagent" if threads.get(tid) else "main" if tid in threads else "unknown")
        if (role=="main") != (turn==root) and root:
            stats["thread_root_disagreements"] += 1
        if role=="main":
            app_turns.add(turn)
        turns.add(turn)
        timestamps.append(when)
        inputs.append(usage["input_tokens"])
        per_turn[turn] += usage["total_tokens"]
        group = groups["/".join((role,model,label(effort)))]
        group.update(usage)
        group["responses"] += 1
        day = days[when.astimezone().date().isoformat()]
        day["responses"] += 1
        day["total_tokens"] += usage["total_tokens"]
        if usage["total_tokens"] != usage["input_tokens"]+usage["output_tokens"]:
            stats["nonadditive_records"] += 1
    windows = defaultdict(list)
    for (minutes,reset,when),value in snapshots.items():
        windows[(minutes,reset)].append((when,value))
    limits = []
    for (minutes,reset),pairs in sorted(windows.items()):
        pairs.sort()
        limits.append(dict(minutes=minutes,reset_utc=datetime.fromtimestamp(reset,timezone.utc).isoformat(),
                           samples=len(pairs),first_pct=pairs[0][1],last_pct=pairs[-1][1],
                           declines=sum(b[1]<a[1] for a,b in zip(pairs,pairs[1:]))))
    valid = [s for t,s in prompts.items() if t in app_turns]
    stats.update(dict(turns=len(turns),main_turns=len(app_turns),sampled_prompt_turns=len(valid),
                      correction_signals=valid.count("correction"),preference_signals=valid.count("preference"),
                      tool_calls=len(calls),tool_outputs_gt_16000_chars=sum(v>16000 for v in sizes.values()),compactions=len(compacts),snapshot_turns_without_records=len(token_turns-turns)))
    return dict(since=start.isoformat() if start else None, until_exclusive=end.isoformat(),
                first=min(timestamps).isoformat() if timestamps else None,last=max(timestamps).isoformat() if timestamps else None,
                coverage=stats,totals=sum(groups.values(),Counter()),groups=groups,local_days=days,
                input_per_response=dist(inputs),tokens_per_turn=dist(per_turn.values()),
                output_chars=dist(sizes.values()),calls_per_active_turn=dist(Counter(calls.values()).values()),quota_snapshots=limits)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--since",type=stamp)
    ap.add_argument("--until",type=stamp,default=datetime.now(timezone.utc))
    args=ap.parse_args()
    print(json.dumps(audit(Path.home()/".codex",args.since,args.until),indent=2,sort_keys=True))
