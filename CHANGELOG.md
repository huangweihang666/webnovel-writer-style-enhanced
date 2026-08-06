# 更新日志

这里记录每个正式版本对作者和维护者的影响。发布说明优先面向中文网文作者：先说写作体验有什么变化，再补维护者关心的技术细节。

## v0.1.0 - 首个测试版：文风增强与跨 Agent 安装

这是本项目的首个公开测试版，无前序本项目 tag；兼容基线为上游 `webnovel-writer v6.2.1`。

### 给作者看的变化

- 修复已有 `设定集/文风.md` 没有进入写前上下文的问题，并兼容 v6、v7 的标准文风文件。
- `/webnovel-init` 现在会在建书时确认文风来源和可执行规则，必定生成 `设定集/风格契约.md`；提供本地样文时同步建立 `.webnovel/style_profile.json`，没有样文时不伪造指标。
- 新增文风契约、样文机械画像、场景锚点、写后漂移检查和作者修订反馈，让模仿要求进入写前、写中和写后主链。
- 新增 Agent Skills 标准安装，可把完整运行时接入采用 `SKILL.md` 的其他 Agent，而不是只复制一段提示词。
- 安装器支持 Claude Code、Codex、Cursor、Gemini CLI、OpenCode 和通用 `.agents/skills`，覆盖用户级、项目级、干跑与安全备份更新。
- 九个小说技能继续独立出现，共享一份完整运行时；Story System、RAG、审查、记忆和 Dashboard 都保留。

### 是否需要改旧项目

不需要。原 `.story-system/`、`.webnovel/`、设定集、大纲和正文结构保持不变。旧 `设定集/文风.md` 会直接生效；目标 Agent 安装后刷新技能列表或新建会话即可。

### 给维护者

- 新增确定性的中文文风指标、阈值、短锚点选择和安全的项目内 JSON 报告。
- 扩展 `style_sampler` CLI，并把画像与锚点接入写前上下文加载。
- 增加文风文件解析优先级、风格冲突裁决和非 Claude Agent 的串行 fallback。
- `install_portable.py` 新增 `agent-skills|cursor|gemini|opencode` 适配器和可移植 Skill wrapper。
- 仓库新增 `.agents/plugins/marketplace.json` 和 `plugins/webnovel-writer` 发布镜像，供 Codex Git Marketplace 使用。
- Claude Marketplace 与 Codex Marketplace 使用同一份发布镜像，避免平台间功能差异。

### 验证

- 覆盖用户级与项目级目标解析、九个 wrapper、共享运行时、重复安装保护、`--force` 备份和 `--dry-run`。
- 全量 pytest、插件校验、skill 校验、release note 校验与安装器 dry-run。

## v6.2.1 - 修复 Windows 下写章提交偶发的「拒绝访问」

发版范围：`v6.2.0..v6.2.1`。

### 给作者看的变化

- 修复 Windows 上写章提交时偶发的 `WinError 5（拒绝访问）`：`.webnovel/` 下的故事资料文件被 VSCode、杀毒软件或同步盘短暂占用时，系统会自动等待并重试，不再直接失败（#125）。
- 建议 VSCode 用户把 `**/.webnovel/**` 加入 `files.watcherExclude`，项目尽量不放同步盘目录，可进一步降低占用冲突。

### 是否需要改旧项目

不需要。已有书项目继续使用，无需任何迁移。

### 给维护者

- `atomic_write_json` 的 `os.replace` 遇 `PermissionError` 改为指数退避重试（约 2.6 秒窗口），穷尽后如实抛错；全部 JSON 投影共用该写入函数，一并受益。
- 新增 4 个针对性测试，含 Windows 真实句柄占用复现。

### 验证

- 全量 pytest 通过（774 passed）。
- 版本同步、发布说明与插件包校验通过。

## v6.2.0 - 写章结果更清楚，失败后更好恢复

发版范围：`v6.1.0..v6.2.0`。

### 给作者看的变化

- 写章、审查、规划和初始化结束后，最终报告更像写作助手的汇报：会说明已完成、部分完成、需要你处理或未完成。
- `/webnovel-write` 中断后，重复执行同一章会优先检查可信断点，尽量从失败位置继续，减少重写和误覆盖。
- 写章过程减少技术细节打扰；只有创作方向、事实取舍、文件覆盖风险或阻断问题需要裁决时才询问。
- 写作流程的上下文读取更克制，初始化、规划、写章、审查、查询等命令更聚焦，减少无关资料塞满上下文。
- 章节提交前后的中间结果校验更稳，能更早发现缺失的审查、事实提取或故事资料同步结果。
- 文档补充了最终报告读法、恢复边界、日志用途和常见运维入口。

### 是否需要改旧项目

不需要。已有书项目可以继续使用，不需要迁移 `.story-system/` 或 `.webnovel/` 数据。

### 给维护者

- 新增作者术语表、异常目录、审查作者视图、最终报告 helper、写章 run ledger、脱敏 run log。
- 新增 `user-report`、`run-ledger`、`run-log` 统一 CLI 子命令。
- 收紧 commit artifacts、projection writers、write-gate 和 postcommit 的结构化校验。
- 轻量化多个 Skill / Agent 的提示词，补充 reference loading map 和 region-read 规则。
- 增加 prompt integrity、unit tests、behavior eval，覆盖 artifact ownership、最小写章模式、projection retry、blocking review、断点续跑和日志脱敏。
- `Plugin Release` 工作流改为推送到 `master` 后自动发版，并保留手动兜底入口。

### 验证

- 相关 pytest 通过。
- behavior eval 通过。
- `compileall` 通过。
- `git diff --check` 通过。
- 版本同步和插件包校验通过。

## v6.1.0 - 项目体检更稳，出问题更容易定位

- 增加 doctor、project-status、write-gate、projection 重放、hooks、行为评估和插件包校验。
- 强化 Story System 运行时健康检查和 Marketplace 发布校验。

## v6.0.0 - Story System 主链上线，长篇事实更不容易写乱

- 上线合同种子、运行时合同、章节提交、事件审计和投影链路。
- 补齐主链相关集成测试。
