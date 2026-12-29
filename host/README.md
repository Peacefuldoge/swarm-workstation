# 联合协作

工作台管理角色、收件箱和协作图。每次模型调用都通过 Bridge Engine 创建任务。主控负责分工与汇总，可以和其他成员使用不同的客户端，也可以全部选择 DeepSeek Harness。无需打开 Codex 对话。

## 启动

使用 Node.js 22.16+ 和 Git。将两个仓库放在同级目录，并切换到两个仓库的 `feature/federated-workstation` 分支。只加载可信的 Bridge 代码与客户端配置。从 Workstation 仓库根目录执行以下命令。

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

## 消息、成本与边界

- 选择一名主控和 2–4 名成员。主控分工后，成员并行回复，工作台在每轮结束时把消息按收件人地址投递。下一轮仅唤回有消息的成员。由运行时绑定发件人，禁止自发自收、重复或未知地址。最终只把各成员最新报告和分工交给主控。报告可能引用同伴消息。
- 成员返回 `{"report":"结论","messages":[{"to":"M2","text":"请核算"}]}`。第三轮必须停止发信。每批最多 14 次外层模型回合，客户端内部可能另有调用。无效格式或执行失败将停止汇总并请求取消其他回合。取消不退还已用额度。
- 每回合使用新的临时目录和会话，靠分工、上一份报告和新消息传递上下文。当前仅用于文字任务，不共享项目或工作树。工作台拒绝 ACP 审批请求，但无法禁止客户端自主调用已授权的工具。临时目录不是系统沙箱。请只使用可信客户端，避免输入机密。非空临时目录会保留。
- 本机页面显示定向消息和报告。仅在内存中保留当前批次，新批次替换上次回放，退出后不恢复。不要分享页面地址。原 Codex 原生会话与单独启动的 Bridge MCP 任务不会自动导入，也无法直接寻址厂商内部未暴露的子成员。

## 离线测试

在仓库根目录运行 `node --test tests/host.test.mjs`。测试使用模拟的本机 HTTP 服务与独立 ACP 进程。浏览器测试另需 Bridge 的开发依赖，设置 `SWARM_BRIDGE_HOME` 和 `CHROMIUM_EXECUTABLE` 后运行 `node tests/host-ui.mjs`。
