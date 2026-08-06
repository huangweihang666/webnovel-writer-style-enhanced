---
name: webnovel-style
description: 从用户本地小说样文建立项目级文风契约和机械画像，按场景选择短样文锚点，比较新章节的文风漂移，并从作者修订中提炼候选规则。适用于“模仿文风不准、AI 味重、建立或修订文风指南、用参考小说校准写法、比较 AI 初稿与作者改稿”等任务。
allowed-tools: Read Write Edit Grep Bash AskUserQuestion
---

# 网文文风建模

## 目标

在原 `webnovel-writer` 数据链上增加“样文 → 契约 → 起草 → 对比 → 作者修订反馈”闭环。机械画像只负责发现表层漂移，语义文风以作者确认的 `设定集/风格契约.md` 为真源。

## 根目录与兼容入口

先解析插件根和书项目根。Claude Code 使用 `${CLAUDE_PLUGIN_ROOT}`；其他 Agent 使用安装器提供的插件根，或从本 `SKILL.md` 向上两级定位包含 `scripts/webnovel.py` 的目录。禁止写死开发者机器路径。

```bash
export WEBNOVEL_PLUGIN_ROOT="${WEBNOVEL_PLUGIN_ROOT:-${CLAUDE_PLUGIN_ROOT:-}}"
if [ -z "${WEBNOVEL_PLUGIN_ROOT}" ] || [ ! -f "${WEBNOVEL_PLUGIN_ROOT}/scripts/webnovel.py" ]; then
  echo "ERROR: 请把 WEBNOVEL_PLUGIN_ROOT 设为包含 scripts/webnovel.py 的插件目录" >&2
  exit 1
fi
export SCRIPTS_DIR="${WEBNOVEL_PLUGIN_ROOT}/scripts"
export WORKSPACE_ROOT="${CLAUDE_PROJECT_DIR:-$PWD}"
export PROJECT_ROOT="$(python -X utf8 "${SCRIPTS_DIR}/webnovel.py" --project-root "${WORKSPACE_ROOT}" where)"
```

风格文件识别顺序由运行时统一处理：`.webnovel/style_config.json` 显式路径 → `设定集/风格契约.md` → `文风/文风铁律.md` → `设定集/文风.md` → 根目录 `文风.md`。不得因为名称不同静默回退到题材模板。

## 路由

- 用户提供参考样文、说“建立/校准文风” → 执行“建立画像与契约”。
- 用户给正文、说“不像/AI 味重/审文风” → 执行“审校章节”。
- 用户同时给 AI 初稿和作者修订稿 → 执行“从修订学习”。
- 用户只想查看现状 → 只读解析契约、画像和 `load-context`，不改文件。

首次建立或大改契约时读取 `references/style-dimensions.md`。从作者修订学习时读取 `references/revision-learning.md`。处理旧 v6、v7 或多 Agent 安装差异时读取 `references/compatibility.md`。

## 建立画像与契约

1. 读取现有风格文件和用户目标；若已有契约，先报告冲突，不覆盖。
2. 选择 12-24 个有代表性的章节做机械画像；应覆盖对话、推进、情绪、冲突和过渡，不只取同一种场景。样文不足时如实标记低置信度。
3. 运行：

```bash
python -X utf8 "${SCRIPTS_DIR}/webnovel.py" --project-root "${PROJECT_ROOT}" style profile \
  --reference "{REFERENCE_FILE_OR_DIR}" \
  --max-chapters 24 \
  --output ".webnovel/style_profile.json"
```

4. 阅读画像指标和少量代表段落，按 `references/style-dimensions.md` 生成契约草案。不能把“平实、自然、节奏明快、对话驱动”当成最终规则；每条必须说明“何时、怎么写、写到什么程度、避免什么”。
5. 展示契约草案和 3-6 条最关键差异，让作者确认。只有确认后才写入 `设定集/风格契约.md`；旧 `设定集/文风.md` 保留为来源，不删除。
6. 用同一章纲调用 `memory-contract load-context`，确认返回同时包含 `style_contract`、`style_profile`、`style_anchors`，并确认题材 `reasoning.style_priority` 未覆盖契约。

契约模板位于 `assets/风格契约模板.md`。复制后只填写有样文证据或作者明确要求的内容；未知项写“未确认”，不要编造。

## 审校章节

先运行机械对比：

```bash
python -X utf8 "${SCRIPTS_DIR}/webnovel.py" --project-root "${PROJECT_ROOT}" style compare \
  --draft "{CHAPTER_FILE}" \
  --output ".webnovel/tmp/style_comparison.json"
```

然后结合契约逐项检查：叙述距离、句段节奏、对话功能、心理呈现、具体数字与规则、办事过程、修辞/氛围句、宏观推进量、结尾收束。每个偏差必须引用待审正文的短证据，并说明它违反哪条契约或哪个画像区间。

修改时只动有证据的段落，不改变剧情事实。改完最多复跑一次机械对比；为了刷指标而堆数字、拆碎句子或删除必要解释，视为失败。最终分开报告：

- 契约语义偏差：需要修正。
- 机械 DRIFT：需要结合场景判断。
- 本章合理例外：给出理由，不偷偷改契约。

## 从修订学习

1. 对齐同一章的 AI 初稿与作者修订稿，先排除纯错别字和剧情事实改动。
2. 找出重复、方向一致的表达变化；按 `references/revision-learning.md` 生成候选规则。
3. 候选规则至少回答：触发场景、原写法问题、目标写法、反例边界、证据章号。
4. 让作者确认“加入长期规则 / 仅本章例外 / 忽略”。未经确认不得改契约。
5. 确认的局部偏好用原命令写入项目记忆；跨场景稳定规则才升级进 `设定集/风格契约.md`：

```bash
python -X utf8 "${SCRIPTS_DIR}/webnovel.py" --project-root "${PROJECT_ROOT}" project-memory add-pattern \
  --pattern-type "{pattern_type}" \
  --description "{confirmed_rule}" \
  --category "文风修订" \
  --importance "{high|medium|low}"
```

## 样文与版权边界

- 样文只在用户本地读取；插件包不收录参考小说。
- 只提炼可迁移的高层特征，不复制签名句、连续措辞、专有名词、人物或剧情事实。
- 输出与参考作品必须保持原创差异；用户要求逐字复刻时，改为提供高层风格契约和原创表达。

## 成功标准

1. `memory-contract load-context` 能看到真实风格文件，不再静默丢失。
2. `.webnovel/style_profile.json` 可重复生成且不含开发者绝对路径。
3. `context-agent` 在起草前消费契约、画像和场景锚点。
4. 写后生成 `.webnovel/tmp/style_comparison.json`，语义偏差与机械漂移分开处理。
5. 作者修订只产生“待确认规则”，不会自动污染长期记忆。
