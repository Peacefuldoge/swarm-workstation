# v0.5.0 原生对话联调记录

以工作台 `a917839` 为基线。DeepSeek Harness 与 Antigravity 使用真实 ACP 会话，Codex 使用真实 `codex exec` 会话。测试程序发送自然语言目标、指定允许的文件范围和两名不同厂商的成员，要求主控先读代码再编排。每次主控都通过 MCP 读取目录和 `tools/validate_metrics.py`，自行提交分工、依赖和测试路径，并轮询工作台。没有准备 task.json。

| 原生主控 | M1 实现 → M2 测试 | 功能 | 测试 | 验收提交 |
| --- | --- | --- | ---: | --- |
| DeepSeek Harness | Antigravity → Codex | [按固定顺序格式化五项统计](../tools/format_metrics.py) | 18 | `1f9776f3` |
| Antigravity | Codex → DeepSeek | [两个快照的有符号差值](../tools/compare_metrics.py) | 13 | `c67cd775` |
| Codex | DeepSeek → Antigravity | [汇总多个独立批次](../tools/merge_metrics.py) | 25 | `996d0a3c` |

每项任务在独立工作树交付，测试通过后，由主控厂商的新会话审查实际提交。前两项首轮合并。第三项在前两轮测试通过后仍被审查退回，涉及异常分行、输出警告和超长整数求和。两位成员分别返工两次。第三次候选通过测试和审查，专用分支快进到同一提交。三个验收提交均已保留在发行分支历史中。

## 验证范围

- 测试使用已登录客户端及其真实工具调用。使用按会话加载的 MCP 配置，在命令行完成，未逐一操作桌面图形界面。测试中的工作台禁用自动弹窗。注册路径用隔离配置和配置解析器验证。
- [原生工具离线测试](../tests/native.test.mjs)覆盖 MCP 协议、仓库匹配、越界读取、无需传入分工的纯目标模式、真实 Git 与本地网页状态一致性。模型由测试替身提供。浏览器交互另由 tests/host-ui.mjs 验证。
- 未提交客户端账号、SQLite、工具授权或临时配置。分支仅保存代码、测试和文档。

## 复现

从已安装 v0.5.0 的工作台根目录运行。只对可信的干净旧版目标执行。安装 Git、Python 3.10+ 和三个已登录客户端。以下测试会消耗模型额度，给指定工具本次任务的调用权限，真实生成提交、测试和运行代码。独立工作树保留在目标仓库同级目录。

```sh
git clone --branch release/v0.4.0 https://github.com/Peacefuldoge/swarm-workstation.git ../native-demo
node tests/native-live.mjs deepseek --live ../native-demo
node tests/native-live.mjs antigravity --live ../native-demo
node tests/native-live.mjs codex --live ../native-demo
```

日常使用参见[原生对话](../host/README.md#原生对话)。首次运行时检查工作台绑定的根目录、范围和客户端。真实模型的选择和返工次数会变化。
