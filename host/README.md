# 联合协作

工作台管理角色、收件箱和协作图。Bridge 的常驻会话模块管理 ACP 进程和 Codex app-server 线程，本机 HTTP 模型由工作台维护独立对话历史。主控负责分工与汇总，也可以全部选择 DeepSeek Harness。

## 启动

使用 Node.js 22.16+ 和 Git。将两个仓库放在同级目录，并切换到两个仓库的 `release/v0.9.0` 分支。只加载可信的 Bridge 代码与客户端配置。从 Workstation 仓库根目录执行以下命令。

```powershell
npm.cmd --prefix ../swarm-bridge ci --omit=dev --ignore-scripts
node host/server.mjs
```

如果 Bridge 位于其他目录，先将 `SWARM_BRIDGE_HOME` 设为其绝对路径，或者把路径单独一行写入不入库的 `.swarm-local/bridge-path`。在对应 Bridge 目录安装依赖。

文字模式可追加 `--lead deepseek`、`--lead antigravity` 或 `--lead codex` 指定主控。打开终端打印的私有地址。逐行选择客户端、点击「检测模型」、选择模型和思考强度，然后填写共同目标并点击「开始协作」。模型检测不提交推理任务，ACP 客户端会初始化空会话，可能写入自己的配置或日志。模型改变后重新查询可用档位，开始后该批次使用固定配置。Ctrl+C 退出。

## 原生对话

完成依赖安装并登录相应客户端。下列三条命令任选需要的客户端，注册后重新打开目标项目或重启客户端。将开发目录换成自己的路径。新版注册默认允许启动目录及其子项目。每次切换对话，工作台重新识别项目，已授权目录内无需再次注册。

```powershell
node host/chat.mjs deepseek --register --allow-dir D:\Projects --scope src --scope tests
node host/chat.mjs antigravity --register --allow-dir D:\Projects --scope src --scope tests
node host/chat.mjs codex --register --allow-dir D:\Projects --scope src --scope tests
```

- DeepSeek 桌面版需先启动并登录一次。命令用自带的插件管理器将 `host/dsh-workstation` 作为本地链接安装到 desktop 配置，并在 `~/.dsh/profiles/desktop/cordis.patch.yml` 写入带标记的 MCP 配置。修改 YAML 前会保留 .bak 备份，支持 DSH_HOME。重启时请通过「应用 → 退出」完全退出。若使用自定义 CLI，需支持 `plugin --profile desktop add`。临时 Web 对话 `node host/chat.mjs deepseek` 不会安装桌面插件。
- 卸载 DeepSeek 集成时，先退出客户端，执行 `dsh plugin --profile desktop remove dsh-workstation`，再从上述 YAML 删除 BEGIN 和 END swarm-workstation 之间的整个配置块（包括标记）。移动工作台目录后重新注册。
- Antigravity 使用 `agy mcp add` 注册，之后可打开原生客户端或运行 `node host/chat.mjs antigravity` 启动已注册的 CLI。用 `agy mcp remove workstation` 解除绑定。
- Codex 使用 `codex mcp add` 注册。用 `codex mcp remove workstation` 解除。只希望当前终端会话启用时，改用 `node host/chat.mjs codex`。
- 注册会更新用户级同名条目。`--allow-dir` 可重复传入多个开发目录，不能授权整个盘符。保留 `--root` 可锁定单一仓库，两项互斥。用 `--config` 替代 `--register` 查看配置。Node 或安装路径变更后需要重新注册。
- `--scope` 可重复指定目录或文件，省略时默认 `.`。原生模式默认上限 4 名成员，可用 `--max-members 1` 到 `--max-members 8` 限制。对话可以再降低上限。默认成员从另外两个已安装的客户端选取，至少需要一个。DeepSeek 后台会话默认使用账户模型，可在启动前设置 `SWARM_DSH_MODEL` 为 ACP 公布的完整模型标识。客户端必须能继承这些环境变量。

### 在原生对话中使用

> 用 Workstation 启动蜂群，探索当前项目，给解析器增加空输入处理并写回归测试。两家厂商分别实现和测试。等测试、审查和合并都结束后报告提交。

原生主控先用 `swarm_explore` 浏览允许的文件名，再通过 read 选择源码。可直接给 `swarm_start` 传入分工和测试文件路径，或者只传目标和人数上限，由同一厂商的独立会话规划。用户无需手写调用参数。原生对话、后台规划、独立审查和成员各自拥有上下文，不共享客户端的隐藏历史。测试路径必须是文件名，不能传命令。

