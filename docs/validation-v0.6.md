# v0.6.0 桌面验收记录

2026-12-30 在 Windows 上进行，使用 Node.js 26.14.0 和 Git 2.56.1。三个真实客户端均已登录，并以同一组开发目录注册 workstation。下表中的主控均从当前项目对话收到自然语言需求。未提供 task.json。为验证跨厂商交接，每轮指定两名成员，先实现，再由另一厂商在实现提交上写测试。

## 三个真实开发批次

基线为工作台 `73d278c`。各批次在独立工作树开发，测试与独立审查通过后合入各自的本地 swarm 分支。发布分支保留了这三段历史。提交号可用 `git show` 和 `git log` 核对。

| 主控 | 实现 → 测试 | 交付 | 新增用例 | 批次末提交 |
| --- | --- | --- | ---: | --- |
| Codex | DeepSeek → Antigravity | tools/metrics_csv.py 导出固定列 CSV | 12 | `cb81d437` |
| DeepSeek Harness | Codex → Antigravity | tools/metrics_ratio.py 计算点对点及待处理消息占比 | 12 | `20c04e81` |
| Antigravity | Codex → DeepSeek | tools/metrics_markdown.py 输出 Markdown 表格 | 19 | `9932bf5f` |

## 观察到的客户端行为

- Codex 通过桌面应用的新对话接口创建项目线程，检查对话中的探索、启动、打开右侧浏览器及状态工具回执。没有模拟键盘输入。
- DeepSeek Harness 在桌面原生输入框发送需求，对话显示了分工与完成情况。新增的 HTML 渲染器用该批次保存的最终状态生成文件，在原对话点击文件链接，右侧文档预览显示主控、已合并与两次提交。未验证该预览自动重载，使用时可手动刷新。
- Antigravity 在桌面原生输入框发送需求。首次尝试因 Windows 盘符大小写不一致而在写入前停止。旧进程用规范路径重试成功，内置浏览器从协作中、一次提交刷新到已合并、两次提交。发布代码统一解析真实路径并加入小写盘符回归测试。
- 侧栏及文档只展示状态，完整控制页由浏览器模式打开。通用 MCP App 卡片使用 Chrome 中的模拟宿主验证，三个桌面端的显示方式见上文。
- 三个开发批次都以工作台为目标。跨项目切换另用两个临时 Git 仓库验证，覆盖同一 stdio 连接上两次不同的 roots/list 回复、子目录、缺少或歧义路径、工作区不匹配、越界路径与指向外部的目录链接。

## 回归测试

工作台 Node 测试 39 项、Python 测试 130 项通过。Chrome 验证侧栏刷新、文档、卡片、模型切换、协作图及续作控件。Bridge 启用 Python 和 Rust 测试后 64 项通过。测试依赖按 [安装说明](../README.md) 准备，Chrome 界面测试另需 Playwright 和本机 Chrome。

```powershell
# Workstation 根目录
$env:SWARM_BRIDGE_HOME = (Resolve-Path ../swarm-bridge).Path
npm.cmd --prefix ../swarm-bridge ci --include=dev --ignore-scripts
node --test tests/*.test.mjs
python -B -m unittest discover -s tests -p 'test_*.py'
$env:CHROMIUM_EXECUTABLE = 'C:\Program Files\Google\Chrome\Application\chrome.exe'
node tests/host-ui.mjs

# 默认假定两个仓库相邻。为 Rust 和 Python 提供可写的临时目录。
$env:SWARM_TEST_TMPDIR = Join-Path (Get-Location) '.swarm-local/runner-temp'
$env:SWARM_TEST_LANGUAGES = '1'
Set-Location ../swarm-bridge
node --test test/*.test.js
```

本机默认临时目录曾拒绝 Cargo 写入锁文件。Windows 原生入口现在默认使用工作台内的 `.swarm-local/runner-temp`，也可用 `SWARM_TEST_TMPDIR` 指定可写的绝对路径。
