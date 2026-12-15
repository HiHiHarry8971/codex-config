"""Render per-machine hooks.json to stdout. No changes to trust settings."""
import json
from pathlib import Path
import re
import sys


def render(root, python):
    # Windows: avoid shell expansion, quoting ambiguity and PATH lookup.
    def command(name):
        paths = [str(Path(p).resolve()).replace("\\","/") for p in (python, root/"hooks"/name)]
        if any(not re.fullmatch(r"[A-Za-z]:/[A-Za-z0-9_./-]+", v) for v in paths):
            raise ValueError("Use absolute Windows paths without spaces or shell metacharacters")
        return dict(type="command",command=paths[0]+" -I -S "+paths[1],timeout=3,additionalContextLimit=512)
    return {"hooks":{
        "UserPromptSubmit":[{"hooks":[command("correction_signal.py")]}],
        "SessionStart":[{"matcher":"^(startup|resume|compact)$","hooks":[command("project_context.py")]}]}}


if __name__=="__main__":
    print(json.dumps(render(Path.home()/".codex",sys.executable),indent=2))
