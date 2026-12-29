# Swarm Workstation · 蜂群工作台

## v0.5.0 联合工作台

代码任务可自动规划 1–8 名成员，文字协作可选 2–4 名成员。DeepSeek Harness、Antigravity、Codex 和本机兼容模型都可以担任主控。每个角色在当前批次复用一个会话，收到消息后独立工作。协作图实时显示投递和处理状态，SQLite 保留任务与回放。无需先打开 Codex 对话。

### 安装和启动

需要 Git、Node.js 22.16 或更高版本（含 npm 和内置 node:sqlite）、现代浏览器，以及所选模型的客户端和使用权限。两仓库的版本分支需配套使用。在空的父目录运行以下命令。Windows PowerShell 若限制 npm 脚本，可用 npm.cmd。

```sh
git clone --branch release/v0.5.0 https://github.com/Peacefuldoge/swarm-bridge.git
git clone --branch release/v0.5.0 https://github.com/Peacefuldoge/swarm-workstation.git
cd swarm-bridge
npm ci --omit=dev --ignore-scripts
cd ../swarm-workstation
node host/server.mjs
```

最后一条命令用于独立网页模式，走原生对话时可跳过。在浏览器打开终端打印的私有地址，逐行点击「检测模型」，选择模型和思考强度，输入共同目标后启动。再次启动只需在工作台目录执行 `node host/server.mjs`。按 Ctrl+C 结束服务。两仓库不相邻时，把 `SWARM_BRIDGE_HOME` 设为 Bridge 仓库的绝对路径。

| 客户端 | 准备工作 |
| --- | --- |
| DeepSeek | 安装并登录 DeepSeek Harness，选择可用的账户模型。API 模型另需配置密钥。 |
| Antigravity | 安装支持 ACP 的 agy CLI 并执行 `agy login`。 |
| Codex | 安装支持 `codex app-server --stdio` 的 CLI，运行 `codex login` 并先启动一次 Codex 生成模型缓存。 |
| 本机 Qwen 等 | 启动兼容 OpenAI 的本机服务，默认连接 http://127.0.0.1:11434/v1。 |

默认数据库为 `.swarm-local/tasks.sqlite`，含明文任务、消息和结果。不要上传或共享。重启后从「任务记录」选择暂停的任务，点击「从检查点继续」。未确认的请求可能再次计费。独立运行的 Bridge 可通过同一个绝对路径 `SWARM_DB` 保存只读快照。[客户端设置、历史记录和验证方法](host/README.md)

### 直接在原生对话中启动蜂群

安装依赖后，从 Workstation 根目录运行所需客户端的注册命令。下面以工作台仓库自身为目标。开发其他项目时在命令后加 `--root "D:\Projects\MyProject"`，并在客户端中打开同一个项目。

| 原生客户端 | 注册命令 |
| --- | --- |
| DeepSeek Harness 桌面版 | `node host/chat.mjs deepseek --register` |
| Antigravity | `node host/chat.mjs antigravity --register` |
| Codex | `node host/chat.mjs codex --register` |

每条命令会更新相应客户端的用户级 workstation 绑定。DeepSeek 会先备份桌面版插件配置。可把 `--register` 换成 `--config` 预览连接。切换目标仓库时重新注册。默认范围是仓库内允许的文本路径，可用 `--scope src --scope tests --max-members 3` 缩小授权并限制人数。

重新打开对应客户端，在目标仓库的新对话里发送这样的请求。

> 用 Workstation 启动蜂群。先探索当前仓库，为统计导出增加 CSV 支持。最多两名成员，分别负责实现和独立测试。打开工作台，测试和审查通过后合入专用分支，给我提交号。

无需写 task.json 或另开工作台服务。主控通过 MCP 选读文件并分工，也可只传目标，由同一厂商的新会话完成规划。Workstation 自动打开本机协作图，跟踪依赖、测试、审查和返工。原生对话可以继续询问进度、重新打开面板，或要求从断点续作。请保持会话运行，按客户端提示核对工具权限。开发会调用其他厂商并在本机执行生成的测试，只授权可共享的可信代码。