### 当前项目与进度显示

Bridge 每次调用时查询客户端声明的 MCP roots。只提供一个已授权项目时可自动选用。客户端未提供 roots 或打开多个仓库时，主控从本次对话的工作区上下文传入 project，不要求用户手写路径。解析真实本地路径、向上定位最近的 Git 根目录，检查授权目录与客户端工作区一致性。无法确定时停止。未公布 roots 的客户端只能由助手报告路径，工具无法独立验证前台标签。请只授权可信开发目录。不同仓库分别保留探索结果、工作树、会话和进度。

| swarm_panel 视图 | 行为 |
| --- | --- |
| inline | 仅显式请求时使用。需要宿主支持 MCP Apps 的初始化、工具结果和状态回调。 |
| side | 重新显示本地只读工作台。桌面浏览器内展示协作图、成员详情、消息筛选、工作流和回放。交付页显示最新提交与各轮验收结果。 |

`swarm_start` 和 `swarm_resume` 返回 `sideUrl` 和 `panelAction`。前台 Codex 主控调用 `open_in_codex`，Antigravity 主控调用内置浏览器，DeepSeek 插件使用当前会话的右侧浏览器。前两者依赖客户端提供工具并由主控实际调用。隐藏对话可能排队，访问控制由客户端决定。不会调用系统浏览器。注册时加 `--no-open` 关闭自动请求，仍可显式请求 `swarm_panel` 的 side 视图。临时 CLI 没有桌面侧栏时请直接查询状态。

侧栏通过 Server-Sent Events 获取更新通知，并定期拉取最新快照。每个任务绑定独立的只读地址，仅显示调度摘要，省略任务正文、源码、路径、测试日志与审查原文。请勿分享本机地址。批次完成后释放调度器锁，旧侧栏仍可回放。每个项目、每个服务进程保留最近创建的 8 个批次面板。退出进程或重载实现会使旧地址失效。

`swarm_status.panel` 记录本进程最近收到的可见渲染回执，其中 `runId` 为批次，`phase` 和 `status` 为该帧状态，`events` 为事件数，`at` 为接收时间（Unix 毫秒）。页面经过绘制后才回报，浏览器隐藏或处于历史回放时不更新。刚收到的状态可能领先一帧。返回地址、请求排队或读取快照都不能证明页面可见。

