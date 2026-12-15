"""Detect only explicit collaboration signals. No persistence or model calls."""
import json
import re
import sys

REMEMBER = re.compile(r"(?:请|帮我|你要|你得|你给我|^|[，。！\s])记住(?:我|以后|下次|这个偏好|这条规则|[：:])|(?:今后|以后|下次)(?:你)?(?:都|别再|不要再|请务必|一律)|(?:写进|加入)(?:你的|全局)?(?:规则|长期记忆)|\bremember (?:my preference|to always)\b", re.I)
CORRECT = re.compile(r"(?:说过|强调过|提醒过)(?:了|好几次|很多次|多少次)|你(?:又|怎么又|还是|总是)(?:重复|漏|没按|忘|擅自)|(?:别再|不要再)(?:重复|问我|擅自|每次)|(?:回答|回复|解释|汇报)(?:得|又|还是)?太(?:长|啰嗦)|(?:你理解错了|你又理解错|你没按我的要求|答非所问)|\b(?:i already told you|stop repeating)\b", re.I)


def signal(prompt):
    if not isinstance(prompt, str) or len(prompt) > 12000:
        return None
    # Ignore pasted snippets, quote blocks and common study questions.
    x = re.sub(r'(?s)\x60\x60\x60.*?(?:\x60\x60\x60|$)|\x60[^\x60\n]*\x60|“[^”\n]*”|「[^」\n]*」|(?m:^\s*>[^\n]*)', ' ', prompt).strip()
    if not x or re.match(r'^(?:请)?(?:翻译|改写|分析这段|润色|如何记住|怎么记住|帮我记住(?:这个公式|这个单词))', x):
        return None
    if REMEMBER.search(x):
        return "preference"
    if CORRECT.search(x):
        return "correction"
    return None


def main():
    try:
        event = json.loads(sys.stdin.buffer.read(128000))
        if not isinstance(event, dict) or event.get('hook_event_name') != 'UserPromptSubmit' or event.get('agent_id'):
            return
        if signal(event.get('prompt')):
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
                "additionalContext": "可能涉及协作纠正。先处理当前请求，仅明确可复用时按 self-improvement 判断。信号本身不授权记录或改配置。"}}))
    except (ValueError, OSError, RecursionError):
        return


if __name__ == '__main__':
    main()
