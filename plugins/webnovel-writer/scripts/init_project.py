#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
网文项目初始化脚本

目标：
- 生成可运行的项目结构（webnovel-project）
- 创建/更新 .webnovel/state.json（初始化配置与兼容读模型）
- 生成基础设定集与大纲模板文件（供 /webnovel-plan 与 /webnovel-write 使用）

说明：
- 该脚本是命令 /webnovel-init 的“唯一允许的文件生成入口”（与命令文档保持一致）。
- 生成的内容以“模板骨架”为主，便于 AI/作者后续补全；但保证所有关键文件存在。
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from runtime_compat import enable_windows_utf8_stdio
from typing import Any, Dict, List
import re

# 安全修复：导入安全工具函数
from security_utils import sanitize_commit_message, atomic_write_json, is_git_available
from project_locator import write_current_project_pointer
from genre_taxonomy import resolve_genre_input, resolve_template_stems


# Windows 编码兼容性修复
if sys.platform == "win32":
    enable_windows_utf8_stdio()


_ASCII_LETTER_RE = re.compile(r"[A-Za-z]")


def _validate_initial_genre_source(genre: str) -> str:
    normalized = str(genre or "").strip()
    if _ASCII_LETTER_RE.search(normalized):
        raise SystemExit(
            "题材必须使用中文名称，不能使用英文 profile key "
            f"'{normalized}'。例如：规则怪谈、悬疑、玄幻。"
        )
    return normalized