从 v0.8 开始，已注册的进程在探索、续作和请求侧栏时检查 Workstation 与 Bridge 的本地源码和界面资源。存在活动批次或其他调用时延后切换。空闲时先加载新实现，再关闭旧服务并释放数据库锁。客户端连接本身、MCP 工具声明和 npm 依赖仍在进程启动时加载，更新这些内容需要重启 MCP 连接。只想迁移旧客户端时可使用 [兼容监视模式](../README.md#升级后仍显示旧的摘要卡)。

`swarm_status` 返回当前批次及检查结果。断开对话后，本地服务可能停止。重新打开同一项目，请主控查询状态并用 `swarm_resume` 继续已暂停或失败的批次。确认前请检查执行范围和可能重复的模型开销。

原生会话使用工作台目录中的 `.swarm-local/chat-*.sqlite`，按仓库、主控、范围和人数上限隔离，独立于普通网页的 tasks.sqlite。同一绑定一次只运行一个调度器。数据库含明文数据，不应上传。请对可信项目使用最小授权路径，仅在隔离环境执行生成的代码。更多限制见[代码交付](#代码交付)。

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

## 代码交付

先阅读[动态计划](../examples/validate-metrics.json)。在 Workstation 根目录使用 `node host/server.mjs --code 计划.json 仓库根目录 --lead deepseek --max-members 3` 浏览并确认，或用 `node host/code.mjs --apply 计划.json 仓库根目录` 直接执行。省略仓库时使用当前目录。请确认目标 Git 仓库及同级目录可写、已配置提交身份。建议 Node.js 26。

### 主控与依赖图

| 字段 | 含义 |
| --- | --- |
| goal | 目标、接口与验收条件，最多 4,000 字符 |
| scope | 开启自动规划。填仓库相对路径数组，目录不用尾斜杠。既允许读取也允许写入。`["."]` 覆盖整个仓库中的受支持路径，优先列出确有必要的子目录或文件。 |
| team | 第一项是主控，其余是可重复使用的成员候选。每项给出 id，可指定 model、effort。代码模式的 `--lead deepseek`、`--lead antigravity` 或 `--lead codex` 会交换名单中对应客户端和首项的位置，模型设置随客户端移动。 |
| minMembers / maxMembers | 默认 1 和 4，范围 1–8，不含主控。命令行 `--max-members N` 覆盖上限。示例下限为 2。如只想用一个成员，也要把计划下限改为 1。 |
| files | 可选，限定必须交付的完整文件集合。要让主控仅阅读已有代码，可在 scope 内另用 files 将写入限制到其他文件。 |
| tests | 可选，固定待交付的测试文件，必须属于交付集合。省略时由主控选定。 |
| change | 可选，首版通过后交给测试作者追加验收要求。 |

主控先看指定 Git HEAD 中符合范围的文件名（最多 1,500 个），选择最多 8 个文件读取（每个最多 6,000 字符），再生成成员、文件、指令及依赖关系。未提交文件不参与。工作台拒绝循环、未知依赖、重叠写入和越界分工。不同成员可用同一厂商。多人时实现与测试由不同成员负责。无依赖任务可并行，前置提交的文件会传给下游。旧版[固定计划](../examples/metrics.json)省略 scope，仍需主控、实现、测试三项及明确的 files 和 tests。

模型返回完整文件，Bridge 按所有权在各自工作树写入并提交。每批最多 20 个交付文件。支持新增和修改小型文本，不支持删除、改名、二进制、链接或自定义 shell 命令。单文件上限 32,000 字符，差异上限 60,000 字符。路径段限英文字母、数字、下划线、点和连字符，首字符限字母、数字或下划线。

### 自动测试与审查

Bridge 按测试路径自动选择以下工具，混合项目按组执行。每次调用限时 120 秒，不自动安装依赖。

| 测试路径 | 运行方式与准备 |
| --- | --- |
| *.test.js、*.test.mjs、*.test.cjs | Node 内置测试，启用文件读取权限限制。 |
| test*.py、*_test.py | Python 标准库 unittest 按文件发现。示例需要 Python 3.10+，可设置 `SWARM_PYTHON` 为解释器绝对路径。 |
| *.rs | 项目根需有 Cargo.toml。运行 `cargo test --workspace --offline`，需 Rust 工具链、系统链接器以及本地缓存的依赖。可设置 `SWARM_CARGO` 指向 Cargo。 |

Python 和 Rust 在临时副本运行。使用隔离环境和可信仓库，生成的代码、构建脚本和测试可实际访问系统。工作树、精简环境和离线解析依赖不能替代系统级沙箱。源码、模型回复、差异和测试失败信息可能传给多个厂商并明文保存在本地。不要授权秘密或敏感文件。

每轮生成新的候选工作树，测试后由主控开新会话审查差异与报告。测试失败、跳过、没有有效通过结果、审查拒绝或提交不匹配会阻止合并。按文件返工，最多五轮。通过后仅将审查过的确切提交快进合入专用集成分支。可用 `git worktree list` 和 `git log --graph --oneline 集成分支` 检查。原分支和远端由用户管理。

### 代码断点

```sh
node host/code.mjs --apply examples/validate-metrics.json ../validator-demo --plan-only
node host/code.mjs --resume TASK_ID
```

`--plan-only` 仍会调用主控，保存计划后暂停，尚未创建成员工作树。也可以选用 `--pause-after plan`、`work`、`test` 或 `review`，或在网页暂停。将 TASK_ID 换成实际批次 ID。网页续作需用相同的 `--code` 计划、主控、人数限制和仓库重新启动，选中历史任务后继续。命令行续作用数据库中的原计划。两者不能同时调度同一数据库。

保留同一个数据库、仓库路径、基线提交和各个工作树。重启后从最近已保存的分工、成员提交、测试或审查结果继续。未完成的请求可能重发和计费。进程在 Git 写入中途退出，或工作树变脏、移动、被删除时，校验可能拒绝恢复，需要检查现场。取消、已完成及旧版代码任务仅供回看。离线测试可运行 `node --test tests/code.test.mjs tests/planner.test.mjs`。

## 文字协作的消息、成本与边界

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
