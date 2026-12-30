# Swarm Workstation · 蜂群工作台

## v0.9.0 在原生对话右侧跟踪蜂群

从 DeepSeek Harness、Antigravity 或 Codex 对话中发起开发。主控探索当前仓库、决定 1–8 名成员及文件分工。Workstation 调度独立工作树，执行测试、审查和返工，最后合入本地专用分支。可在授权目录中的不同仓库间切换，无需逐个注册。

### 新用户在新机器上安装

以下命令在 Windows PowerShell 中运行。本版三客户端桌面联调使用 Windows。先准备一个专门存放**可信 Git 项目**的目录。下面使用 `$HOME\Work`。如果日常项目放在别处，将后续的 `$projects` 改为那个目录。不要授权整块磁盘或包含敏感项目的上级目录。

1. 安装 Git、Node.js 和 npm。Node.js 至少 22.16，建议 26，使用内置 SQLite。Git 需支持目标仓库的对象格式和 worktree。用下面命令核对版本和提交身份。若姓名或邮箱为空，用你自己的信息在目标仓库配置 `git config user.name` 和 `git config user.email`。

```powershell
git --version
node --version
npm.cmd --version
git config --get user.name
git config --get user.email
```

2. 安装至少两款客户端并登录，主控和成员各需一款。复现三方协作需全部安装。

| 客户端 | 准备工作 |
| --- | --- |
| DeepSeek Harness | 安装桌面版，启动并登录一次以创建 desktop 配置。后台使用支持 ACP 的客户端，默认账户模型 deepseek-flash。 |
| Antigravity | 安装桌面版和支持 ACP、MCP 的 agy CLI，运行 `agy login`。 |
| Codex | 安装桌面版和支持 app-server、MCP 的 Codex CLI，运行 `codex login`，启动一次刷新模型缓存。 |

3. 首次安装时将两个仓库克隆到同一父目录。只有 Bridge 需安装 npm 依赖，工作台直接读取相邻的 Bridge。保持这两个目录和 Node 可执行文件路径稳定。

```powershell
$projects = Join-Path $HOME 'Work'
New-Item -ItemType Directory -Force $projects | Out-Null
Set-Location $projects
git clone --branch release/v0.9.0 https://github.com/Peacefuldoge/swarm-bridge.git
git clone --branch release/v0.9.0 https://github.com/Peacefuldoge/swarm-workstation.git
Set-Location swarm-bridge
npm.cmd ci --omit=dev --ignore-scripts
Set-Location ../swarm-workstation
```

4. 先保存工作，完全退出要注册的客户端。按需选择以下命令。它们会更新用户级同名 `workstation` 配置。`--config` 只打印 MCP 配置，不安装插件。

```powershell
node host/chat.mjs deepseek --register --allow-dir "$projects"
node host/chat.mjs antigravity --register --allow-dir "$projects"
node host/chat.mjs codex --register --allow-dir "$projects"
```

DeepSeek 的注册命令还会使用自带的 `dsh plugin --profile desktop add` 将本仓库的 `host/dsh-workstation` 链接到桌面配置，并在修改 MCP 配置时备份原 YAML。请保持可信的工作台目录和插件路径稳定。仅关闭窗口可能仍驻留托盘，使用「应用 → 退出」后再打开。升级自 v0.8 或更早版本的 DeepSeek 也需运行一次注册。安装器若报告其他插件版本冲突，应先核对其兼容版本。

多个项目目录可以在一条命令中重复加 `--allow-dir`。省略时只授权当前目录及其子目录。仍可用 `--root D:\Code\OneRepo` 固定到单仓库。用 `--scope src --scope tests` 限制每个仓库中可读写的相对路径，用 `--max-members 3` 限制成员数。默认上限 4 人。

5. 打开已注册客户端，选择一个已有提交、可创建同级工作树的项目，在新对话中验证连接。可以用刚克隆的工作台。先试只读请求。

> 用 workstation 的 swarm_explore 识别当前 Git 项目，只报告根目录、基线和可用成员，不启动开发。

换一个已授权的项目再试一次，返回的根目录应随对话改变。客户端提供唯一工作区时可直接识别。否则原生助手会从本次会话取得项目路径。没有明确路径时会停止，避免误用上一个项目。

### 第一次开发与原生进度

> 用 Workstation 启动蜂群。探索当前项目，为统计校验器增加 JSON 批量检查功能。最多两名成员，分别负责实现和测试。持续跟踪测试、审查和返工，合并到专用分支后报告提交号。

按界面提示检查本次工具权限。无需手写 task.json 或提前启动网页服务。真实调用消耗模型额度，授权范围内的代码会发给相应厂商，生成的测试会在本机运行，请使用隔离环境。仅把通过审查的提交快进合入 `swarm/…`，不会自行更新原分支或推送。

在已注册客户端的**前台新对话**启动或继续任务，工作台会请求在原生界面打开。无需点击链接，不会在等待期间启动系统浏览器。首次工具授权与本地地址访问仍由客户端控制。

| 客户端 | 打开方式与条件 |
| --- | --- |
| DeepSeek Harness | 桌面插件监听当前会话的 Workstation 工具结果，直接展开右侧浏览器。在同一会话重开同一任务会复用标签。实测桌面版 0.4.0-rc.2。 |
| Antigravity | 主控调用内置浏览器显示右侧工作台。若出现访问本机地址的提示，核对目标后按客户端要求授权。 |
| Codex | 主控通过 `open_in_codex` 在当前对话右侧展示。隐藏对话可能排队，切回该对话才能显示。 |