def _read_text_if_exists(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


def _write_text_if_missing(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        return
    path.write_text(content, encoding="utf-8")


def _split_genre_keys(genre: str) -> list[str]:
    raw = (genre or "").strip()
    if not raw:
        return []
    # 支持复合题材：A+B / A+B / A、B / A与B
    raw = re.sub(r"[＋/、]", "+", raw)
    raw = raw.replace("与", "+")
    parts = [p.strip() for p in raw.split("+") if p.strip()]
    return parts or [raw]


def _normalize_genre_key(key: str) -> str:
    stems = resolve_template_stems(key)
    return stems[0] if stems else key


def _apply_label_replacements(text: str, replacements: Dict[str, str]) -> str:
    if not text or not replacements:
        return text
    lines = text.splitlines()
    for i, line in enumerate(lines):
        stripped = line.lstrip()
        for label, value in replacements.items():
            if not value:
                continue
            prefix = f"- {label}："
            if stripped.startswith(prefix):
                leading = line[: len(line) - len(stripped)]
                lines[i] = f"{leading}{prefix}{value}"
    return "\n".join(lines)


def _parse_tier_map(raw: str) -> Dict[str, str]:
    result: Dict[str, str] = {}
    if not raw:
        return result
    for part in raw.split(";"):
        part = part.strip()
        if not part:
            continue
        if ":" in part:
            key, val = part.split(":", 1)
            result[key.strip()] = val.strip()
    return result


def _needs_protagonist_group(protagonist_structure: str) -> bool:
    text = (protagonist_structure or "").strip()
    return any(marker in text for marker in ("主角组", "双主角", "多主角", "群像主角"))


def _needs_heroine_card(heroine_config: str, heroine_names: str) -> bool:
    text = (heroine_config or "").strip().lower()
    if text in {"无", "无女主", "none", "no heroine"}:
        return False
    return bool((heroine_names or "").strip() or text)


def _render_team_rows(names: List[str], roles: List[str]) -> List[str]:
    rows = []
    for idx, name in enumerate(names):
        role = roles[idx] if idx < len(roles) else ""
        rows.append(f"| {name} | {role or '主线/副线'} | | | |")
    return rows


def _style_value(value: str, fallback: str = "未确认") -> str:
    normalized = (value or "").strip()
    return normalized or fallback


def _style_threshold(profile: Dict[str, Any] | None, key: str) -> str:
    if not profile:
        return "未确认（未提供本地样文，不生成机械指标）"
    for threshold in profile.get("thresholds", []):
        if threshold.get("key") != key:
            continue
        mode = threshold.get("mode")
        if mode == "range":
            return f"{threshold.get('min')}–{threshold.get('max')}"
        if mode == "min":
            return f"≥ {threshold.get('min')}"
        if mode == "max":
            return f"≤ {threshold.get('max')}"
    return "未确认"


def _render_style_contract(
    *,
    title: str,
    style_source: str,
    style_summary: str,
    style_pov: str,
    style_rhythm: str,
    style_dialogue: str,
    style_psychology: str,
    style_process: str,
    style_rhetoric: str,
    style_emotion: str,
    style_pacing: str,
    style_avoid: str,
    style_exceptions: str,
    profile: Dict[str, Any] | None,
) -> str:
    has_confirmed_preferences = any(
        (value or "").strip()
        for value in (
            style_summary,
            style_pov,
            style_rhythm,
            style_dialogue,
            style_psychology,
            style_process,
            style_rhetoric,
            style_emotion,
            style_pacing,
            style_avoid,
        )
    )
    if profile:
        status = "初始化契约已生成；机械画像已建立，待作者按试写结果校准"
    elif has_confirmed_preferences:
        status = "用户确认的初始契约；待样文或作者改稿校准"
    else:
        status = "初始化骨架已生成；待作者确认具体文风"

    source_names = [str(item) for item in (profile or {}).get("sources", []) if item]
    reference_note = "、".join(source_names) if source_names else "未提供本地样文"
    sample_count = (profile or {}).get("metrics", {}).get("sample_count", 0)
    evidence_note = (
        f"本地样文：{reference_note}；分析样本数：{sample_count}。"
        if profile
        else "当前只有作者偏好，没有机械画像；不得把未测量指标写成事实。"
    )

    return "\n".join(
        [
            "# 文风契约",
            "",
            f"> 项目：{title}",
            f"> 状态：{status}",
            f"> 文风来源：{_style_value(style_source)}",
            f"> 参考样文：{reference_note}",
            "> 机械画像：`.webnovel/style_profile.json`（仅在提供可读样文时生成）",
            "> 优先级：作者本次明确要求 > 本契约 > 作者修订记忆 > 题材默认与通用 Anti-AI 建议",
            "",
            "## 零、整体调性",
            "",
            f"- 必须：{_style_value(style_summary)}",
            f"- 全局禁区：{_style_value(style_avoid)}",
            "",
            "## 一、叙述距离与视角",
            "",
            "- 触发：所有正文场景；切换视角时必须有清晰边界。",
            f"- 必须：{_style_value(style_pov)}",
            "- 避免：无提示跳视角、为解释设定突然拉远叙述距离。",
            f"- 例外：{_style_value(style_exceptions)}",
            "",
            "## 二、句子与段落节奏",
            "",
            "- 触发：叙述、动作、转场与信息说明。",
            f"- 必须：{_style_value(style_rhythm)}",
            "- 避免：为了显得有节奏而机械切碎句子，或连续使用同构句。",
            f"- 例外：{_style_value(style_exceptions)}",
            "",
            "## 三、对话功能与人物口吻",
            "",
            "- 触发：人物对话、群聊、谈判与冲突场景。",
            f"- 必须：{_style_value(style_dialogue)}",
            "- 避免：所有角色共用同一种口吻；用对话重复读者已知信息。",
            f"- 例外：{_style_value(style_exceptions)}",
            "",
            "## 四、心理呈现",
            "",
            "- 触发：人物判断、情绪变化和决策。",
            f"- 必须：{_style_value(style_psychology)}",
            "- 避免：用长段内心独白替代动作、选择和后果。",
            f"- 例外：{_style_value(style_exceptions)}",
            "",
            "## 五、具体数字、规则与办事过程",
            "",
            "- 触发：经营、升级、交易、调查、战术与制度说明。",
            f"- 必须：{_style_value(style_process)}",
            "- 避免：只报结果、不写关键步骤；或为凑细节堆无意义数字。",
            f"- 例外：{_style_value(style_exceptions)}",
            "",
            "## 六、修辞、氛围与 Anti-AI 禁区",
            "",
            "- 触发：环境、外貌、高潮、压迫感与章节收束。",
            f"- 必须：{_style_value(style_rhetoric)}",
            f"- 避免：{_style_value(style_avoid, '模板化 AI 意象、空泛升华、无依据的氛围句。')}",
            f"- 例外：{_style_value(style_exceptions)}",
            "",
            "## 七、幽默与情绪",
            "",
            "- 触发：轻松段落、情绪兑现、人物关系推进。",
            f"- 必须：{_style_value(style_emotion)}",
            "- 避免：旁白替读者宣布情绪；在严肃节点强插网络梗。",
            f"- 例外：{_style_value(style_exceptions)}",
            "",
            "## 八、章节推进、转场与收束",
            "",
            "- 触发：场景切换、信息投放、章节开头与结尾。",
            f"- 必须：{_style_value(style_pacing)}",
            "- 避免：无事件增量的空转；每章都用同一种悬念句收尾。",
            f"- 例外：{_style_value(style_exceptions)}",
            "",
            "## 九、关键机械区间",
            "",
            f"- 平均句长：{_style_threshold(profile, 'avg_sentence_length')}",
            f"- 平均段长：{_style_threshold(profile, 'avg_paragraph_length')}",
            f"- 对话字符占比：{_style_threshold(profile, 'dialogue_share')}",
            f"- 具体数字/量词密度：{_style_threshold(profile, 'concrete_number_per_1k')}",
            f"- 过程连接密度：{_style_threshold(profile, 'process_per_1k')}",
            f"- 比喻标记密度上限：{_style_threshold(profile, 'figurative_per_1k')}",
            f"- 模板化 AI 意象密度上限：{_style_threshold(profile, 'cliche_ai_per_1k')}",
            "",
            "## 十、合理例外",
            "",
            f"- {_style_value(style_exceptions)}",
            "",
            "## 十一、证据索引",
            "",
            f"- {evidence_note}",
            "- 只记录样文章号、场景类型或作者反馈，不粘贴长段正文。",
            "",
        ]
    )


def _ensure_state_schema(state: Dict[str, Any]) -> Dict[str, Any]:
    """确保 state.json 具备 v5.1 架构所需的字段集合（v5.4 沿用）。

    v5.1 变更:
    - entities_v3 和 alias_index 已迁移到 index.db，不再存储在 state.json
    - structured_relationships 已迁移到 index.db relationships 表
    - state.json 保持精简 (< 5KB)
    """
    state.setdefault("project_info", {})
    state.setdefault("progress", {})
    state.setdefault("protagonist_state", {})
    state.setdefault("relationships", {})  # update_state.py 需要此字段
    state.setdefault("disambiguation_warnings", [])
    state.setdefault("disambiguation_pending", [])
    state.setdefault("world_settings", {"power_system": [], "factions": [], "locations": []})
    state.setdefault("plot_threads", {"active_threads": [], "foreshadowing": []})
    state.setdefault("review_checkpoints", [])
    state.setdefault("chapter_meta", {})
    state.setdefault(
        "strand_tracker",
        {
            "last_quest_chapter": 0,
            "last_fire_chapter": 0,
            "last_constellation_chapter": 0,
            "current_dominant": "quest",
            "chapters_since_switch": 0,
            "history": [],
        },
    )
    # v5.1: entities_v3, alias_index, structured_relationships 已迁移到 index.db
    # 不再在 state.json 中初始化这些字段

    # progress schema evolution
    state["progress"].setdefault("current_chapter", 0)
    state["progress"].setdefault("total_words", 0)
    state["progress"].setdefault("last_updated", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    state["progress"].setdefault("volumes_completed", [])
    state["progress"].setdefault("current_volume", 1)
    state["progress"].setdefault("volumes_planned", [])

    # protagonist schema evolution
    ps = state["protagonist_state"]
    ps.setdefault("name", "")
    ps.setdefault("power", {"realm": "", "layer": 1, "bottleneck": ""})
    ps.setdefault("location", {"current": "", "last_chapter": 0})
    ps.setdefault("golden_finger", {"name": "", "level": 1, "cooldown": 0, "skills": []})
    ps.setdefault("attributes", {})

    return state


def _build_master_outline(target_chapters: int, *, chapters_per_volume: int = 50) -> str:
    volumes = (target_chapters - 1) // chapters_per_volume + 1 if target_chapters > 0 else 1
    lines: list[str] = [
        "# 总纲",
        "",
        "> 本文件为“总纲骨架”，用于 /webnovel-plan 细化为卷大纲与章纲。",
        "",
        "## 卷结构",
        "",
    ]

    for v in range(1, volumes + 1):
        start = (v - 1) * chapters_per_volume + 1
        end = min(v * chapters_per_volume, target_chapters)
        lines.extend(
            [
                f"### 第{v}卷（第{start}-{end}章）",
                "- 核心冲突：",
                "- 关键爽点：",
                "- 卷末高潮：",
                "- 主要登场角色：",
                "- 关键伏笔（埋/收）：",
                "",
            ]
        )

    return "\n".join(lines).rstrip() + "\n"


def _inject_volume_rows(template_text: str, target_chapters: int, *, chapters_per_volume: int = 50) -> str:
    """在总纲模板的卷表中只注入首卷行（后续卷由规划完成后写回）。"""
    lines = template_text.splitlines()
    header_idx = None
    for i, line in enumerate(lines):
        if line.strip().startswith("| 卷号"):
            header_idx = i
            break
    if header_idx is None:
        return template_text

    insert_idx = header_idx + 2 if header_idx + 1 < len(lines) else len(lines)
    end = min(chapters_per_volume, target_chapters) if target_chapters > 0 else chapters_per_volume
    rows = [f"| 1 | | 第1-{end}章 | | |"]

    # 避免重复插入（若模板已有数据行）
    existing = {line.strip() for line in lines}
    rows = [r for r in rows if r.strip() not in existing]
    return "\n".join(lines[:insert_idx] + rows + lines[insert_idx:])


def init_project(
    project_dir: str,
    title: str,
    genre: str,
    *,
    protagonist_name: str = "",
    target_words: int = 2_000_000,
    target_chapters: int = 600,
    golden_finger_name: str = "",
    golden_finger_type: str = "",
    golden_finger_style: str = "",
    core_selling_points: str = "",
    protagonist_structure: str = "",
    heroine_config: str = "",
    heroine_names: str = "",
    heroine_role: str = "",
    co_protagonists: str = "",
    co_protagonist_roles: str = "",
    antagonist_tiers: str = "",
    world_scale: str = "",
    factions: str = "",
    power_system_type: str = "",
    social_class: str = "",
    resource_distribution: str = "",
    gf_visibility: str = "",
    gf_irreversible_cost: str = "",
    protagonist_desire: str = "",
    protagonist_flaw: str = "",
    protagonist_archetype: str = "",
    antagonist_level: str = "",
    target_reader: str = "",
    platform: str = "",
    currency_system: str = "",
    currency_exchange: str = "",
    sect_hierarchy: str = "",
    cultivation_chain: str = "",
    cultivation_subtiers: str = "",
    style_source: str = "",
    style_summary: str = "",
    style_pov: str = "",
    style_rhythm: str = "",
    style_dialogue: str = "",
    style_psychology: str = "",
    style_process: str = "",
    style_rhetoric: str = "",
    style_emotion: str = "",
    style_pacing: str = "",
    style_avoid: str = "",
    style_exceptions: str = "",
    style_references: List[str] | None = None,
    style_max_chapters: int = 24,
) -> None:
    project_path = Path(project_dir).expanduser().resolve()
    if ".claude" in project_path.parts:
        raise SystemExit("Refusing to initialize a project inside .claude. Choose a different directory.")
    genre = _validate_initial_genre_source(genre)
    genre_resolution = resolve_genre_input(genre)
    canonical_genre = genre_resolution.canonical_genre or genre

    style_reference_paths = [Path(item).expanduser().resolve() for item in (style_references or [])]
    style_profile: Dict[str, Any] | None = None
    if style_reference_paths:
        try:
            from data_modules.style_profile import build_profile

            style_profile = build_profile(style_reference_paths, max_chapters=style_max_chapters)
        except (FileNotFoundError, OSError, UnicodeError, ValueError) as exc:
            raise SystemExit(f"无法从本地样文建立文风画像：{exc}") from exc

    project_path.mkdir(parents=True, exist_ok=True)

    # 目录结构（同时兼容“卷目录”与后续扩展）
    directories = [
        ".webnovel/backups",
        ".webnovel/archive",
        ".webnovel/summaries",
        "设定集",
        "大纲",
        "正文",
        "审查报告",
    ]
    for dir_path in directories:
        (project_path / dir_path).mkdir(parents=True, exist_ok=True)

    # state.json（创建或增量补齐）
    state_path = project_path / ".webnovel" / "state.json"
    if state_path.exists():
        try:
            state: Dict[str, Any] = json.loads(state_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            corrupt_path = state_path.with_name(f"state.corrupt_{timestamp}.json")
            shutil.copy2(state_path, corrupt_path)
            print(f"⚠️ 原 state.json 已损坏，已另存为 {corrupt_path} 供手工抢救")
            state = {}
    else:
        state = {}

    state = _ensure_state_schema(state)
    created_at = state.get("project_info", {}).get("created_at") or datetime.now().strftime("%Y-%m-%d")

    state["project_info"].update(
        {
            "title": title,
            "genre": canonical_genre,
            "genre_label": genre,
            "genre_tags": {
                "route": genre_resolution.route_tags,
                "trope": genre_resolution.trope_tags,
                "format": genre_resolution.format_tags,
                "templates": [Path(name).stem for name in genre_resolution.template_files],
            },
            "created_at": created_at,
            "target_words": int(target_words),
            "target_chapters": int(target_chapters),
            # 下面字段属于“初始化元信息”，不影响运行时脚本
            "golden_finger_name": golden_finger_name,
            "golden_finger_type": golden_finger_type,
            "golden_finger_style": golden_finger_style,
            "core_selling_points": core_selling_points,
            "protagonist_structure": protagonist_structure,
            "heroine_config": heroine_config,
            "heroine_names": heroine_names,
            "heroine_role": heroine_role,
            "co_protagonists": co_protagonists,
            "co_protagonist_roles": co_protagonist_roles,
            "antagonist_tiers": antagonist_tiers,
            "world_scale": world_scale,
            "factions": factions,
            "power_system_type": power_system_type,
            "social_class": social_class,
            "resource_distribution": resource_distribution,
            "gf_visibility": gf_visibility,
            "gf_irreversible_cost": gf_irreversible_cost,
            "target_reader": target_reader,
            "platform": platform,
            "currency_system": currency_system,
            "currency_exchange": currency_exchange,
            "sect_hierarchy": sect_hierarchy,
            "cultivation_chain": cultivation_chain,
            "cultivation_subtiers": cultivation_subtiers,
            "style": {
                "source": _style_value(style_source),
                "summary": style_summary,
                "pov": style_pov,
                "rhythm": style_rhythm,
                "dialogue": style_dialogue,
                "psychology": style_psychology,
                "process": style_process,
                "rhetoric": style_rhetoric,
                "emotion": style_emotion,
                "pacing": style_pacing,
                "avoid": style_avoid,
                "exceptions": style_exceptions,
                "reference_names": [path.name for path in style_reference_paths],
                "profile_status": "ready" if style_profile else "not_generated",
            },
        }
    )

    if protagonist_name:
        state["protagonist_state"]["name"] = protagonist_name

    gf_type_norm = (golden_finger_type or "").strip()
    if gf_type_norm in {"无", "无金手指", "none"}:
        state["protagonist_state"]["golden_finger"]["name"] = "无金手指"
        state["protagonist_state"]["golden_finger"]["level"] = 0
        state["protagonist_state"]["golden_finger"]["cooldown"] = 0
    elif golden_finger_name:
        state["protagonist_state"]["golden_finger"]["name"] = golden_finger_name

    # 确保 golden_finger 字段存在且可编辑
    if not state["protagonist_state"]["golden_finger"].get("name"):
        state["protagonist_state"]["golden_finger"]["name"] = "未命名金手指"

    state["progress"]["last_updated"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    state_path.parent.mkdir(parents=True, exist_ok=True)
    # 使用原子化写入（初始化不需要备份旧文件）
    atomic_write_json(state_path, state, use_lock=True, backup=False)

    # 读取内置模板（可选）
    script_dir = Path(__file__).resolve().parent
    templates_dir = script_dir.parent / "templates"
    output_templates_dir = templates_dir / "output"
    genre_key = (genre or "").strip()
    template_files = list(genre_resolution.template_files)
    if not template_files:
        template_files = [f"{_normalize_genre_key(k)}.md" for k in _split_genre_keys(genre_key)]
    genre_templates = []
    seen = set()
    for template_file in template_files:
        if not template_file or template_file in seen:
            continue
        seen.add(template_file)
        template_text = _read_text_if_exists(templates_dir / "genres" / template_file)
        if template_text:
            genre_templates.append(template_text.strip())
    genre_template = "\n\n---\n\n".join(genre_templates)
    output_worldview = _read_text_if_exists(output_templates_dir / "设定集-世界观.md")
    output_power = _read_text_if_exists(output_templates_dir / "设定集-力量体系.md")
    output_protagonist = _read_text_if_exists(output_templates_dir / "设定集-主角卡.md")
    output_heroine = _read_text_if_exists(output_templates_dir / "设定集-女主卡.md")
    output_team = _read_text_if_exists(output_templates_dir / "设定集-主角组.md")
    output_outline = _read_text_if_exists(output_templates_dir / "大纲-总纲.md")
    output_antagonist = _read_text_if_exists(output_templates_dir / "设定集-反派设计.md")

    # 基础文件（只在缺失时生成，避免覆盖已有内容）
    now = datetime.now().strftime("%Y-%m-%d")

    worldview_content = output_worldview.strip() if output_worldview else ""
    if not worldview_content:
        worldview_content = "\n".join(
            [
                "# 世界观",
                "",
                f"> 项目：{title}｜题材：{genre}｜创建：{now}",
                "",
                "## 一句话世界观",
                "- （用一句话说明世界的核心规则与卖点）",
                "",
                "## 核心规则（设定即物理）",
                "- 规则1：",
                "- 规则2：",
                "- 规则3：",
                "",
                "## 势力与地理（简版）",
                "- 主要势力：",
                "- 关键地点：",
                "",
                "## 参考题材模板（可删/可改）",
                "",
                (genre_template.strip() + "\n") if genre_template else "（未找到对应题材模板，可自行补充）\n",
            ]
        ).rstrip() + "\n"
    else:
        worldview_content = _apply_label_replacements(
            worldview_content,
            {
                "大陆/位面数量": world_scale,
                "核心势力": factions,
                "社会阶层": social_class,
                "资源分配规则": resource_distribution,
                "宗门/组织层级": sect_hierarchy,
                "货币体系": currency_system,
                "兑换规则": currency_exchange,
            },
        )
        if genre_template:
            worldview_content = (
                worldview_content.rstrip()
                + "\n\n## 参考题材模板（可删/可改）\n\n"
                + genre_template.strip()
                + "\n"
            )
    _write_text_if_missing(
        project_path / "设定集" / "世界观.md",
        worldview_content,
    )

    power_content = output_power.strip() if output_power else ""
    if not power_content:
        power_content = "\n".join(
            [
                "# 力量体系",
                "",
                f"> 项目：{title}｜题材：{genre}｜创建：{now}",
                "",
                "## 等级/境界划分",
                "- （列出从弱到强的等级，含突破条件与代价）",
                "",
                "## 技能/招式规则",
                "- 获得方式：",
                "- 成本与副作用：",
                "- 进阶与组合：",
                "",
                "## 禁止事项（防崩坏）",
                "- 未达等级不得使用高阶能力（设定即物理）",
                "- 新增能力必须申报并入库（发明需申报）",
                "",
            ]
        ).rstrip() + "\n"
    else:
        power_content = _apply_label_replacements(
            power_content,
            {
                "体系类型": power_system_type,
                "典型境界链（可选）": cultivation_chain,
                "小境界划分": cultivation_subtiers,
            },
        )
    _write_text_if_missing(
        project_path / "设定集" / "力量体系.md",
        power_content,
    )

    protagonist_content = output_protagonist.strip() if output_protagonist else ""
    if not protagonist_content:
        protagonist_content = "\n".join(
            [
                "# 主角卡",
                "",
                f"> 主角：{protagonist_name or '（待填写）'}｜项目：{title}｜创建：{now}",
                "",
                "## 三要素",
                f"- 欲望：{protagonist_desire or '（待填写）'}",
                f"- 弱点：{protagonist_flaw or '（待填写）'}",
                f"- 人设类型：{protagonist_archetype or '（待填写）'}",
                "",
                "## 初始状态（开局）",
                "- 身份：",
                "- 资源：",
                "- 约束：",
                "",
                "## 金手指概览",
                f"- 称呼：{golden_finger_name or '（待填写）'}",
                f"- 类型：{golden_finger_type or '（待填写）'}",
                f"- 风格：{golden_finger_style or '（待填写）'}",
                "- 成长曲线：",
                "",
            ]
        ).rstrip() + "\n"
    else:
        protagonist_content = _apply_label_replacements(
            protagonist_content,
            {
                "姓名": protagonist_name,
                "真正渴望（可能不自知）": protagonist_desire,
                "性格缺陷": protagonist_flaw,
            },
        )
    _write_text_if_missing(
        project_path / "设定集" / "主角卡.md",
        protagonist_content,
    )

    heroine_content = output_heroine.strip() if output_heroine else ""
    if heroine_content and _needs_heroine_card(heroine_config, heroine_names):
        heroine_content = _apply_label_replacements(
            heroine_content,
            {
                "姓名": heroine_names,
                "与主角关系定位（对手/盟友/共谋/牵制）": heroine_role,
            },
        )
        _write_text_if_missing(project_path / "设定集" / "女主卡.md", heroine_content)

    team_content = output_team.strip() if output_team else ""
    if team_content and _needs_protagonist_group(protagonist_structure):
        names = [n.strip() for n in co_protagonists.split(",") if n.strip()] if co_protagonists else []
        roles = [r.strip() for r in co_protagonist_roles.split(",") if r.strip()] if co_protagonist_roles else []
        if names:
            lines = team_content.splitlines()
            new_rows = _render_team_rows(names, roles)
            replaced = False
            out_lines: List[str] = []
            for line in lines:
                if line.strip().startswith("| 主角A"):
                    out_lines.extend(new_rows)
                    replaced = True
                    continue
                if replaced and line.strip().startswith("| 主角"):
                    continue
                out_lines.append(line)
            team_content = "\n".join(out_lines)
        _write_text_if_missing(
            project_path / "设定集" / "主角组.md",
            team_content,
        )

    antagonist_content = output_antagonist.strip() if output_antagonist else ""
    if not antagonist_content:
        antagonist_content = "\n".join(
            [
                "# 反派设计",
                "",
                f"> 项目：{title}｜创建：{now}",
                "",
                f"- 反派等级：{antagonist_level or '（待填写）'}",
                "- 动机：",
                "- 资源/势力：",
                "- 与主角的镜像关系：",
                "- 终局：",
                "",
            ]
        ).rstrip() + "\n"
    else:
        tier_map = _parse_tier_map(antagonist_tiers)
        if tier_map:
            lines = antagonist_content.splitlines()
            out_lines = []
            for line in lines:
                if line.strip().startswith("| 小反派"):
                    name = tier_map.get("小反派", "")
                    out_lines.append(f"| 小反派 | {name} | 前期 | | |")
                    continue
                if line.strip().startswith("| 中反派"):
                    name = tier_map.get("中反派", "")
                    out_lines.append(f"| 中反派 | {name} | 中期 | | |")
                    continue
                if line.strip().startswith("| 大反派"):
                    name = tier_map.get("大反派", "")
                    out_lines.append(f"| 大反派 | {name} | 后期 | | |")
                    continue
                out_lines.append(line)
            antagonist_content = "\n".join(out_lines)
    _write_text_if_missing(project_path / "设定集" / "反派设计.md", antagonist_content)

    style_contract = _render_style_contract(
        title=title,
        style_source=style_source,
        style_summary=style_summary,
        style_pov=style_pov,
        style_rhythm=style_rhythm,
        style_dialogue=style_dialogue,
        style_psychology=style_psychology,
        style_process=style_process,
        style_rhetoric=style_rhetoric,
        style_emotion=style_emotion,
        style_pacing=style_pacing,
        style_avoid=style_avoid,
        style_exceptions=style_exceptions,
        profile=style_profile,
    )
    _write_text_if_missing(project_path / "设定集" / "风格契约.md", style_contract)
    if style_profile:
        from data_modules.style_profile import save_profile

        save_profile(project_path, style_profile)

    outline_content = output_outline.strip() if output_outline else ""
    if outline_content:
        outline_content = _inject_volume_rows(outline_content, int(target_chapters)).rstrip() + "\n"
    else:
        outline_content = _build_master_outline(int(target_chapters))
    _write_text_if_missing(project_path / "大纲" / "总纲.md", outline_content)

    # 生成环境变量模板（不写入真实密钥）
    _write_text_if_missing(
        project_path / ".env.example",
        "\n".join(
            [
                "# Webnovel Writer 配置示例（复制为 .env 后填写）",
                "# 注意：请勿将包含真实 API_KEY 的 .env 提交到版本库。",
                "",
                "# Embedding",
                "EMBED_BASE_URL=https://api-inference.modelscope.cn/v1",
                "EMBED_MODEL=Qwen/Qwen3-Embedding-8B",
                "EMBED_API_KEY=",
                "",
                "# Rerank",
                "RERANK_BASE_URL=https://api.jina.ai/v1",
                "RERANK_MODEL=jina-reranker-v3",
                "RERANK_API_KEY=",
                "",
            ]
        )
        + "\n",
    )

    # Git 初始化（仅当项目目录内尚无 .git 且 Git 可用）
    git_dir = project_path / ".git"
    if not git_dir.exists():
        if not is_git_available():
            print("\n⚠️  Git 不可用，跳过版本控制初始化")
            print("💡 如需启用 Git 版本控制，请安装 Git: https://git-scm.com/")
        else:
            print("\nInitializing Git repository...")
            try:
                subprocess.run(["git", "init"], cwd=project_path, check=True, capture_output=True, text=True)

                gitignore_file = project_path / ".gitignore"
                if not gitignore_file.exists():
                    gitignore_file.write_text(
                        """# Python
__pycache__/
*.py[cod]
*.so

# Env (keep .env.example)
.env
.env.*
!.env.example

# Temporary files
*.tmp
*.bak
.DS_Store

# IDE
.vscode/
.idea/

# Don't ignore .webnovel (we need to track state.json)
# But ignore cache files
.webnovel/context_cache.json
.webnovel/*.lock
.webnovel/*.bak
""",
                        encoding="utf-8",
                    )

                subprocess.run(["git", "add", "."], cwd=project_path, check=True, capture_output=True)
                # 安全修复：清理 title 防止命令注入
                safe_title = sanitize_commit_message(title)
                subprocess.run(
                    ["git", "commit", "-m", f"初始化网文项目：{safe_title}"],
                    cwd=project_path,
                    check=True,
                    capture_output=True,
                )
                print("Git initialized.")
            except subprocess.CalledProcessError as e:
                print(f"Git init failed (non-fatal): {e}")

    # 记录工作区默认项目指针（非阻断）
    try:
        pointer_file = write_current_project_pointer(project_path)
        if pointer_file is not None:
            print(f"Default project pointer updated: {pointer_file}")
    except Exception as e:
        print(f"Default project pointer update failed (non-fatal): {e}")

    print(f"\nProject initialized at: {project_path}")
    print("Key files:")
    print(" - .webnovel/state.json")
    print(" - 设定集/世界观.md")
    print(" - 设定集/力量体系.md")
    print(" - 设定集/主角卡.md")
    print(" - 设定集/风格契约.md")
    if style_profile:
        print(" - .webnovel/style_profile.json")
    print(" - 大纲/总纲.md")


def main() -> None:
    parser = argparse.ArgumentParser(description="网文项目初始化脚本（生成项目结构 + state.json + 基础模板）")
    parser.add_argument("project_dir", help="项目目录（建议 ./webnovel-project）")
    parser.add_argument("title", help="小说标题")
    parser.add_argument(
        "genre",
        help="题材类型（可用“+”组合，如：都市脑洞+规则怪谈；示例：修仙/系统流/都市异能/古言/现实题材）",
    )

    parser.add_argument("--protagonist-name", default="", help="主角姓名")
    parser.add_argument("--target-words", type=int, default=2_000_000, help="目标总字数（默认 2000000）")
    parser.add_argument("--target-chapters", type=int, default=600, help="目标总章节数（默认 600）")

    parser.add_argument("--golden-finger-name", default="", help="金手指称呼/系统名（建议读者可见的代号）")
    parser.add_argument("--golden-finger-type", default="", help="金手指类型（如 系统流/鉴定流/签到流）")
    parser.add_argument("--golden-finger-style", default="", help="金手指风格（如 冷漠工具型/毒舌吐槽型）")
    parser.add_argument("--core-selling-points", default="", help="核心卖点（逗号分隔）")
    parser.add_argument("--protagonist-structure", default="", help="主角结构（单主角/多主角）")
    parser.add_argument("--heroine-config", default="", help="女主配置（无女主/单女主/多女主）")
    parser.add_argument("--heroine-names", default="", help="女主姓名（多个用逗号分隔）")
    parser.add_argument("--heroine-role", default="", help="女主定位（事业线/情感线/对抗线）")
    parser.add_argument("--co-protagonists", default="", help="多主角姓名（逗号分隔）")
    parser.add_argument("--co-protagonist-roles", default="", help="多主角定位（逗号分隔）")
    parser.add_argument("--antagonist-tiers", default="", help="反派分层（如 小反派:张三;中反派:李四;大反派:王五）")
    parser.add_argument("--world-scale", default="", help="世界规模")
    parser.add_argument("--factions", default="", help="势力格局/核心势力")
    parser.add_argument("--power-system-type", default="", help="力量体系类型")
    parser.add_argument("--social-class", default="", help="社会阶层")
    parser.add_argument("--resource-distribution", default="", help="资源分配")
    parser.add_argument("--gf-visibility", default="", help="金手指可见度（明牌/半明牌/暗牌）")
    parser.add_argument("--gf-irreversible-cost", default="", help="金手指不可逆代价")
    parser.add_argument("--currency-system", default="", help="货币体系")
    parser.add_argument("--currency-exchange", default="", help="货币兑换/面值规则")
    parser.add_argument("--sect-hierarchy", default="", help="宗门/组织层级")
    parser.add_argument("--cultivation-chain", default="", help="典型境界链")
    parser.add_argument("--cultivation-subtiers", default="", help="小境界划分（初/中/后/巅 等）")

    # 文风初始化：始终生成风格契约；提供样文时同时生成机械画像。
    parser.add_argument("--style-source", default="", help="文风来源（原创偏好/本地样文/混合）")
    parser.add_argument("--style-summary", default="", help="整体调性与核心文风要求")
    parser.add_argument("--style-pov", default="", help="叙述视角与叙述距离")
    parser.add_argument("--style-rhythm", default="", help="句子与段落节奏")
    parser.add_argument("--style-dialogue", default="", help="对话功能与人物口吻")
    parser.add_argument("--style-psychology", default="", help="心理活动呈现方式")
    parser.add_argument("--style-process", default="", help="数字、规则与办事过程写法")
    parser.add_argument("--style-rhetoric", default="", help="修辞与氛围写法")
    parser.add_argument("--style-emotion", default="", help="幽默与情绪表达方式")
    parser.add_argument("--style-pacing", default="", help="章节推进、转场与收束方式")
    parser.add_argument("--style-avoid", default="", help="全局文风禁区")
    parser.add_argument("--style-exceptions", default="", help="允许偏离契约的场景")
    parser.add_argument("--style-reference", action="append", default=[], help="本地样文文件或目录，可重复")
    parser.add_argument("--style-max-chapters", type=int, default=24, help="最多分析的样文章节数")

    # 深度模式可选参数（用于预填模板）
    parser.add_argument("--protagonist-desire", default="", help="主角核心欲望（深度模式）")
    parser.add_argument("--protagonist-flaw", default="", help="主角性格弱点（深度模式）")
    parser.add_argument("--protagonist-archetype", default="", help="主角人设类型（深度模式）")
    parser.add_argument("--antagonist-level", default="", help="反派等级（深度模式）")
    parser.add_argument("--target-reader", default="", help="目标读者（深度模式）")
    parser.add_argument("--platform", default="", help="发布平台（深度模式）")

    args = parser.parse_args()

    init_project(
        args.project_dir,
        args.title,
        args.genre,
        protagonist_name=args.protagonist_name,
        target_words=args.target_words,
        target_chapters=args.target_chapters,
        golden_finger_name=args.golden_finger_name,
        golden_finger_type=args.golden_finger_type,
        golden_finger_style=args.golden_finger_style,
        core_selling_points=args.core_selling_points,
        protagonist_structure=args.protagonist_structure,
        heroine_config=args.heroine_config,
        heroine_names=args.heroine_names,
        heroine_role=args.heroine_role,
        co_protagonists=args.co_protagonists,
        co_protagonist_roles=args.co_protagonist_roles,
        antagonist_tiers=args.antagonist_tiers,
        world_scale=args.world_scale,
        factions=args.factions,
        power_system_type=args.power_system_type,
        social_class=args.social_class,
        resource_distribution=args.resource_distribution,
        gf_visibility=args.gf_visibility,
        gf_irreversible_cost=args.gf_irreversible_cost,
        protagonist_desire=args.protagonist_desire,
        protagonist_flaw=args.protagonist_flaw,
        protagonist_archetype=args.protagonist_archetype,
        antagonist_level=args.antagonist_level,
        target_reader=args.target_reader,
        platform=args.platform,
        currency_system=args.currency_system,
        currency_exchange=args.currency_exchange,
        sect_hierarchy=args.sect_hierarchy,
        cultivation_chain=args.cultivation_chain,
        cultivation_subtiers=args.cultivation_subtiers,
        style_source=args.style_source,
        style_summary=args.style_summary,
        style_pov=args.style_pov,
        style_rhythm=args.style_rhythm,
        style_dialogue=args.style_dialogue,
        style_psychology=args.style_psychology,
        style_process=args.style_process,
        style_rhetoric=args.style_rhetoric,
        style_emotion=args.style_emotion,
        style_pacing=args.style_pacing,
        style_avoid=args.style_avoid,
        style_exceptions=args.style_exceptions,
        style_references=args.style_reference,
        style_max_chapters=args.style_max_chapters,
    )


if __name__ == "__main__":
    main()
