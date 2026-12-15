"""Read one explicitly registered Markdown status table. Never inject its text."""
import json
from pathlib import Path
import re
import sys

REGISTRY = Path.home()/".codex/project-context.json"
OPEN = {"进行中", "待决策", "待验收", "受阻", "未开始"}
CLOSED = {"已完成", "已取消", "暂缓", "已暂缓"}


def read_small(path, limit):
    if not path.is_file() or path.is_symlink():
        return ""
    with path.open("rb") as f:
        data = f.read(limit+1)
    return data.decode("utf-8-sig") if len(data)<=limit else ""


def count_open(text):
    status = None
    count = 0
    fence = False
    for line in text.splitlines():
        line = line.strip()
        if line.startswith(("\x60\x60\x60","~~~")):
            fence = not fence
        if fence or not line.startswith("|"):
            status = None
            continue
        cells = [v.strip().strip("*") for v in re.split(r"(?<!\\)\|",line.strip("|"))]
        if cells[0] in {"编号","ID","原始编号"} and "状态" in cells:
            status = cells.index("状态")
            continue
        if status is None or len(cells)<=status or not cells[0] or cells[0].startswith("-"):
            continue
        if cells[status] in OPEN:
            count += 1
    return count


def check(event):
    if event.get("hook_event_name")!="SessionStart" or event.get("source") not in {"startup","resume","compact"} or event.get("agent_id"):
        return 0
    if not REGISTRY.is_file():
        return 0
    cwd = event.get("cwd")
    if not isinstance(cwd,str) or cwd.startswith(("\\\\","//")) or not Path(cwd).is_absolute():
        return 0
    root = Path(cwd).resolve(strict=True)
    entries = json.loads(read_small(REGISTRY,32768))
    if not isinstance(entries,dict):
        return 0
    # Exact root only. No parent walk or directory scan.
    rel = next((v for k,v in entries.items() if Path(k)==root),None)
    if not isinstance(rel,str) or Path(rel).anchor or ":" in rel or ".." in Path(rel).parts:
        return 0
    path = root/rel
    if path.suffix.lower()!=".md" or path.is_symlink() or not path.resolve(strict=True).is_relative_to(root):
        return 0
    return count_open(read_small(path,262144))


def main():
    try:
        event = json.loads(sys.stdin.buffer.read(128000))
        n = check(event) if isinstance(event,dict) else 0
        if n:
            print(json.dumps({"hookSpecificOutput":{"hookEventName":"SessionStart",
                "additionalContext":f"本项目登记的进度表有 {n} 个未结项。仅当用户继续该项目时，按 project-workflow 查原表核实。不要自动续做或恢复暂缓项。"}}))
    except (ValueError, OSError, RuntimeError, TypeError):
        return


if __name__=="__main__":
    main()
