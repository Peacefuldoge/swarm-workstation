# v0.7.0 原生桌面验收

2026-12-30 在 Windows 的同一工作台仓库进行，基线为 `5b7306e`。三个桌面主控分别收到自然语言开发要求。为固定跨厂商交接，每批指定两名成员，M2 依赖 M1。主控探索校验器，调用 Workstation 调度，成员分别提交实现和单元测试。三批都通过 Python 测试和独立审查，首次集成成功。发布分支保留原始历史。

| 主控 | 实现 → 测试 | 模块 | 新用例 | 集成提交 |
| --- | --- | --- | ---: | --- |
| DeepSeek Harness | Codex → Antigravity | metrics_tsv | 11 | `0d9c6c69` |
| Antigravity | Codex → DeepSeek | metrics_load | 18 | `b81f3115` |
| Codex | DeepSeek → Antigravity | metrics_nonpeer | 9 | `2455040f` |

## 从对话发起到面板核对

DeepSeek 和 Antigravity 直接在原生输入框发送要求。Codex 通过桌面应用的新对话接口创建项目线程。任务均由真实的 workstation MCP 工具执行。

已启动的 Codex 和 Antigravity MCP 进程仍返回旧版摘要。为保留会话，使用本版 host/preview.mjs 只读连接相应任务库，在原生界面核对完成后的真实记录。该步骤验证新版显示，未验证旧进程自动切换新版或三个客户端在运行中全程自动刷新。

- DeepSeek 在原生 HTML 文档预览看到重新生成的协作图、集成提交 0d9c6c69 和 18 个工作流事件。文档无脚本。
- Antigravity 在内置浏览器看到协作图和一条直接通信，点击交付后核对了 b81f3115 与审查通过状态。
- Codex 已向任务线程请求打开新版地址。在当前 Codex 对话内置浏览器核对同一批次，看到 3 名成员、5 条消息、1 条直接通信。点击交付后核对了 2455040f、Python 测试和审查通过状态。

## 回归

按 [上一版回归步骤](validation-v0.6.md#回归测试) 执行。工作台 Node 40 项、Python 168 项、Bridge 64 项通过。Chrome 自动化另验证侧栏更新、消息筛选、工作流、回放、交付页、静态文档及模拟 MCP App 宿主。