三端使用同一只读界面。**协作图**展示主控、成员、模型和直接通信，点击节点或连线可以查看详情。**消息**可以按双方筛选。**工作流**可以回放执行过程，点击「最新」返回实时位置。**交付**展示任务依赖、提交、测试、审查和合并结果。回放不会改变交付结果。

**测试依赖**按工程安装。Node 使用内置测试。Python 示例需 Python 3.10+ 和 unittest。Rust 需 Cargo、Rust 编译器、系统链接器及本地已缓存的依赖。可用 `SWARM_PYTHON`、`SWARM_CARGO` 指定程序。客户端找不到时检查 `SWARM_AGY`、`SWARM_CODEX` 或 `SWARM_DSH_BIN`，让桌面程序继承设置后再启动。若 Antigravity 未发现工具，检查「插件 → 已安装 → MCP 服务器」中 workstation 是否就绪并启用了五个工具，再开新对话。

启动后工作台通过 SSE 接收更新，另有 2 秒轮询和切回前台时的刷新。若面板被关闭，在对话里说「重新打开当前蜂群的原生侧栏，不要重新启动任务」。可用 `swarm_status` 的 `panel` 核对最近一次可见渲染的批次、阶段和事件数。若主控没有执行打开动作、宿主不支持内置浏览器或访问被拒绝，开发仍可继续。工作台不会尝试外部浏览器。注册时加 `--no-open` 可关闭自动请求。

[原生连接、模型、卸载与恢复](host/README.md#原生对话) · [本版桌面实测记录](docs/validation-v0.9.md) · [上一版桌面验收](docs/validation-v0.8.md)

### 升级后仍显示旧的摘要卡

将两个仓库都切到 `release/v0.9.0` 并更新 Bridge 依赖。DeepSeek 需按上方步骤注册桌面插件。Codex 和 Antigravity 的注册路径与范围未变化时无需重新注册。先等待活动批次结束，再完整重启客户端以刷新 MCP 工具声明。停止旧版 `preview --watch` 监视器。若旧对话报 Transport closed，请新开项目对话。请勿批量终止 Node 进程。

从 v0.8 开始，注册进程在项目探索、续作或打开侧栏时检查本地实现文件。若工作台仍在执行任务，等批次结束后在下次上述操作时切换。MCP 协议本身、依赖或注册选项发生变化时仍需重启连接。旧地址可能失效，请在对话中重新请求工作台。

如需保留当前进程，在 Workstation 根目录运行对应的一条命令。把项目路径换成实际 Git 根目录。使用过自定义 `--scope` 或 `--max-members` 的用户需传入与注册时相同的选项。

```powershell
node host/preview.mjs codex --root D:\Projects\MyRepo
node host/preview.mjs antigravity --root D:\Projects\MyRepo
node host/preview.mjs deepseek --root D:\Projects\MyRepo
```

前两条会打印临时只读地址，在客户端内置浏览器打开即可跟踪该项目最近的代码批次，按 Ctrl+C 停止。最后一条重新生成本地 HTML 快照，在 DeepSeek 文档预览中重新读取。以上命令只读任务库，不调用模型，不重跑开发。请勿分享本机地址或快照。

诊断期间可在上述命令末尾加 `--watch` 监视单个项目最近的批次。命令仅报告状态和本地地址，不会打开网页。日常使用无需启动监视器。

### v0.9 的指标导出

本次三端协作新增 `tools/metrics_xml.py`、`metrics_yaml.py`、`metrics_prometheus.py`、`metrics_env.py` 与 `metrics_properties.py`。每个模块提供同名函数，输入统计 JSON 字符串，输出对应格式的文本。复用 `tools.validate_metrics.validate`，无效输入抛出 `ValueError`，无需第三方 Python 包。

### v0.8 的统计函数

各函数位于同名的 `tools/metrics_*.py` 模块，参数为统计 JSON 字符串。无效输入抛出 ValueError。

- `metrics_jsonl` 输出键名排序的紧凑 JSON 行，`metrics_compact` 返回固定顺序的五整数元组。
- `metrics_sessions` 计算人均会话数，`metrics_density` 计算每个会话的平均消息数。分母为零时返回 0.0。
- `metrics_pending` 判断是否有待处理消息，`metrics_html` 导出带表头的 HTML 统计表。

### v0.7 的统计函数

从仓库根目录导入下列函数，传入单个有效的统计 JSON 字符串。校验失败时均抛出 ValueError。

| 函数 | 结果 |
| --- | --- |
| `tools.metrics_nonpeer.metrics_nonpeer` | 消息总数减去成员间直连消息数 |
| `tools.metrics_tsv.metrics_tsv` | 含表头和一行数据的 TSV 文本 |
| `tools.metrics_load.metrics_load` | 每名成员平均消息数，成员为零时返回 0.0 |

### 桌面对话开发的三个 Python 函数

从仓库根目录导入 `tools.metrics_csv.metrics_csv`、`tools.metrics_ratio.metrics_ratio` 或 `tools.metrics_markdown.metrics_markdown`，传入一个协作统计 JSON 字符串，分别得到 CSV、消息占比字典或 Markdown 表格。非法输入抛出 ValueError。

### 命令行统计工具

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
