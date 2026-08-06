#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""可复现的中文小说文风画像、样文锚点选择与草稿机械对比。

本模块只处理可计数的表层信号。它不声称计算“作者相似度”，也不代替
语义审校；输出用于给写作 Agent 提供稳定基线，并快速暴露明显漂移。
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path
from statistics import median
from typing import Any, Iterable, Sequence


SCHEMA_VERSION = "1.0"
DEFAULT_PROFILE_PATH = Path(".webnovel/style_profile.json")
SUPPORTED_SUFFIXES = {".md", ".txt"}
CHAPTER_HEADING_RE = re.compile(
    r"^(?:#{1,6}\s*)?(第[〇零一二两三四五六七八九十百千万\d]+章[^\r\n]*)$",
    re.MULTILINE,
)

MARKERS: dict[str, re.Pattern[str]] = {
    "figurative": re.compile(r"仿佛|宛如|好似|犹如|恍若|如同|像(?:一|是|根|把|层|片|头|只|条|块)"),
    "explicit_mind": re.compile(r"心想|暗想|意识到|明白|清楚|知道|觉得|认为|打定主意|盘算|决定|不由得"),
    "concrete_number": re.compile(
        r"(?:\d+(?:\.\d+)?|[一二两三四五六七八九十百千万]+)"
        r"(?:个|名|位|只|头|枚|块|件|把|支|座|间|天|年|月|日|时|刻|分钟|里|米|亩|金币|银币|铜币|点|级|阶|成|倍|份)"
    ),
    "process": re.compile(r"先|再|然后|接着|随后|最后|第一|第二|第三|一来|二来|于是|因此|只要|如果|等到|直到"),
    "cliche_ai": re.compile(r"空气仿佛|空气似乎|时间仿佛|无形的弦|命运的齿轮|这一刻[，,]|像一声宣告|仿佛在诉说"),
}

SCENE_KEYWORDS: dict[str, tuple[str, ...]] = {
    "战斗": ("战", "杀", "攻击", "出手", "剑", "拳", "刀", "敌人", "交手"),
    "对话": ("说道", "问道", "回答", "商议", "谈话", "开口", "告诉"),
    "情感": ("心中", "眼泪", "喜欢", "愤怒", "难过", "情绪", "感情"),
    "悬念": ("秘密", "线索", "失踪", "危险", "怀疑", "异常", "真相"),
    "经营流程": ("安排", "统计", "清点", "建设", "招募", "分配", "计划", "资源", "金币"),
    "日常": ("吃", "睡", "回家", "房间", "早饭", "晚饭", "休息", "笑"),
}


def _round(value: float, digits: int = 3) -> float:
    return round(float(value), digits)


def _percentile(values: Sequence[int], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, math.ceil(len(ordered) * fraction) - 1))
    return float(ordered[index])


def _count(pattern: re.Pattern[str], text: str) -> int:
    return sum(1 for _ in pattern.finditer(text))


def _per_1k(count: int, chars: int) -> float:
    return _round(count * 1000 / max(chars, 1))


