# v0.4.0 三方协作验证

目标是在 [v0.3.0 的统计导出](code-validation.md) 上增加 Python 离线校验工具。采用[动态计划](../examples/validate-metrics.json)，要求实现与测试分别由两家厂商负责，测试作者先接收实现。人数下限为 2，上限为 3。计划给出了依赖要求，具体节点、分工和依赖边由主控生成。

| 主控 | 实际生成的依赖顺序 | 真实执行范围 |
| --- | --- | --- |
| DeepSeek Harness · deepseek-flash | Antigravity → Codex | 探索、分工、开发、暂停、恢复、测试、审查、返工与合并 |
| Antigravity · gemini-4-neon | Codex → DeepSeek | 探索和规划，按计划暂停 |
| Codex · gpt-6.3-astra | Antigravity → DeepSeek | 探索和规划，按计划暂停 |

三次均从 Git 目录选读了 `host/metrics.mjs` 和 `tests/metrics.test.mjs`。客户端公布的模型可能随账户与版本变化。三次运行使用独立本地数据库，未上传会话。

## 完整批次

1. 在基线 `9c6c4aa` 上，Antigravity 提交 [tools/validate_metrics.py](../tools/validate_metrics.py)（`98f5ce4`）。Codex 收到实现文件，提交 [17 项 unittest 测试](../tests/test_validate_metrics.py)（`a89004d`）。
2. 使用 `--pause-after work` 暂停并退出。用 `--resume` 读取 SQLite 和独立工作树，沿用两个原始提交。
3. 首次候选 `3ca495e2` 测试失败。日志过滤器误改了 Python 测试里的关键字参数。DeepSeek 拒绝合并，Codex 在 `a600ebf` 只改了测试文件。Bridge 随后将源码交付与日志过滤分开，并加入回归测试。
4. 第二次候选 `238582c8` 通过 17 项测试。DeepSeek 在新会话批准同一提交，集成分支快进到该提交。该提交和两个成员的历史均保留在此版本中。

在工作台根目录离线核对交付内容及测试结果。

```sh
git log --graph --oneline 9c6c4aa..238582c8
git diff --stat 9c6c4aa 238582c8
python -m unittest discover -s tests -p test_validate_metrics.py
```

## 其他验证

- Workstation 的 `tests/code.test.mjs` 使用模拟模型、真实 SQLite 和 Git，校验三节点依赖、规划后、交付后、测试后和审查后分别重启，以及无效审查意见的恢复。
- Bridge 的 `test/runners.test.js` 用真实 Node、Python、Rust 工具链运行混合项目，另测 Rust 失败、Python 零测试时阻止通过。在 Bridge 根目录准备好本机工具链后，PowerShell 可执行以下命令。

```powershell
$env:SWARM_TEST_LANGUAGES = '1'
node --test test/runners.test.js
```

重做真实联调会产生模型费用。请按 [README](../README.md#自动规划开发和续作) 准备独立旧版仓库，避免在已经实现校验器的版本上重复开发。
