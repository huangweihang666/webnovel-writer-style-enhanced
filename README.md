# Webnovel Writer Style Enhanced

长篇网文文风复现与一致性工作流（`v0.1.0` 测试版）

[![License](https://img.shields.io/badge/License-GPL%20v3-blue.svg)](LICENSE)
[![Version](https://img.shields.io/badge/version-0.1.0-brightgreen.svg)](.claude-plugin/marketplace.json)
[![Status](https://img.shields.io/badge/status-testing-orange.svg)](releases/v0.1.0.md)
[![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)](https://www.python.org/)
[![Claude Code](https://img.shields.io/badge/Claude%20Code-Compatible-purple.svg)](https://claude.ai/claude-code)
[![Codex](https://img.shields.io/badge/Codex-Compatible-black.svg)](webnovel-writer/.codex-plugin/plugin.json)
[![Marketplace](https://img.shields.io/badge/Claude%20Code-Marketplace-black.svg)](.claude-plugin/marketplace.json)

**目标不是让 AI 表面上“像某种文风”，而是把你确认的写法变成写前可调用、写后可检查、改稿后可学习的约束。**

本项目基于 [lingfengQAQ/webnovel-writer](https://github.com/lingfengQAQ/webnovel-writer) `v6.2.1` 开发，保留其 Story System、RAG、skills、agents、审查、记忆和 Dashboard，新增文风契约、样文画像、场景锚点、漂移检查、作者改稿反馈及跨 Agent 安装。项目继续遵循 GPL-3.0；上游来源、基线提交和派生范围见 [UPSTREAM.md](UPSTREAM.md)。

同一份完整插件可以安装到 Claude Code、Codex、Cursor、Gemini CLI、OpenCode，以及其他支持 `SKILL.md` 的 Agent。参考小说只在本地分析，不会被打进发布包。

> **测试版说明：** `v0.1.0` 是本项目首个公开测试版。文风规则、安装目录和跨 Agent 行为仍可能调整；建议先在小说副本或新项目中试用。

## 为什么需要它

只在提示词里写“模仿这篇小说”，模型通常只会抓住短句、口头禅或辞藻，写几段后又回到通用 AI 文风。长篇连载还会叠加另一层问题：章节越多，角色、设定、时间线、伏笔和节奏越容易漂移。

本项目把这两个问题放进同一条写作链：

- 从本地样文提取可执行的文风契约和机械画像，而不是只保留一句抽象描述
- 按当前章纲选择短样文锚点，让打斗、对话、过渡等不同场景使用对应写法
- 写前把文风目标注入任务书，写后同时检查契约偏差和机械指标漂移
- 比较 AI 初稿与作者改稿，只生成待确认的候选规则，不擅自固化错误经验
- 继续维护角色、设定、时间线、伏笔、摘要、检索索引和章节提交链

## 核心能力

| 能力 | 命令 | 说明 |
|------|------|------|
| 文风建模 | `/webnovel-style` / `$webnovel-style` | 从本地样文建立契约与画像，选择场景锚点、检查章节漂移、从作者改稿学习 |
| 深度初始化 | `/webnovel-init` | 分阶段确认故事与文风，生成设定集、初始文风契约、总纲和项目状态；有本地样文时同时建立机械画像 |
| 卷纲规划 | `/webnovel-plan` | 基于总纲拆卷、拆章、补时间线，并写回新增设定 |
| 章节创作 | `/webnovel-write` | 一条龙写完一章：备上下文、起草、审查、润色、记录事实、自动备份 |
| 质量审查 | `/webnovel-review` | 从爽点、一致性、节奏、OOC、连贯性、追读力等维度审查章节 |
| 状态查询 | `/webnovel-query` | 查询角色、伏笔、节奏、实体关系和运行时信息 |
| 项目学习 | `/webnovel-learn` | 把这本书里好用的写法记下来，存进项目长期记忆 |
| 可视化面板 | `/webnovel-dashboard` | 只读浏览项目状态、实体图谱、章节内容和追读力数据 |
| 项目体检 | `/webnovel-doctor` | 阶段感知检查目录、文件、数据库、RAG、依赖和 Dashboard 产物 |
| 跨 Agent 安装 | `install_portable.py` | 安装到 Claude Code、Codex、Cursor、Gemini CLI、OpenCode 或通用 Agent Skills 目录 |

## 系统长什么样

```mermaid
flowchart LR
    Samples[本地样文] --> Style[文风契约 / 画像 / 场景锚点]
    Outline[章纲与设定] --> Context[写作任务书]
    Style --> Context
    Story[Story System / RAG / 长期记忆] --> Context
    Context --> Draft[章节初稿]
    Draft --> Review[一致性审查 + 文风漂移检查]
    Review --> Commit[章节提交与状态投影]
    Author[作者改稿] --> Feedback[待确认的文风候选规则]
    Feedback --> Style
```

上游 `v6.2.1` 的长篇一致性主链叫 **Story System**，本项目在它前后接入文风建模与漂移检查：

- `.story-system/`：唯一的事实源头，动笔前的“合同”和写完后的“提交”都存在这里
- accepted 的 `CHAPTER_COMMIT`：一章写完，新事实从这里入账
- `.webnovel/state.json`、`index.db`、`summaries/`、`memory_scratchpad.json`：都是从主链派生出来的只读视图，供查询和展示用
- `.webnovel/projection_log.jsonl`：投影执行日志，用来定位 state/index/summary/memory/vector 哪一路没同步
- `project-status`、`doctor`、`preflight` 和 Dashboard 会把主链与运行状态直接摆出来，哪里不对一眼就能看到

## 下载与安装

### 1. 准备环境

- Python `3.10+`
- 下载 ZIP 不需要 Git
- 使用 Claude Code 或 Codex Marketplace 时，需要先安装对应 CLI
- 当前版本是测试版，建议先用 `--dry-run` 或安装到测试项目

### 2. 下载发布包（所有 Agent 通用，推荐）

打开 [v0.1.0 Release](https://github.com/xingque667/webnovel-writer-style-enhanced/releases/tag/v0.1.0)，下载下面两个文件：

- `webnovel-writer-style-enhanced-v0.1.0.zip`
- `webnovel-writer-style-enhanced-v0.1.0.sha256`

macOS / Linux 校验并解压：

```bash
shasum -a 256 -c webnovel-writer-style-enhanced-v0.1.0.sha256
unzip webnovel-writer-style-enhanced-v0.1.0.zip
cd webnovel-writer-style-enhanced
python3 -m pip install -r requirements.txt
```

Windows PowerShell 校验并解压：

```powershell
Get-FileHash .\webnovel-writer-style-enhanced-v0.1.0.zip -Algorithm SHA256
Get-Content .\webnovel-writer-style-enhanced-v0.1.0.sha256
New-Item -ItemType Directory -Path .\webnovel-writer-style-enhanced-v0.1.0
Expand-Archive .\webnovel-writer-style-enhanced-v0.1.0.zip -DestinationPath .\webnovel-writer-style-enhanced-v0.1.0
Set-Location .\webnovel-writer-style-enhanced-v0.1.0\webnovel-writer-style-enhanced
py -m pip install -r requirements.txt
```

比较 PowerShell 显示的两个 SHA-256 值，确认一致后再安装。也可以通过 Git 获取源码：

```bash
git clone https://github.com/xingque667/webnovel-writer-style-enhanced.git
cd webnovel-writer-style-enhanced
python3 -m pip install -r requirements.txt
```

### 3. 选择你的 Agent

以下命令都在解压或克隆后的仓库根目录执行。Windows 把 `python3` 换成 `py`。

| Agent | 用户级默认位置 | 安装方式 |
|------|----------------|----------|
| Claude Code | 由 Claude Plugin 管理 | Marketplace 或安装器 |
| Codex | `~/plugins/webnovel-writer` | Marketplace 或安装器 |
| Cursor | `~/.cursor/skills` | 安装器 |
| Gemini CLI | `~/.gemini/skills` | 安装器 |
| OpenCode | `~/.config/opencode/skills` | 安装器 |
| 通用 Agent Skills | `~/.agents/skills` | 安装器 |

#### Claude Code

直接从 GitHub Marketplace 安装：

```bash
claude plugin marketplace add xingque667/webnovel-writer-style-enhanced --scope user
claude plugin install webnovel-writer@webnovel-writer-style-marketplace --scope user
```

或者使用下载包中的安装器：

```bash
python3 install_portable.py --agent claude --scope user
```

安装后新建 Claude Code 会话，使用 `/webnovel-style`、`/webnovel-init` 或 `/webnovel-write`。

#### Codex

直接从 Git Marketplace 安装，并固定到测试版标签：

```bash
codex plugin marketplace add xingque667/webnovel-writer-style-enhanced --ref v0.1.0
codex plugin add webnovel-writer@webnovel-writer-style-marketplace
```

或者使用下载包中的安装器：

```bash
python3 install_portable.py --agent codex --scope user
```

安装后新建 Codex 任务，使用 `$webnovel-style`、`$webnovel-init` 或 `$webnovel-write`。

#### Cursor

```bash
python3 install_portable.py --agent cursor --scope user
```

安装器会写入 `~/.cursor/skills`。重启或刷新 Cursor 后，让 Agent 使用 `webnovel-style`、`webnovel-init` 或 `webnovel-write`。

#### Gemini CLI

```bash
python3 install_portable.py --agent gemini --scope user
```

安装器会写入 `~/.gemini/skills`。重新启动 Gemini CLI 后，让 Agent 使用对应的 `webnovel-*` Skill。

#### OpenCode

```bash
python3 install_portable.py --agent opencode --scope user
```

安装器会写入 `~/.config/opencode/skills`。重新启动 OpenCode 后，让 Agent 使用对应的 `webnovel-*` Skill。

#### 其他支持 `SKILL.md` 的 Agent

先使用通用 Agent Skills 目录：

```bash
python3 install_portable.py --agent agent-skills --scope user
```

如果目标 Agent 使用其他 skills 目录，明确传入它的 skills 父目录：

```bash
python3 install_portable.py --agent agent-skills --target /path/to/agent/skills
```

如果它需要完整插件目录而不是 Agent Skills wrapper：

```bash
python3 install_portable.py --agent generic --target /path/to/agent/plugins
```

Agent Skills 模式会安装九个可发现入口，并共享一份完整运行时，不会丢失 Story System、RAG、审查、记忆、Dashboard 或文风闭环。

### 4. 只安装到一个项目

Cursor、Gemini CLI、OpenCode、Codex 和通用 Agent Skills 可以使用统一写法：

```bash
python3 install_portable.py --agent cursor --scope project --project /path/to/novel-project
```

把 `cursor` 替换为 `codex`、`gemini`、`opencode` 或 `agent-skills`。Claude Code 项目级安装需要先进入目标项目：

```bash
cd /path/to/novel-project
python3 /path/to/webnovel-writer-style-enhanced/install_portable.py --agent claude --scope project
```

### 5. 预览和更新已有安装

先查看安装器准备写入哪些目录：

```bash
python3 install_portable.py --agent cursor --scope user --dry-run
```

目标已存在时，安装器默认停止。确认需要更新后增加 `--force`；旧目录会先改名备份，不会直接删除：

```bash
python3 install_portable.py --agent cursor --scope user --force
```

安装或更新后，请重启目标 Agent，或至少新建会话 / 新建任务，让它重新发现 Skill。

## 第一次使用

### 1. 初始化一本书

在 Claude Code 中输入 `/webnovel-init`；在 Codex 中调用 `$webnovel-init`：

```bash
/webnovel-init
```

初始化完成后会创建书项目目录，包含：

```text
project-root/
├── .story-system/        # 合同、章节提交和事件审计
├── .webnovel/            # 状态、索引、摘要、备份和长期记忆
├── 正文/                  # 章节正文
├── 大纲/                  # 总纲、卷纲、时间线和章纲
├── 设定集/                # 世界观、角色、力量体系和风格契约
└── 审查报告/              # 章节审查报告
```

初始化会先问文风来源、整体调性、视角、句段节奏、对话方式和禁区，确认后生成 `设定集/风格契约.md`。如果初始化时提供有权使用的本地 `.md` / `.txt` 样文，还会同时生成 `.webnovel/style_profile.json`；没有样文也会生成初始契约，但机械指标保持“未确认”，不会凭空编造。

### 2. 校准文风基线（可选）

如果初始化时没有提供样文，或后续想补充更多代表章节，可以准备一份或多份你有权使用的本地参考文本，再运行文风建模：

```bash
/webnovel-style profile /path/to/reference.txt
```

Codex 中使用 `$webnovel-style`。画像和比较报告保存在小说项目内；参考正文不会被复制到插件仓库或发布包。已有 `设定集/风格契约.md` 时会先报告冲突，不会静默覆盖作者已经确认的规则。建议随后用一个短章节试写，并根据作者改稿继续校准。

### 3. 配置 RAG

进入书项目根目录，把 `.env.example` 复制为 `.env` 并填写 API Key：

```bash
cp .env.example .env
```

最小配置：

```bash
EMBED_BASE_URL=https://api-inference.modelscope.cn/v1
EMBED_MODEL=Qwen/Qwen3-Embedding-8B
EMBED_API_KEY=your_embed_api_key

RERANK_BASE_URL=https://api.jina.ai/v1
RERANK_MODEL=jina-reranker-v3
RERANK_API_KEY=your_rerank_api_key
```

没填 Embedding Key 也能用——系统会自动退回 BM25 关键词检索，只是语义召回会弱一些。Embedding 和 Rerank 都可以换成任何兼容 OpenAI 格式的接口。

### 4. 开始规划和写作

```bash
/webnovel-plan 1      # 规划第 1 卷
/webnovel-write 1     # 写第 1 章
/webnovel-review 1-5  # 审查第 1-5 章
/webnovel-query 伏笔  # 查询项目状态
```

### 5. 打开可视化面板

```bash
/webnovel-dashboard
```

Dashboard 是个只读面板，能看项目状态、实体关系图、章节内容、伏笔和追读力数据。前端是预先打包好的，跟着插件一起发，本地不用跑 `npm build`。

## 写章工作流

`/webnovel-write` 不是把活儿丢给模型生成一次就完事，而是一条带关卡的完整流水线：

1. 预检项目根、占位符和 Story System 健康状态
2. 刷新本章 runtime contract
3. 读取文风契约和画像，按章纲选择场景锚点
4. 调用 `context-agent` 生成包含文风目标的写作任务书
5. 根据任务书和短锚点起草正文
6. 调用 `reviewer` 做一致性、节奏、OOC 和文风审查
7. 运行文风比较，定位契约偏差与机械指标漂移
8. 润色、排版、Anti-AI 终检
9. 调用 `data-agent` 提取事实
10. 生成 `CHAPTER_COMMIT`，驱动 state、index、summary、memory、vector 投影
11. 执行章节级备份

这么设计，是为了把“怎么写”和“写了什么”分开：文风由契约、画像和锚点约束，故事事实由 Story System 登记、过审和存档。

### 最终报告怎么看

`/webnovel-init`、`/webnovel-plan`、`/webnovel-write` 和 `/webnovel-review` 结束时都会给一份面向作者的最终报告，不直接把内部 JSON、traceback 或长命令日志甩出来。报告先给一句总状态：

- **已完成**：目标产物和关键校验都通过，可以进入下一步。
- **部分完成**：主要产物已保留，但有跳过项、自动处理项或待确认的小尾巴。
- **需要你处理**：系统已经停在安全位置，需要你决定创作方向、事实取舍、是否覆盖文件或如何处理 blocking 问题。
- **未完成**：关键产物没有可信生成，按报告里的恢复建议重跑或排查。

下面固定三段：一是产生的文件与完成情况，二是过程中遇到的问题与异常耗时，三是下一步建议。系统自动处理过的事也会写出来，比如投影失败后已补跑成功；只有不可恢复故障才会提示查看 `.webnovel/logs/run_last.log`。

执行过程中只会看到少量进度提示，告诉你当前在做什么、会产生什么；只有创作方向、事实一致性、文件覆盖风险或 blocking issue 需要裁决时才会问你。重复执行同一条 `/webnovel-write 章号` 时，系统会先检查可信断点，尽量从失败点继续，不重写已经可信完成的正文、审查、提交或备份。

## 内置题材

内置 37 个中文网文题材模板，也支持把几个题材揉在一起写。下面只列一部分：

| 类型 | 题材示例 |
|------|----------|
| 玄幻修仙类 | 修仙、系统流、高武、西幻、无限流、末世、科幻 |
| 都市现代类 | 都市异能、都市日常、都市脑洞、现实题材、电竞、直播文 |
| 言情类 | 古言、宫斗宅斗、青春甜宠、豪门总裁、狗血言情、替身文、种田 |
| 特殊题材 | 规则怪谈、悬疑脑洞、悬疑灵异、历史古代、抗战谍战、知乎短篇、克苏鲁 |

完整列表见 [题材模板文档](docs/guides/genres.md)。

## 命令速查

### Claude Code Skill 命令

| 命令 | 示例 | 用途 |
|------|------|------|
| `/webnovel-init` | `/webnovel-init` | 初始化新书项目 |
| `/webnovel-plan` | `/webnovel-plan 1` | 生成卷纲、时间线和章纲 |
| `/webnovel-write` | `/webnovel-write 45` | 写作并提交指定章节 |
| `/webnovel-review` | `/webnovel-review 1-5` | 审查章节范围 |
| `/webnovel-query` | `/webnovel-query 萧炎` | 查询角色、伏笔、状态等信息 |
| `/webnovel-learn` | `/webnovel-learn "这个钩子设计有效"` | 写入项目经验记忆 |
| `/webnovel-dashboard` | `/webnovel-dashboard` | 启动只读可视化面板 |
| `/webnovel-doctor` | `/webnovel-doctor --chapter 12` | 只读体检项目文件、DB、RAG 和依赖 |
| `/webnovel-style` | `/webnovel-style profile /path/to/reference.txt` | 建立文风契约与机械画像，审校漂移或从作者修订学习 |

### CLI 入口

所有命令行工具统一从 `scripts/webnovel.py` 进入：

```bash
python -X utf8 "<WEBNOVEL_PLUGIN_ROOT>/scripts/webnovel.py" --project-root "<PROJECT_ROOT>" <子命令> [参数]
```

常用子命令：

| 子命令 | 说明 |
|--------|------|
| `where` | 打印当前解析出的书项目根目录 |
| `preflight` | 校验插件路径、项目根、Story System 健康状态 |
| `project-status` | 输出机器可读短状态、phase 和下一步 |
| `doctor` | 阶段感知项目体检，给出影响和修复建议 |
| `write-gate` | 写前、提交前、提交后三个自然边界校验 |
| `projections` | 基于已有 commit 补跑或重放投影 |
| `story-system` | 生成合同种子和 runtime contracts |
| `chapter-commit` | 提交章节事实并驱动投影 |
| `story-events` | 查询章节事件或检查事件链健康 |
| `memory` | 查看、查询、导出和回填长期记忆 |
| `rag` | 管理向量索引和检索状态 |
| `status` | 输出项目健康报告 |
| `style profile` | 从本地样文建立 `.webnovel/style_profile.json` |
| `style anchors` | 按章纲选择场景匹配的短样文锚点 |
| `style compare` | 生成 `.webnovel/tmp/style_comparison.json`，报告机械文风漂移 |

更多命令见 [命令详解](docs/guides/commands.md)。

## 文档导航

| 文档 | 内容 |
|------|------|
| [文档中心](docs/README.md) | 所有文档索引和推荐阅读顺序 |
| [系统架构与模块](docs/architecture/overview.md) | 核心理念、Agent 分工、Story System 设计 |
| [命令详解](docs/guides/commands.md) | Skill 命令和 CLI 子命令速查 |
| [RAG 与配置](docs/guides/rag-and-config.md) | 检索流程、环境变量、默认模型 |
| [题材模板](docs/guides/genres.md) | 37 个题材模板和复合题材规则 |
| [项目结构与运维](docs/operations/operations.md) | 目录层级、健康检查、备份恢复 |
| [插件发版](docs/operations/plugin-release.md) | Marketplace 发版和版本同步流程 |

## 开发与测试

克隆仓库后安装依赖：

```bash
python -m pip install -r requirements.txt
python -m pip install -r webnovel-writer/scripts/requirements.txt
```

运行测试：

```bash
python -m pytest
```

修改规范插件 `webnovel-writer/` 后，刷新并检查 Claude/Codex 共用的 Marketplace 发布镜像：

```bash
python scripts/sync_marketplace_mirror.py --sync
python scripts/sync_marketplace_mirror.py --check
```

Dashboard 前端位于 `webnovel-writer/dashboard/frontend/`，发布版已经包含 `dist/` 构建产物。开发前端时可单独进入该目录执行：

```bash
npm install
npm run dev
```

## 排查问题

优先执行预检：

```bash
python -X utf8 "<CLAUDE_PLUGIN_ROOT>/scripts/webnovel.py" --project-root "<PROJECT_ROOT>" preflight
python -X utf8 "<CLAUDE_PLUGIN_ROOT>/scripts/webnovel.py" --project-root "<PROJECT_ROOT>" doctor --format text
```

重点查看：

- `story_runtime.mainline_ready` 是否为 true
- `.story-system/commits/chapter_XXX.commit.json` 是否存在且 accepted
- `projection_status` 是否全部为 `done` 或 `skipped`
- `index.db`、`summaries/`、`memory_scratchpad.json` 是否正常生成
- RAG API Key 是否已写入书项目根目录的 `.env`

更多运维说明见 [项目结构与运维](docs/operations/operations.md)。

## 贡献

欢迎在当前仓库提交 [Issue](https://github.com/xingque667/webnovel-writer-style-enhanced/issues) 或 PR。请说明使用的 Agent、操作系统、安装方式、复现步骤和预期结果；小说正文、API Key、作者资料等信息需要先脱敏。

建议流程：

```bash
git checkout -b feature/your-feature
git commit -m "feat: add your feature"
git push origin feature/your-feature
```

适合贡献的方向：

- 文风画像、锚点选择和漂移检查
- Claude Code、Codex、Cursor、Gemini CLI、OpenCode 的安装兼容性
- 更强的章节审查维度和作者改稿反馈
- Dashboard 信息架构和可视化
- RAG 检索、实体消歧、长期记忆
- Windows/macOS/Linux 兼容性问题
- 文档、示例项目和新手教程

## 更新简介

| 版本 | 主要变化 |
|------|----------|
| **v0.1.0 (当前)** | 首个测试版；基于上游 v6.2.1，增加文风契约、样文画像、场景锚点、写后漂移检查、作者修订反馈，以及 Claude Code、Codex、Cursor、Gemini CLI、OpenCode 和 Agent Skills 安装适配 |

本项目自身从 `v0.1.0` 开始编号。上游 `v6.2.1` 及更早版本历史请查看 [原项目 CHANGELOG](https://github.com/lingfengQAQ/webnovel-writer/blob/master/CHANGELOG.md)。

## 开源协议

本项目使用 [GPL v3](LICENSE) 协议。派生代码保留原项目版权、作者信息和许可文件；详情见 [UPSTREAM.md](UPSTREAM.md)。

## 致谢

感谢 [lingfengQAQ/webnovel-writer](https://github.com/lingfengQAQ/webnovel-writer) 及其贡献者提供长篇一致性、Story System、RAG、Dashboard 和原始创作工作流。本项目在该基础上维护独立测试版本，重点探索可验证文风复现与跨 Agent 安装。

原项目提及的其他灵感来源与致谢继续保留在上游仓库中。