def _strip_markdown(text: str) -> str:
    text = re.sub(r"\A---\s*\n.*?\n---\s*\n", "", text, flags=re.DOTALL)
    text = re.sub(r"^#{1,6}\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"`{1,3}.*?`{1,3}", "", text, flags=re.DOTALL)
    return text.strip()


def split_chapters(text: str, fallback_title: str) -> list[dict[str, str]]:
    """按中文章标题拆分；无章标题时把整个文件视为一个样本。"""
    matches = list(CHAPTER_HEADING_RE.finditer(text))
    if not matches:
        cleaned = _strip_markdown(text)
        return [{"title": fallback_title, "content": cleaned}] if cleaned else []

    chapters: list[dict[str, str]] = []
    for index, match in enumerate(matches):
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        content = _strip_markdown(text[start:end])
        if content:
            chapters.append({"title": match.group(1).strip(), "content": content})
    return chapters


def _iter_source_files(paths: Iterable[Path]) -> list[Path]:
    files: list[Path] = []
    for source in paths:
        source = source.expanduser().resolve()
        if source.is_dir():
            files.extend(
                path for path in source.rglob("*")
                if path.is_file() and path.suffix.lower() in SUPPORTED_SUFFIXES
            )
        elif source.is_file() and source.suffix.lower() in SUPPORTED_SUFFIXES:
            files.append(source)
        else:
            raise FileNotFoundError(f"样文不存在或格式不支持: {source}")
    return sorted(set(files), key=lambda item: str(item).casefold())


def load_units(paths: Iterable[str | Path], max_chapters: int = 24) -> list[dict[str, str]]:
    if max_chapters <= 0:
        raise ValueError("max_chapters 必须大于 0")
    units: list[dict[str, str]] = []
    for source in _iter_source_files(Path(item) for item in paths):
        text = source.read_text(encoding="utf-8-sig", errors="replace")
        for chapter in split_chapters(text, source.stem):
            units.append(
                {
                    "source": source.name,
                    "title": chapter["title"],
                    "content": chapter["content"],
                }
            )
            if len(units) >= max_chapters:
                return units
    return units


def analyze_text(text: str, sample_lengths: Sequence[int] | None = None) -> dict[str, Any]:
    cleaned = _strip_markdown(text)
    compact = re.sub(r"\s+", "", cleaned)
    chars = len(compact)
    if chars == 0:
        raise ValueError("文本为空，无法建立文风画像")

    sentences = [
        re.sub(r"\s+", "", part)
        for part in re.split(r"[。！？!?；;]+", cleaned)
        if re.sub(r"\s+", "", part)
    ]
    sentence_lengths = [len(item) for item in sentences]
    paragraphs = [
        re.sub(r"\s+", "", line)
        for line in cleaned.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    paragraph_lengths = [len(item) for item in paragraphs]
    dialogue_chars = sum(
        len(re.sub(r"\s+", "", match.group(1)))
        for match in re.finditer(r"[“「](.*?)[”」]", cleaned, flags=re.DOTALL)
    )

    lengths = list(sample_lengths or [chars])
    metrics: dict[str, Any] = {
        "chars": chars,
        "sample_count": len(lengths),
        "sample_avg_chars": _round(sum(lengths) / max(len(lengths), 1)),
        "sentence_count": len(sentence_lengths),
        "avg_sentence_length": _round(sum(sentence_lengths) / max(len(sentence_lengths), 1)),
        "sentence_p50": _round(median(sentence_lengths)) if sentence_lengths else 0.0,
        "sentence_p90": _round(_percentile(sentence_lengths, 0.9)),
        "paragraph_count": len(paragraph_lengths),
        "avg_paragraph_length": _round(sum(paragraph_lengths) / max(len(paragraph_lengths), 1)),
        "paragraph_p90": _round(_percentile(paragraph_lengths, 0.9)),
        "dialogue_share": _round(dialogue_chars / chars),
        "question_per_1k": _per_1k(cleaned.count("？") + cleaned.count("?"), chars),
        "exclamation_per_1k": _per_1k(cleaned.count("！") + cleaned.count("!"), chars),
        "ellipsis_per_1k": _per_1k(cleaned.count("……") + cleaned.count("…") // 2, chars),
        "em_dash_per_1k": _per_1k(cleaned.count("——"), chars),
    }
    for name, pattern in MARKERS.items():
        metrics[f"{name}_per_1k"] = _per_1k(_count(pattern, cleaned), chars)
    return metrics


def _range_threshold(key: str, label: str, value: float, ratio: float, floor: float) -> dict[str, Any]:
    spread = max(abs(value) * ratio, floor)
    return {
        "key": key,
        "label": label,
        "mode": "range",
        "min": _round(max(0.0, value - spread)),
        "max": _round(value + spread),
    }


def build_thresholds(metrics: dict[str, Any]) -> list[dict[str, Any]]:
    """从样文生成宽容区间；这些是漂移报警器，不是文学评分。"""
    return [
        _range_threshold("avg_sentence_length", "平均句长", metrics["avg_sentence_length"], 0.28, 3.0),
        _range_threshold("avg_paragraph_length", "平均段长", metrics["avg_paragraph_length"], 0.30, 5.0),
        _range_threshold("dialogue_share", "对话字符占比", metrics["dialogue_share"], 0.35, 0.07),
        _range_threshold("explicit_mind_per_1k", "显式心理标记", metrics["explicit_mind_per_1k"], 0.75, 1.0),
        {
            "key": "concrete_number_per_1k",
            "label": "具体数字/量词密度",
            "mode": "min",
            "min": _round(max(0.0, metrics["concrete_number_per_1k"] * 0.65)),
        },
        {
            "key": "process_per_1k",
            "label": "过程连接密度",
            "mode": "min",
            "min": _round(max(0.0, metrics["process_per_1k"] * 0.55)),
        },
        {
            "key": "figurative_per_1k",
            "label": "比喻标记密度",
            "mode": "max",
            "max": _round(metrics["figurative_per_1k"] + max(0.8, metrics["figurative_per_1k"] * 1.25)),
        },
        {
            "key": "cliche_ai_per_1k",
            "label": "模板化 AI 意象密度",
            "mode": "max",
            "max": _round(metrics["cliche_ai_per_1k"] + 0.5),
        },
        {
            "key": "em_dash_per_1k",
            "label": "破折号密度",
            "mode": "max",
            "max": _round(metrics["em_dash_per_1k"] + max(0.8, metrics["em_dash_per_1k"])),
        },
    ]


def infer_scene_type(text: str) -> str:
    scores = {
        scene_type: sum(text.count(keyword) for keyword in keywords)
        for scene_type, keywords in SCENE_KEYWORDS.items()
    }
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "叙述"


def _excerpt(text: str, max_chars: int = 900) -> str:
    paragraphs = [line.strip() for line in text.splitlines() if line.strip()]
    selected: list[str] = []
    total = 0
    for paragraph in paragraphs:
        if total + len(paragraph) > max_chars and selected:
            break
        selected.append(paragraph[: max_chars - total])
        total += len(selected[-1])
        if total >= max_chars:
            break
    return "\n".join(selected)


def build_anchors(units: Sequence[dict[str, str]], limit: int = 12) -> list[dict[str, Any]]:
    anchors: list[dict[str, Any]] = []
    per_type: dict[str, int] = {}
    for unit in units:
        scene_type = infer_scene_type(unit["content"])
        if per_type.get(scene_type, 0) >= 2:
            continue
        content = _excerpt(unit["content"])
        if len(content) < 160:
            continue
        digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
        anchors.append(
            {
                "id": f"anchor-{len(anchors) + 1:02d}",
                "scene_type": scene_type,
                "source": unit["source"],
                "chapter": unit["title"],
                "chars": len(re.sub(r"\s+", "", content)),
                "sha256": digest,
                "content": content,
            }
        )
        per_type[scene_type] = per_type.get(scene_type, 0) + 1
        if len(anchors) >= limit:
            break
    return anchors


def build_profile(reference_paths: Sequence[str | Path], max_chapters: int = 24) -> dict[str, Any]:
    units = load_units(reference_paths, max_chapters=max_chapters)
    if not units:
        raise ValueError("没有读到可分析的样文章节")
    contents = [unit["content"] for unit in units]
    lengths = [len(re.sub(r"\s+", "", content)) for content in contents]
    metrics = analyze_text("\n\n".join(contents), sample_lengths=lengths)
    return {
        "schema_version": SCHEMA_VERSION,
        "kind": "mechanical_style_baseline",
        "notice": "仅用于发现表层漂移；不能单独代表作者文风或文学质量。",
        "sources": sorted({unit["source"] for unit in units}),
        "sample_titles": [unit["title"] for unit in units],
        "metrics": metrics,
        "thresholds": build_thresholds(metrics),
        "anchors": build_anchors(units),
    }


def _metric_passes(value: float, threshold: dict[str, Any]) -> bool:
    mode = threshold["mode"]
    if mode == "range":
        return float(threshold["min"]) <= value <= float(threshold["max"])
    if mode == "min":
        return value >= float(threshold["min"])
    if mode == "max":
        return value <= float(threshold["max"])
    raise ValueError(f"未知阈值模式: {mode}")


def compare_text(profile: dict[str, Any], draft_text: str) -> dict[str, Any]:
    metrics = analyze_text(draft_text)
    checks = []
    for threshold in profile.get("thresholds", []):
        key = str(threshold.get("key", ""))
        value = float(metrics.get(key, 0.0))
        checks.append(
            {
                "key": key,
                "label": threshold.get("label", key),
                "value": value,
                "expected": {
                    name: threshold[name]
                    for name in ("mode", "min", "max")
                    if name in threshold
                },
                "pass": _metric_passes(value, threshold),
            }
        )
    passed = sum(1 for item in checks if item["pass"])
    score = _round(passed * 100 / max(len(checks), 1), 1)
    return {
        "schema_version": SCHEMA_VERSION,
        "kind": "mechanical_style_comparison",
        "verdict": "PASS" if score >= 80 else "DRIFT",
        "match_percent": score,
        "passed": passed,
        "total": len(checks),
        "metrics": metrics,
        "checks": checks,
        "notice": "DRIFT 只表示表层信号偏离样文区间，最终判断必须结合文风契约和语义审校。",
    }


def compare_files(profile: dict[str, Any], draft_paths: Sequence[str | Path]) -> dict[str, Any]:
    files = _iter_source_files(Path(item) for item in draft_paths)
    if not files:
        raise ValueError("没有读到待比较正文")
    text = "\n\n".join(path.read_text(encoding="utf-8-sig", errors="replace") for path in files)
    result = compare_text(profile, text)
    result["drafts"] = [path.name for path in files]
    return result


def _bigrams(text: str) -> set[str]:
    compact = re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]+", "", text)
    return {compact[index:index + 2] for index in range(max(0, len(compact) - 1))}


def select_anchors(profile: dict[str, Any], outline: str, limit: int = 3) -> list[dict[str, Any]]:
    target_type = infer_scene_type(outline)
    target_terms = _bigrams(outline)
    ranked = []
    for index, anchor in enumerate(profile.get("anchors") or []):
        content = str(anchor.get("content", ""))
        overlap = len(target_terms & _bigrams(content))
        type_bonus = 100 if anchor.get("scene_type") == target_type else 0
        ranked.append((type_bonus + overlap, -index, anchor))
    ranked.sort(reverse=True, key=lambda item: (item[0], item[1]))
    return [dict(item[2]) for item in ranked[: max(0, limit)]]


def load_profile(project_root: Path, profile_path: str | Path | None = None) -> dict[str, Any]:
    path = Path(profile_path) if profile_path else DEFAULT_PROFILE_PATH
    if not path.is_absolute():
        path = project_root / path
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema_version") != SCHEMA_VERSION:
        raise ValueError(f"不支持的文风画像版本: {data.get('schema_version')}")
    return data


def save_profile(project_root: Path, profile: dict[str, Any], output_path: str | Path | None = None) -> Path:
    path = Path(output_path) if output_path else DEFAULT_PROFILE_PATH
    if not path.is_absolute():
        path = project_root / path
    resolved_root = project_root.expanduser().resolve()
    resolved_path = path.expanduser().resolve()
    try:
        resolved_path.relative_to(resolved_root)
    except ValueError as exc:
        raise ValueError("文风画像必须写在书项目目录内") from exc
    resolved_path.parent.mkdir(parents=True, exist_ok=True)
    resolved_path.write_text(json.dumps(profile, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return resolved_path


def save_project_json(project_root: Path, data: dict[str, Any], output_path: str | Path) -> Path:
    """把派生报告安全写入项目内；不允许借参数覆盖项目外文件。"""
    path = Path(output_path)
    if not path.is_absolute():
        path = project_root / path
    root = project_root.expanduser().resolve()
    resolved = path.expanduser().resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise ValueError("文风报告必须写在书项目目录内") from exc
    resolved.parent.mkdir(parents=True, exist_ok=True)
    resolved.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return resolved


def compact_profile_for_context(profile: dict[str, Any]) -> dict[str, Any]:
    """去掉完整锚点内容，只把机械目标和来源摘要注入基础上下文。"""
    return {
        "schema_version": profile.get("schema_version"),
        "kind": profile.get("kind"),
        "sources": profile.get("sources", []),
        "metrics": profile.get("metrics", {}),
        "thresholds": profile.get("thresholds", []),
        "anchor_count": len(profile.get("anchors") or []),
    }
