---
name: self-improvement
description: 用户纠正可复用的协作方式、明确要求记住协作偏好或要求回顾协作经验时使用。只处理表达、讲解、汇报和执行方式。排除普通质疑、一次性要求与事实更正。
---

# 协作改进

## 1. 判断并定位原因

先解决当前问题。有无 Hook 都按用户原意判断。“再想想”要求复核，“这次简短些”只适用当次，公式纠错属于任务本身。Hook 命中、引用他人原话、模型推断都不能代表用户授权。只处理用户明确表达、可以复用的协作反馈。用户禁止保存、涉及敏感信息或范围不明就不记。

在本技能目录运行 `python -I scripts/collab.py review`。按含义复用 key，对照已有规则，区分缺少规则 missing、未执行 execution、规则冲突 conflict、上下文遗漏 context 和证据不足 unclear。归因是待核实的判断。优先修复触发条件、消除冲突或删除冗余，避免添加同义规则。

## 2. 记录和提议

用 Python 3.9+ 运行 [collab.py](scripts/collab.py)，仅在触发时读取。库为 ~/.codex/learnings/collab.jsonl，首次记录才创建，不进项目、不上传。不可写时说明未保存。仅记简短脱敏要求，不存原话、项目私有事实、学习内容、身份、路径或凭据。不主动写 Memory。用户明确要求记住时遵守宿主 Memory 规则，已保存的偏好只以语义 key 关联，note 用“见用户明确记忆”。

下面是命令示例，不能作为真实反馈执行。每个独立目标用一个匿名 task，每次独立纠正用一个 event。延续任务复用 task，重试、转述同一反馈沿用 event。不要用会话 ID 代替任务。

`python -I scripts/collab.py add report-order t20261215a c01 "正式汇报先列变化" --cause execution`

同一主题最近 30 个本地自然日内至少 3 次且跨至少 2 个任务，或用户明确要求记住（add 加 --remember），才从 collecting 转为 pending。只在刚达标、观察期复发或用户要求时提出。超过 30 个活跃主题或主动回顾时，核对过时和同义项，按原日期和事件去重，无法确认就保留分开。review --history 显示各主题最近结果。

## 3. 修改、观察和回退

- 提议时列出原因、应当和不应触发的例子、最小 diff、验证和回退方法。先看配置或脚本，再看 learning 或 project-workflow，最后考虑 AGENTS.md。等待批准，不自动启用 Hooks、改规则或撤销设置。
- 获批后备份、实施并做功能测试。通过后才执行 `python -I scripts/collab.py close report-order observing "汇报模板已改，观察下次正式汇报"`。旧 promoted 记录按 observing 读取。测试失败不标记已落实。
- 在后续同类真实任务有可核实效果时，才用 close KEY verified "脱敏证据"。没有新反馈本身不足以验证效果。观察中同类纠正重现会标为 recurrence，先分析差距，不能直接通过。调整获批并复测后重新 observing，获批回退且验证后用 reverted。确认过时或放弃用 retired，只改变记录状态。关闭后再出现的纠正重新计数。