[原生连接、作用域与恢复](host/README.md#原生对话) · [三个真实主控的完整开发记录](docs/validation-v0.5.md)

### 三个新统计工具

从工作台根目录执行 `python -m tools.format_metrics` 可将一个 JSON 转成五行文本。`python -m tools.compare_metrics` 读取两行 JSON，计算后一批减前一批的差值。`python -m tools.merge_metrics` 按行读取互不重叠的批次，输出逐字段合计。均从标准输入读取，非法输入返回 `INVALID` 和退出码 1。

### 用独立工作台切换主控

在 Workstation 根目录任选一条命令，同一个数据库只启动一个服务。Workstation 负责调度、Git 和状态保存。所选客户端负责规划和审查，文字模式可在页面切换。DeepSeek Harness 与 Antigravity 经 ACP 连接，Codex 经 app-server 连接，工作台自动启动这些连接。

| 主控 | 文字协作 | 代码协作（先准备下方示例仓库） |
| --- | --- | --- |
| DeepSeek Harness | `node host/server.mjs --lead deepseek` | `node host/server.mjs --code examples/validate-metrics.json ../validator-demo --lead deepseek --max-members 3` |
| Antigravity | `node host/server.mjs --lead antigravity` | `node host/server.mjs --code examples/validate-metrics.json ../validator-demo --lead antigravity --max-members 3` |
| Codex | `node host/server.mjs --lead codex` | `node host/server.mjs --code examples/validate-metrics.json ../validator-demo --lead codex --max-members 3` |

### 自动规划、开发和续作

准备一个已有提交的可信 Git 仓库，配置提交姓名和邮箱，确保可写入仓库及同级目录。建议 Node.js 26。下面的[示例计划](examples/validate-metrics.json)需要三个客户端都已登录、DeepSeek 账户模型可用和 Python 3.10+。模型调用会消耗额度。新版已经包含校验工具，请用旧版作为开发目标。

```sh
git clone --branch release/v0.3.0 https://github.com/Peacefuldoge/swarm-workstation.git ../validator-demo
```

运行上表中的一条代码协作命令，在浏览器核对仓库、目标和授权范围后确认。也可以关闭服务，在终端直接运行。以下示例在两名或三名成员交付后暂停，使用输出的任务 ID 继续。

```sh
node host/code.mjs --apply examples/validate-metrics.json ../validator-demo --lead deepseek --max-members 3 --pause-after work
node host/code.mjs --resume TASK_ID
```

自定义计划时写明目标、候选客户端和可读写路径 `scope`。主控查看 Git 目录，自选相关文件，决定人数、分工和依赖。页面展示依赖图。成员在独立工作树提交，上游交付后立即解锁下游。Bridge 根据计划中的测试文件选择 Node、Python unittest 或 Rust Cargo，可混合执行。独立会话审查差异和测试结果，问题交回原作者修复。通过后快进合入专用 `swarm/…` 分支，保留原分支，不自动推送。

`--plan-only` 可先查看规划并暂停。授权目录中的内容可能发送给多家厂商，生成的测试会在本机执行。请使用可信项目和隔离环境。[计划字段、工具链与断点限制](host/README.md#代码交付)

### 离线校验协作统计

在 PowerShell 中执行 `Get-Content -Raw ./swarm-metrics.json | python tools/validate_metrics.py`。工具只输出 `OK` 或 `INVALID`，退出码分别为 0 和 1。它检查字段集合、重复键、非负整数及消息数约束。[三方开发、断点续作与返工记录](docs/validation-v0.4.md)

### 导出协作统计

选择当前批次或历史记录，点击「导出协作统计 · JSON」。导出的五项数值分别为成员数、累计会话数、有效消息数、成员间消息数、待确认消息数。文件不含消息正文、成员名称或项目路径。

统计模块和对应测试由三方真实联调产生。[查看开发、退回和复测记录](docs/code-validation.md)

## Codex 原生技能（可单独使用）

在 Codex 里运行多智能体任务，并在对话右侧查看谁在做什么、哪些成员交换了消息、哪些任务需要返工。一个 `native-swarm` 技能目录同时包含协作规则和本机工作台，无需安装 Swarm 插件。

**[安装技能](#安装) · [试用演示](#先看演示) · [使用与排查](docs/guide.md) · [下载 v0.1.0 源码包](https://github.com/Peacefuldoge/swarm-workstation/archive/refs/tags/v0.1.0.zip)**

![合成数据演示，四名成员的协作图、双向消息和最近交付](docs/preview.png)

*上图来自仓库内的合成演示，未使用真实用户会话。*

## 安装

**在 Codex 对话里发送下面这句话。** 已经有同名技能时，先按[更新说明](docs/guide.md#更新与卸载)处理。

```text
请使用 $skill-installer 从 https://github.com/Peacefuldoge/swarm-workstation/tree/v0.1.0/native-swarm 安装 native-swarm 技能和随附的蜂群工作台。
```

安装后在新对话里发送一条小任务，确认分工与工作台都能使用。

```text
$native-swarm 打开蜂群工作台。请两名成员分别计算 [2, 5, 5, 8] 的平均数和中位数，直接交换结果并复核，最后汇总。不修改项目文件。
```

预期两个数都是 5。点成员可以看职责与进度，点连线可以看双方消息，切换到「工作流」可查看执行区间和交接阶段。只想回看历史时，在原对话里说「打开蜂群工作台」，无需发起新任务。

### 离线安装

下载并解压[源码包](https://github.com/Peacefuldoge/swarm-workstation/archive/refs/tags/v0.1.0.zip)，在包含 `install.py` 的目录执行以下命令。需要 Python 3.10 或更高版本，安装过程不联网。

```sh
python install.py
```

如果拿到的是只含技能的 ZIP，解压后将整个 `native-swarm` 文件夹复制到 `~/.codex/skills/`。设置了 `CODEX_HOME` 时使用其下的 `skills/`。确认目录层级为 `skills/native-swarm/SKILL.md`。以上安装方式任选一种即可。

## 先看演示

解压源码后运行以下命令，打开终端打印的本机地址。演示只使用虚构的「表格导入」任务，无需 Codex 账号，不读取会话，也不调用模型。结束时按 Ctrl+C 或在「⋯」中停止服务。

```sh
python demo.py
```

如果电脑上的 Python 命令为 `python3` 或 `py -3`，请相应替换。技能运行、安装和演示只需 Python 标准库，开发者的浏览器测试另需 Playwright。

## 能做什么

| 入口 | 用途 |
| --- | --- |
| 原生协作 | 任务拆分、成员直连、独立复核、版本变更后重新验收。 |
| 协作图 | 查看角色、职责、状态、交付摘要与消息方向。 |
| 消息 | 按成员或双方关系筛选，区分公开内容、摘要和仅有收发记录的消息。 |
| 工作流 | 按时间回放交接、阻塞、恢复和唤回过程，或跟随最新批次。 |

## 运行边界

- 多智能体协作需要当前 Codex 会话提供原生子智能体工具和相应授权。技能无法为客户端新增权限。
- 内嵌工作台需要支持右侧浏览器的 Codex 桌面环境、可读取的本地会话记录和 Python 3.10+。以 Windows 桌面端为验证环境，其他客户端的记录格式和界面能力可能不同。
- 工作台按需启动，只监听 `127.0.0.1`。可见时约每 2 秒检查一次本地增量，记录落盘可能稍有延迟。连续 10 分钟没有访问会退出。
- 受保护正文保持不可见。请勿分享临时访问地址、真实会话文件或包含敏感内容的截图。详见[数据与隐私](docs/guide.md#数据与隐私)。

这是独立的社区项目。协作由 Codex 原生能力执行，视窗用于观察和回放。
