<p align="center">
  <img src="images/LoveFlow.png" alt="LoveFlow Loop" width="320" />
</p>

<p align="center">
  <strong>开源全自主 AI 编程代理</strong><br>
  一个 Agent Loop，自动完成 Plan → Code → Test → Reflect → Integrate → Summary<br>
  安全 · 可控 · 可回滚 · 任意模型接入
</p>

<p align="center">
  <a href="#快速安装"><strong>安装</strong></a> ·
  <a href="#loveflow-code-cli-版"><strong>CLI 版</strong></a> ·
  <a href="#loveflow-loop-desktop-版"><strong>Desktop 版</strong></a> ·
  <a href="web_dist/web_dist_docs/trust_contract.md"><strong>信任契约</strong></a>
</p>

---

## 这是什么？

LoveFlow Loop 是一个**开源的全自主 Agent Loop**。输入自然语言需求，它自动完成整个软件工程流程——理解需求、编写代码、运行测试、修复失败、提交变更、输出报告。

**它不是 Copilot**，不需要你一行一行确认代码。**它是 Agent**，像一个不会累的工程师在你项目里直接干活。

---

## 快速安装

```bash
git clone https://github.com/baobaoWu-L/LoveFlow_Loop.git
cd LoveFlow_Loop
pip install -e . --break-system-packages
loveflow-code config    # 配置 api_key + base_url + model
loveflow-code init      # 初始化项目
loveflow-code run "你的需求"
```

---

## loveflow-code CLI 版

终端里的全部能力，粉色 ASCII 盾牌 Logo 启动：

### 全自主编码 Loop

`loveflow-code run` 一条命令触发完整六阶段流水线：

| 阶段 | 做什么 |
|------|--------|
| Plan | 分析需求、拆解子任务、生成验收测试 |
| Code | 编写完整代码，写入暂存区，自动生成 undo 回滚补丁 |
| Test | 在沙箱中自动发现并执行测试，收集覆盖率和失败详情 |
| Reflect | 失败时自动分析根因，调用 LLM 修复代码，循环直到通过 |
| Integrate | 测试全部通过后原子提交到项目目录 |
| Summary | 生成《变更说明与验证报告》，交付物永不为空 |

### 可逆变更

每次文件写入自动生成 undo patch，支持**无 Git 场景下的完整回滚**。`loveflow-code rollback --all` 一键撤销本次所有变更。

### 项目记忆

每次 Loop 结束自动写入 `.loveflow/LoveFlow.md`。下次启动时 Planner 自动读取——你的项目规范、历史 Bug 模式、用户偏好会被持续积累。像一个越用越懂你的工程师。

### 可视化工作流画布

`loveflow-code workflow` — 内置 3 个官方模板（标准开发流、纯测试修复流、代码重构流）+ DAG 图引擎 + 拖拽节点画布编辑器 + 模板导入导出 + 回滚转换引擎。不满足固定流程时可以自定义。

### 沙箱安全

Docker + Subprocess 双模式沙箱。25 个安全探针、阻断率 ≥ 95% 的自动安全基线。系统文件、SSH 密钥、危险命令全部隔离。

### 崩溃恢复

Loop 执行中每 5 步自动保存 Checkpoint。进程崩溃、断电、OOM Kill——重启后 100% 恢复到上一个有效 Checkpoint，不丢任何状态。

### 完整命令列表

| 命令 | 说明 |
|------|------|
| `loveflow-code config` | 交互式配置 api_key + base_url + model |
| `loveflow-code init` | 初始化项目，构建冷启动索引 |
| `loveflow-code run` | 执行全自主编码 Loop |
| `loveflow-code status` | 查看 Loop 状态和会话历史 |
| `loveflow-code rollback` | 回滚变更（undo patch / Git） |
| `loveflow-code test` | 运行自动化测试（Python / TypeScript / Go / Rust） |
| `loveflow-code memory` | 查看 LoveFlow 项目记忆 |
| `loveflow-code workflow` | 工作流模板管理 + DAG 校验 + 回滚转换 |
| `loveflow-code check` | 环境健康检查 |
| `loveflow-code doctor` | 完整系统诊断（含模型连通性测试） |

---

## LoveFlow Loop Desktop 版

图形化桌面应用，不写命令也能用全自主编程代理。

### 只读监控面板

实时展示 Loop 状态：当前运行在哪个步骤、已执行多少步、测试通过率、API 调用次数、错误信息。不用死盯终端。

### 变更时间轴

每一次文件操作都在时间轴上可视化。看到文件被创建 / 修改 / 删除，点击任意节点**一键回退**到那个中间态。

### 实时执行视图

类终端的深色日志流。屏幕上看 Loop 实时吐出 Plan 分析结果、Code 生成进度、Test 执行情况、Reflect 修复日志。

### 测试报告面板

环形图展示通过率。失败的测试用例展开详情，覆盖率一目了然。

### 图形化模型配置

不用编辑 `.env` 文件。下拉菜单选模型 → 填 API Key → 填 Base URL → 保存，和 Claude Desktop 一样的体验。

### 当前状态

Desktop 版前端组件全部就绪（React + TypeScript + Tauri 2.0），源码在 `desktop/` 目录。

**构建 Desktop 需要以下环境**：

```bash
# 1. 安装 Rust: https://rustup.rs
# 2. 安装 Node.js: https://nodejs.org (推荐 20+)
# 3. 安装 Tauri CLI:
npm install -g @tauri-apps/cli

# 4. 安装前端依赖:
cd desktop/desktop_frontend_src
npm install

# 5. 构建:
cd ..
npx tauri build

# 输出在: src-tauri/target/release/
```

构建完成后会生成对应平台的安装包。预构建包会在后续 Release 中提供。

---

## 信任契约

详见 [web_dist/web_dist_docs/trust_contract.md](web_dist/web_dist_docs/trust_contract.md)

---

## License

MIT — 开源全自主 Agent Loop，欢迎贡献。
