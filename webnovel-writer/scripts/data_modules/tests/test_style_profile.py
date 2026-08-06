#!/usr/bin/env python3
# -*- coding: utf-8 -*-
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

_scripts_dir = str(Path(__file__).resolve().parent.parent.parent)
if _scripts_dir not in sys.path:
    sys.path.insert(0, _scripts_dir)

from data_modules.style_profile import (
    analyze_text,
    build_profile,
    compare_text,
    load_profile,
    save_profile,
    select_anchors,
    split_chapters,
)


REFERENCE_SENTENCE = "先清点仓库，再统计三百枚金币，然后安排十名领民修缮围墙。"


def _reference_text() -> str:
    return "第1章 清点仓库\n" + REFERENCE_SENTENCE * 30 + "\n第2章 安排人手\n" + REFERENCE_SENTENCE * 30


def test_split_chinese_chapter_headings():
    units = split_chapters(_reference_text(), "fallback")
    assert [unit["title"] for unit in units] == ["第1章 清点仓库", "第2章 安排人手"]


def test_profile_is_deterministic_and_contains_local_anchors(tmp_path):
    source = tmp_path / "reference.txt"
    source.write_text(_reference_text(), encoding="utf-8")

    first = build_profile([source])
    second = build_profile([source])

    assert first == second
    assert first["metrics"]["concrete_number_per_1k"] > 0
    assert first["anchors"]
    assert first["anchors"][0]["sha256"]
    assert str(tmp_path) not in json.dumps(first, ensure_ascii=False)


def test_same_style_passes_and_obvious_drift_is_reported(tmp_path):
    source = tmp_path / "reference.txt"
    source.write_text(_reference_text(), encoding="utf-8")
    profile = build_profile([source])

    same = compare_text(profile, REFERENCE_SENTENCE * 20)
    drift = compare_text(profile, "空气仿佛凝固了。无形的弦绷紧了——这一刻，像一声宣告！" * 30)

    assert same["verdict"] == "PASS"
    assert drift["verdict"] == "DRIFT"
    failed = {item["key"] for item in drift["checks"] if not item["pass"]}
    assert "concrete_number_per_1k" in failed
    assert "cliche_ai_per_1k" in failed


def test_save_requires_output_inside_project(tmp_path):
    source = tmp_path / "reference.txt"
    source.write_text(_reference_text(), encoding="utf-8")
    profile = build_profile([source])
    outside = tmp_path.parent / "outside-profile.json"

    with pytest.raises(ValueError, match="项目目录内"):
        save_profile(tmp_path, profile, outside)


def test_profile_roundtrip_and_anchor_selection(tmp_path):
    source = tmp_path / "reference.txt"
    source.write_text(_reference_text(), encoding="utf-8")
    profile = build_profile([source])
    path = save_profile(tmp_path, profile)

    loaded = load_profile(tmp_path)
    anchors = select_anchors(loaded, "清点资源，安排领民建设", limit=1)

    assert path == tmp_path / ".webnovel" / "style_profile.json"
    assert anchors[0]["scene_type"] == "经营流程"


def test_analyze_empty_text_rejected():
    with pytest.raises(ValueError, match="文本为空"):
        analyze_text("   \n")


def test_unified_cli_profile_and_compare_roundtrip(tmp_path):
    (tmp_path / ".webnovel").mkdir()
    (tmp_path / ".webnovel" / "state.json").write_text("{}", encoding="utf-8")
    source = tmp_path / "reference.txt"
    source.write_text(_reference_text(), encoding="utf-8")
    draft = tmp_path / "draft.md"
    draft.write_text(REFERENCE_SENTENCE * 20, encoding="utf-8")
    cli = Path(_scripts_dir) / "webnovel.py"

    profile_run = subprocess.run(
        [
            sys.executable,
            "-X",
            "utf8",
            str(cli),
            "--project-root",
            str(tmp_path),
            "style",
            "profile",
            "--reference",
            str(source),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    compare_run = subprocess.run(
        [
            sys.executable,
            "-X",
            "utf8",
            str(cli),
            "--project-root",
            str(tmp_path),
            "style",
            "compare",
            "--draft",
            str(draft),
        ],
        check=False,
        capture_output=True,
        text=True,
    )

    assert profile_run.returncode == 0, profile_run.stderr
    assert compare_run.returncode == 0, compare_run.stderr
    assert (tmp_path / ".webnovel" / "style_profile.json").is_file()
    report = json.loads((tmp_path / ".webnovel" / "tmp" / "style_comparison.json").read_text(encoding="utf-8"))
    assert report["verdict"] == "PASS"
