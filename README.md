# Swarm Workstation · 蜂群工作台

## v0.3.0 联合工作台

在浏览器里选择主控和 2–4 名成员。DeepSeek Harness、Antigravity、Codex 和本机兼容模型都可以担任主控。每个角色在当前批次复用一个会话，收到消息后独立工作。协作图实时显示投递和处理状态，SQLite 保留任务与回放。无需先打开 Codex 对话。

### 安装和启动

需要 Git、Node.js 22.16 或更高版本（含 npm 和内置 node:sqlite）、现代浏览器，以及所选模型的客户端和使用权限。两仓库的版本分支需配套使用。在空的父目录运行以下命令。Windows PowerShell 若限制 npm 脚本，可用 npm.cmd。

```sh
git clone --branch release/v0.3.0 https://github.com/Peacefuldoge/swarm-bridge.git
git clone --branch release/v0.3.0 https://github.com/Peacefuldoge/swarm-workstation.git
cd swarm-bridge
npm ci --omit=dev --ignore-scripts
cd ../swarm-workstation
node host/server.mjs
```

在浏览器打开终端打印的私有地址，逐行点击「检测模型」，选择模型和思考强度，输入共同目标后启动。再次启动只需在工作台目录执行 `node host/server.mjs`。按 Ctrl+C 结束服务。两仓库不相邻时，把 `SWARM_BRIDGE_HOME` 设为 Bridge 仓库的绝对路径。

| 客户端 | 准备工作 |
| --- | --- |
| DeepSeek | 安装并登录 DeepSeek Harness，选择可用的账户模型。API 模型另需配置密钥。 |
| Antigravity | 安装支持 ACP 的 agy CLI 并执行 `agy login`。 |
| Codex | 安装支持 `codex app-server --stdio` 的 CLI，运行 `codex login` 并先启动一次 Codex 生成模型缓存。 |
| 本机 Qwen 等 | 启动兼容 OpenAI 的本机服务，默认连接 http://127.0.0.1:11434/v1。 |

默认数据库为 `.swarm-local/tasks.sqlite`，含明文任务、消息和结果。不要上传或共享。重启后从「任务记录」选择暂停的任务，点击「从检查点继续」。未确认的请求可能再次计费。独立运行的 Bridge 可通过同一个绝对路径 `SWARM_DB` 保存只读快照。[客户端设置、历史记录和验证方法](host/README.md)

### 代码协作与合并

准备一个已有提交、位于可信目录的 Git 仓库，配置 Git 提交姓名和邮箱，并确保可写入仓库及同级目录。代码交付需两个仓库的 v0.3.0 版本，建议 Node.js 26。示例使用 DeepSeek Harness 账户模型、Antigravity 和 Codex。三者都要登录，运行会消耗额度。

用 [示例计划](examples/metrics.json) 在空的新仓库复现统计模块开发，命令如下。示例分阶段增加验收要求，请勿对已包含该功能的版本重复运行。

```sh
git init ../metrics-demo
git -C ../metrics-demo commit --allow-empty -m "Baseline"
node host/server.mjs --code examples/metrics.json ../metrics-demo
```

打开终端地址，检查固定计划并点击「在独立分支开发并验收」。也可关闭服务后用 `node host/code.mjs --apply examples/metrics.json ../metrics-demo` 直接执行。浏览器不能自行指定仓库、测试命令或写入范围。

你指定目标、可读写的文件清单、测试文件和三个角色。主控据此自动分工。两名成员分别编写实现和测试，Bridge 在独立工作树写入提交。每次集成都从固定基线生成新候选版本，运行 Node 测试，主控用独立会话审查差异和结果。问题按文件退给原作者。只有通过测试和审查的同一提交才能快进合入新建的 `swarm/…` 集成分支。原分支保持不变，不自动推送。

当前适用于小型文本改动和无需额外依赖的 Node 测试。只在可信项目和隔离环境中运行生成的代码。详见[权限、限制和分支验收](host/README.md#代码交付)。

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
