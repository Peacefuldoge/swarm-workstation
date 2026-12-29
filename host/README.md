# 联合协作

工作台管理角色、收件箱和协作图。Bridge 的常驻会话模块管理 ACP 进程和 Codex app-server 线程，本机 HTTP 模型由工作台维护独立对话历史。主控负责分工与汇总，也可以全部选择 DeepSeek Harness。

## 启动

使用 Node.js 22.16+ 和 Git。将两个仓库放在同级目录，并切换到两个仓库的 `release/v0.2.0` 分支。只加载可信的 Bridge 代码与客户端配置。从 Workstation 仓库根目录执行以下命令。

```powershell
npm.cmd --prefix ../swarm-bridge ci --omit=dev --ignore-scripts
node host/server.mjs
```

如果 Bridge 位于其他目录，先将 `SWARM_BRIDGE_HOME` 设为其绝对路径，或者把路径单独一行写入不入库的 `.swarm-local/bridge-path`。在对应 Bridge 目录安装依赖。

打开终端打印的私有地址。逐行选择客户端、点击「检测模型」、选择模型和思考强度，然后填写共同目标并点击「开始协作」。模型检测不提交推理任务，ACP 客户端会初始化空会话，可能写入自己的配置或日志。模型改变后重新查询可用档位，开始后该批次使用固定配置。Ctrl+C 退出。

## 客户端

| 来源 | 发现方式与限制 |
| --- | --- |
| DeepSeek Harness | Windows 优先使用已安装桌面版的 CLI，其次检查用户目录下 Work/deepseek-harness 构建产物。可用 `SWARM_DSH_BIN` 指向已安装的 CLI 的 lib/bin.js。通过 ACP 列举模型和强度。 |
| Antigravity | 沿用 Bridge 的 agy 查找和登录方式，通过 ACP 获取选项。 |
| Codex | 读取 CODEX_HOME 或 ~/.codex 下的 models_cache.json，缓存不能保证实时权限或额度。 |
| Qwen 等本机模型 | 默认使用 http://127.0.0.1:11434/v1。要求无需认证的 GET /models 和 POST /chat/completions，支持非流式文本及 JSON 格式指令。 |
| 其他 ACP | 将 `SWARM_BRIDGE_CONFIG` 指向 Bridge 配置文件，使用 agents 登记可信程序。客户端需通过 configOptions 公布模型。 |

例如，本机在端口 8000 部署了兼容服务，可在启动前设置以下变量。

```powershell
$env:SWARM_LOCAL_URL = 'http://127.0.0.1:8000/v1'
```

通常模型列表不含思考档位，默认不传。仅当服务明确支持 reasoning_effort 时，可设置 `SWARM_LOCAL_EFFORTS` 为 JSON 对象，例如 `{"my-model":["low","high"]}`，键必须与服务返回的模型 ID 相同。服务是否采纳由后端决定。工作台只连接回环地址，不跟随重定向。请自行核实服务是否将请求转发到云端。

检测到模型只代表客户端公布了该选项。使用桌面账户时，若默认的 deepseek-official 提示 API key 缺失，请在下拉菜单选择已登录的 deepseek-account 模型。Windows 桌面版 CLI 路径可能随升级变化。

## 消息、成本与边界

- 选择一名主控和 2–4 名成员。一个成员返回完整回复后立即路由，无需等齐其他人。忙碌的收件人先排队，空闲后合并处理积压消息，同一会话不并发。已处理表示收件人返回有效报告并成功保存。页面通过 SSE 收到更新通知，定时刷新作为后备。
- 成员返回 `{"report":"结论","messages":[{"to":"M2","text":"请核算"}]}`。运行时绑定发件人，每次回复向每位同伴最多发一条。每名成员最多处理 3 次，最后一次停止发信。单次完整批次最多 14 次外层模型调用，重试与客户端内部调用另计。无法投递或格式错误时停止汇总。主控只接收最新报告，报告可能引用同伴消息。
- 当前仅用于文字任务。每个外部客户端在本批次使用独立临时目录，结束、暂停或取消后关闭会话，非空目录保留。拒绝 ACP 审批请求，Codex 采用只读线程。临时目录不能限制客户端已授权的工具。仅使用可信客户端，不输入机密。无法直接寻址厂商未暴露的内部子成员。

## 持久化与恢复

工作台默认在仓库下的 `.swarm-local/tasks.sqlite` 保存目标、模型配置、收件箱、报告、消息事件和最终结果。记录明文保存，不自动过期。请保护好文件和访问地址。一个数据库只允许一个工作台负责调度，旁边的 owner.sqlite 文件用于加锁。

「暂停并保存」或 Ctrl+C 后，可在任务记录里继续。崩溃后重启会将未完成批次标为暂停，不自动调用模型。恢复时重新检测原模型并建立新会话，按原分工、上一份报告和未确认消息继续。已经确认的报告不会重新执行。中断的外部请求可能重复执行或计费，厂商内部上下文不会跨进程恢复。「取消」保留回放并终止任务。

要同时归档独立 Bridge 任务，给两个进程配置相同的 `SWARM_DB` 绝对路径。例如在工作台根目录设置以下变量，并让独立 Bridge 进程继承该变量。

```powershell
$env:SWARM_DB = Join-Path (Get-Location) '.swarm-local/tasks.sqlite'
```

Bridge 的 serve、run 和 mcp 模式仅保存公开视图的只读快照，包含公开标题、成员关系与状态摘要，不含原始提示词和模型输出。独立进程异常中断时可能只保留最后一次快照。该类记录只能回放。Codex 原生技能仍使用自身的本地会话记录。

## 离线测试

在仓库根目录运行 `node --test tests/host.test.mjs`。测试使用模拟的本机 HTTP 服务与独立 ACP 进程。浏览器测试另需 Bridge 的开发依赖，设置 `SWARM_BRIDGE_HOME` 和 `CHROMIUM_EXECUTABLE` 后运行 `node tests/host-ui.mjs`。

## 可选真实联调

确认三家客户端均登录且有额度，再运行 `node tests/live-team.mjs --live`。脚本使用随机整数验证 DeepSeek 分工和汇总、Antigravity 到 Codex 的消息、Codex 的回复以及各角色会话复用。会产生实际调用，使用独立的 `.swarm-local/live.sqlite`。
