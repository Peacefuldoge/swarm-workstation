# v0.3.0 代码协作验收

在 Windows 和 Node.js 26.14.0 上，以 Workstation 的 `b37110a` 为基线，使用 [metrics 计划](../examples/metrics.json) 交付统计模块。主控为 DeepSeek Harness 的 deepseek-flash，实现由 Antigravity 的 gemini-4-neon 负责，测试由 Codex 的 gpt-6.3-astra 负责。三个客户端使用真实模型。模型输出文件，Bridge 在不同 Git 工作树写入并提交。

| 阶段 | 提交 | 结果 |
| --- | --- | --- |
| 首版实现与独立测试 | `56e0a00`、`dbf4e75` | 首次集成通过 12 项测试和审查 |
| 增加待确认消息统计验收 | `41c6241` | 计划中的追加要求生效。新测试检测到缺失 pending 字段，审查退回实现作者 |
| 修复与复测 | `3f14eae` | 保留测试，新增待确认消息判断，覆盖 ack 为 0 和历史消息无 messageId 等情况 |
| 最终集成 | `f798243` | 20 项测试通过，新会话审查通过，专用分支快进到该提交 |

后续由工作台接入下载接口和浏览器按钮。浏览器测试检查下载文件名、五个数值和字段集合。三个客户端没有直接获得仓库 shell 权限。测试结果只说明该小型 Node 任务链路可用，不能推断任意工程均可无人值守交付。

## 离线验证

在已安装配套 Bridge 的 Workstation 根目录运行以下命令。Git 流程测试使用临时仓库，不调用模型。

```sh
node --test tests/code.test.mjs tests/metrics.test.mjs tests/host.test.mjs
```

验证范围包括文件越界、文件重复分配、测试失败、审查版本不一致、集成工作树出现手工修改、返工后重新测试以及原始分支保持不变。真实模型复现请参阅[代码协作与合并](../README.md#代码协作与合并)，可能消耗额度。
