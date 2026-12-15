# Codex Config

这是我在 2026 年 12 月 15 日与 Codex 讨论后整理的一套个人配置备份。

目前仍处于调试阶段，部分设置和工作流还有待实际使用验证。

将它公开保存在这里，方便日后回顾、恢复和迭代。
也希望未来的自己再看到这份配置时，能够从当时的思考中获得一些启发，
在此基础上不断完善。

如果恰好对其他人有所帮助，那就更好了。

## 文件与恢复位置

| 文件 | 内容 | 恢复位置 |
| --- | --- | --- |
| [config.toml](config.toml) | 模型、界面、插件和代理设置 | 合并到 ~/.codex/config.toml |
| [AGENTS.md](AGENTS.md) | 全局指令 | ~/.codex/AGENTS.md |
| [keybindings.json](keybindings.json) | 听写快捷键 | ~/.codex/keybindings.json |
| [agents/](agents/) | 四个自定义代理 | ~/.codex/agents/ |
| [skills/](skills/) | learning 和 project-workflow | ~/.agents/skills/ |

## 恢复时提醒自己

先备份目标机器的现有配置，再逐项合并。保留目标机器的项目授权、插件来源、通知命令和 MCP 服务配置。模型与插件是否可用取决于当时的环境。重启后检查快捷键、代理和 Skills。

当时启用了 Memory，关闭了 Hooks。备份只包含开关，账号、记忆内容和会话记录都留在本机。archify、grilling 和 context-history 当时已停用，未收录。如果新环境中装有这三个 Skills，记得核对启用状态。
