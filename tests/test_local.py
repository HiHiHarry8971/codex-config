"""Synthetic fixtures only. No Codex home data, credentials or network needed."""
import contextlib
from datetime import date, datetime, timedelta, timezone
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]


def load(path):
    spec=importlib.util.spec_from_file_location(path.stem,ROOT/path)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


c=load(Path("skills/self-improvement/scripts/collab.py"))
p=load(Path("hooks/project_context.py"))
s=load(Path("hooks/correction_signal.py"))
a=load(Path("tools/audit.py"))


class Checks(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        c.LOG=self.root/"events.jsonl"
        p.REGISTRY=self.root/"registry.json"
        self.e=dict(cwd=str(self.root),source="resume",hook_event_name="SessionStart")
        self.table=self.root/"status.md"

    def cmd(self,*args):
        with patch.object(sys,"argv",["collab",*args]),contextlib.redirect_stdout(io.StringIO()) as buf,contextlib.redirect_stderr(io.StringIO()):
            c.main()
            result=buf.getvalue().strip()
        return result if result=="duplicate" else json.loads(result)

    def register(self,rel="status.md"):
        p.REGISTRY.write_text(json.dumps({str(self.root):rel}),encoding="utf8")

    def test_signals(self):
        for prompt in ["再想想。刚刚开到了高","这次不用这么详细","这个公式你算错了","这道题对不对","翻译：以后都用中文","“不要再重复汇报”是什么意思","怎么记住这个公式","不要记住我说的话","请不要记住我的回答","这是我手动调的，本地默认是low","a"*13000]:
            self.assertIsNone(s.signal(prompt),prompt)
        for prompt in ["我已经说过很多次了。","你又重复汇报了","以后都先讲结论","下次不要再问我","请记住我的偏好","你理解错了"]:
            self.assertTrue(s.signal(prompt),prompt)

    def test_prompt_process(self):
        def probe(raw):
            return subprocess.run([sys.executable,"-I","-S",s.__file__],input=raw,capture_output=True,check=True,cwd=self.root).stdout
        for raw in [b"oops",b"[]",b"{}",b'{"hook_event_name":"SessionStart"}']:
            self.assertFalse(probe(raw))
        raw=dict(hook_event_name="UserPromptSubmit",prompt="以后都先讲结论 SECRET")
        result=probe(json.dumps(raw).encode())
        self.assertNotIn(b"SECRET",result)
        self.assertEqual(json.loads(result)["hookSpecificOutput"]["hookEventName"],"UserPromptSubmit")
        self.assertFalse(probe(json.dumps(dict(raw,agent_id="a")).encode()))
        self.assertFalse(list(self.root.iterdir()))

    def test_project(self):
        self.table.write_text("| 编号 | 内容 | 状态 |\n|---|---|---|\n| 1 | SECRET | 进行中 |\n|2|b|已完成|\n|3|c|暂缓|\n|4|d|待决策|\n",encoding="utf8")
        self.assertEqual(p.check(self.e),0)
        self.register()
        for src in ["resume","startup","compact"]:
            self.assertEqual(p.check(dict(self.e,source=src)),2)
        for src in ["fork","clear","other"]:
            self.assertEqual(p.check(dict(self.e,source=src)),0)
        self.assertEqual(p.check(dict(self.e,agent_id="agent")),0)
        self.assertEqual(p.check(dict(self.e,cwd=str(self.root.parent))),0)
        self.register("../outside.md")
        self.assertEqual(p.check(self.e),0)
        self.register()
        self.table.write_bytes(b"x"*262145)
        self.assertEqual(p.check(self.e),0)

    def test_closed(self):
        self.assertEqual(p.count_open("| ID | 状态 |\n|1|暂缓|\n|2|已取消|\n|3|已完成|\n|4|其他|"),0)
        self.assertEqual(p.count_open("| ID | 状态 |\n|1|待验收|\n|2|受阻|\n|3|未开始|"),3)

    def test_feedback(self):
        self.assertEqual(self.cmd("review"),{})
        self.assertFalse(c.LOG.exists())
        add=lambda t,i:self.cmd("add","order",t,i,"test","--cause","execution")
        self.assertFalse(add("a","1")["candidate"])
        self.assertEqual(add("a","1"),"duplicate")
        add("a","2")
        self.assertFalse(add("a","3")["candidate"])
        self.assertTrue(add("b","1")["new_candidate"])
        with self.assertRaises(SystemExit):
            self.cmd("close","order","verified","invalid")
        self.cmd("close","order","observing","passed")
        self.assertEqual(add("b","2")["status"],"recurrence")
        with self.assertRaises(SystemExit):
            self.cmd("close","order","verified","invalid")
        self.cmd("close","order","reverted","checked")
        self.assertEqual(self.cmd("review"),{})
        self.assertEqual(add("c","1")["count"],1)
        self.cmd("close","order","retired","outdated")

    def test_remember(self):
        self.assertTrue(self.cmd("add","x","a","1","test","--remember")["candidate"])
        self.cmd("close","x","observing","ok")
        self.cmd("close","x","verified","evidence")
        self.assertEqual(self.cmd("review","--history")["x"]["status"],"verified")
        self.assertEqual(self.cmd("review"),{})

    def test_window(self):
        now=date.today()
        for days,expected in [(29,True),(30,False)]:
            rows=[dict(task=t,event=str(i),remember=False,note="ok",date=str(now-timedelta(days=days if i==2 else 0))) for i,t in enumerate("aab")]
            self.assertEqual(c.summary(rows,now)["candidate"],expected)

    def test_legacy(self):
        c.LOG.write_text(json.dumps(dict(action="close",key="x",status="promoted",note="ok",date="2026-01-01"))+"\n",encoding="utf8")
        self.assertEqual(self.cmd("review")["x"]["status"],"observing")

    def test_audit(self):
        f=self.root/"sessions/test.jsonl"
        f.parent.mkdir()
        def row(k,**p):
            return json.dumps(dict(type=k,timestamp="2026-01-02T00:00:00Z",payload=p))
        usage=dict(input_tokens=100,cached_input_tokens=80,output_tokens=20,reasoning_output_tokens=12,total_tokens=120)
        rec=row("token_usage_record",response_id="SECRET",thread_id="child",turn_id="b",root_turn_id="a",usage=usage)
        rows=[row("session_meta",id="child",source={"subagent":{}}),row("session_meta",id="root",source="vscode"),
              row("turn_context",turn_id="b",model="gpt-6.3-astra",effort="high"),rec,rec,
              row("event_msg",type="token_count",info={"total_token_usage":usage}),row("compacted"),"{"]
        f.write_text("\n".join(rows),encoding="utf8")
        report=a.audit(self.root,None,datetime.now(timezone.utc)+timedelta(days=36500))
        self.assertEqual(report["totals"]["total_tokens"],120)
        self.assertEqual(report["coverage"]["duplicate_responses"],1)
        self.assertEqual(report["coverage"]["compactions"],1)
        self.assertIn("subagent/gpt-6.3-astra/high",report["groups"])
        self.assertNotIn("SECRET",json.dumps(report))
        self.assertFalse(a.audit(self.root,None,a.stamp("2026-01-02T00:00:00Z"))["totals"])


if __name__=="__main__":
    unittest.main()
