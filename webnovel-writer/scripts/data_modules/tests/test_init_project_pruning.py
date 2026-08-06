#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import pytest
import json


def test_init_skips_dead_templates_and_empty_libraries_for_single_protagonist(tmp_path, monkeypatch):
    import init_project as init_project_module

    monkeypatch.setattr(init_project_module, "is_git_available", lambda: False)
    project_root = tmp_path / "book"

    init_project_module.init_project(
        str(project_root),
        title="测试书",
        genre="仙侠",
        protagonist_name="陆鸣",
        protagonist_structure="单主角+辅助视角",
        heroine_config="无女主",
        target_chapters=50,
    )

    assert (project_root / "设定集" / "主角卡.md").is_file()
    assert not (project_root / "设定集" / "主角组.md").exists()
    assert not (project_root / "设定集" / "女主卡.md").exists()
    assert not (project_root / "设定集" / "金手指设计.md").exists()
    assert not (project_root / "设定集" / "复合题材-融合逻辑.md").exists()
    assert not (project_root / "大纲" / "爽点规划.md").exists()
    assert not (project_root / "设定集" / "角色库").exists()
    assert not (project_root / "设定集" / "物品库").exists()
    assert not (project_root / "设定集" / "其他设定").exists()


def test_init_master_outline_does_not_prefill_future_volume_rows(tmp_path, monkeypatch):
    import init_project as init_project_module

    monkeypatch.setattr(init_project_module, "is_git_available", lambda: False)
    project_root = tmp_path / "book"

    init_project_module.init_project(
        str(project_root),
        title="测试书",
        genre="仙侠",
        protagonist_name="陆鸣",
        target_chapters=600,
    )

    summary = (project_root / "大纲" / "总纲.md").read_text(encoding="utf-8")
    assert "| 1 |" in summary
    assert "| 2 |" not in summary
    assert "| 20 |" not in summary


def test_init_generates_conditional_protagonist_group_and_heroine(tmp_path, monkeypatch):
    import init_project as init_project_module

    monkeypatch.setattr(init_project_module, "is_git_available", lambda: False)
    project_root = tmp_path / "book"

    init_project_module.init_project(
        str(project_root),
        title="测试书",
        genre="仙侠",
        protagonist_name="陆鸣",
        protagonist_structure="双主角",
        heroine_config="单女主",
        heroine_names="苏云",
        target_chapters=50,
    )

    assert (project_root / "设定集" / "主角组.md").is_file()
    assert (project_root / "设定集" / "女主卡.md").is_file()


def test_init_persists_canonical_genre_and_template_tags(tmp_path, monkeypatch):
    import init_project as init_project_module

    monkeypatch.setattr(init_project_module, "is_git_available", lambda: False)
    project_root = tmp_path / "book"

    init_project_module.init_project(
        str(project_root),
        title="测试书",
        genre="知乎短篇风的规则怪谈",
        protagonist_name="陆鸣",
        target_chapters=50,
    )

    state = json.loads((project_root / ".webnovel" / "state.json").read_text(encoding="utf-8"))
    project_info = state["project_info"]
    assert project_info["genre"] == "悬疑"
    assert project_info["genre_label"] == "知乎短篇风的规则怪谈"
    assert project_info["genre_tags"]["route"] == ["规则怪谈"]
    assert project_info["genre_tags"]["format"] == ["知乎短篇"]
    assert project_info["genre_tags"]["templates"] == ["规则怪谈", "知乎短篇"]

    worldview = (project_root / "设定集" / "世界观.md").read_text(encoding="utf-8")
    assert "规则怪谈" in worldview
    assert "知乎短篇" in worldview


def test_init_rejects_english_profile_key_before_writing_state(tmp_path, monkeypatch):
    import init_project as init_project_module

    monkeypatch.setattr(init_project_module, "is_git_available", lambda: False)
    project_root = tmp_path / "book"

    with pytest.raises(SystemExit) as exc:
        init_project_module.init_project(
            str(project_root),
            title="测试书",
            genre="rules-mystery",
            protagonist_name="陆鸣",
            target_chapters=50,
        )

    message = str(exc.value)
    assert "rules-mystery" in message
    assert "规则怪谈" in message
    assert not (project_root / ".webnovel" / "state.json").exists()


def test_init_preserves_corrupt_state_json_before_rebuilding(tmp_path, monkeypatch, capsys):
    import init_project as init_project_module

    monkeypatch.setattr(init_project_module, "is_git_available", lambda: False)
    project_root = tmp_path / "book"
    state_dir = project_root / ".webnovel"
    state_dir.mkdir(parents=True)
    corrupt_text = '{"project_info": '
    (state_dir / "state.json").write_text(corrupt_text, encoding="utf-8")

    init_project_module.init_project(
        str(project_root),
        title="测试书",
        genre="仙侠",
        protagonist_name="陆鸣",
        target_chapters=50,
    )

    corrupt_copies = sorted(state_dir.glob("state.corrupt_*.json"))
    assert len(corrupt_copies) == 1
    assert corrupt_copies[0].read_text(encoding="utf-8") == corrupt_text
    assert "原 state.json 已损坏" in capsys.readouterr().out


def test_init_always_generates_style_contract_scaffold(tmp_path, monkeypatch):
    import init_project as init_project_module

    monkeypatch.setattr(init_project_module, "is_git_available", lambda: False)
    project_root = tmp_path / "book"

    init_project_module.init_project(
        str(project_root),
        title="测试书",
        genre="仙侠",
        protagonist_name="陆鸣",
        target_chapters=50,
    )

    contract_path = project_root / "设定集" / "风格契约.md"
    assert contract_path.is_file()
    contract = contract_path.read_text(encoding="utf-8")
    assert "初始化骨架已生成；待作者确认具体文风" in contract
    assert "未提供本地样文，不生成机械指标" in contract
    assert not (project_root / ".webnovel" / "style_profile.json").exists()


def test_init_generates_confirmed_style_contract_and_profile_from_local_sample(tmp_path, monkeypatch):
    import init_project as init_project_module

    monkeypatch.setattr(init_project_module, "is_git_available", lambda: False)
    reference = tmp_path / "reference.md"
    reference.write_text(
        "# 第一章 开门\n\n"
        "陆鸣推开门，先看门槛，再看墙角。墙角放着三只木箱，每只都贴着封条。\n\n"
        "“先清点，再登记。”他说，“少一件，都别急着走。”\n\n"
        "众人没有争辩。账本翻开，第一箱十二件，第二箱九件，第三箱只剩七件。"
        "他把缺口写在纸上，又让管事逐个签名。事情不复杂，但每一步都不能省。\n",
        encoding="utf-8",
    )
    project_root = tmp_path / "book"

    init_project_module.init_project(
        str(project_root),
        title="测试书",
        genre="仙侠",
        protagonist_name="陆鸣",
        target_chapters=50,
        style_source="本地样文+原创偏好",
        style_summary="克制、具体，以人物行动推动信息显露。",
        style_pov="第三人称限知，贴近当前视角人物。",
        style_rhythm="办事段落完整，冲突处才缩短句子。",
        style_dialogue="每句对话都承担试探、决定或关系变化。",
        style_avoid="空泛升华、万能氛围句、无提示跳视角。",
        style_references=[str(reference)],
    )

    contract = (project_root / "设定集" / "风格契约.md").read_text(encoding="utf-8")
    assert "机械画像已建立" in contract
    assert "第三人称限知" in contract
    assert "reference.md" in contract
    assert str(tmp_path) not in contract
    assert "平均句长：未确认" not in contract

    profile_path = project_root / ".webnovel" / "style_profile.json"
    profile = json.loads(profile_path.read_text(encoding="utf-8"))
    assert profile["kind"] == "mechanical_style_baseline"
    assert profile["sources"] == ["reference.md"]

    state = json.loads((project_root / ".webnovel" / "state.json").read_text(encoding="utf-8"))
    assert state["project_info"]["style"]["profile_status"] == "ready"
    assert state["project_info"]["style"]["reference_names"] == ["reference.md"]


def test_init_preserves_existing_style_contract_on_rerun(tmp_path, monkeypatch):
    import init_project as init_project_module

    monkeypatch.setattr(init_project_module, "is_git_available", lambda: False)
    project_root = tmp_path / "book"
    contract_path = project_root / "设定集" / "风格契约.md"
    contract_path.parent.mkdir(parents=True)
    contract_path.write_text("# 作者已修改的文风契约\n", encoding="utf-8")

    init_project_module.init_project(
        str(project_root),
        title="测试书",
        genre="仙侠",
        protagonist_name="陆鸣",
        target_chapters=50,
        style_summary="新的初始化偏好",
    )

    assert contract_path.read_text(encoding="utf-8") == "# 作者已修改的文风契约\n"


def test_init_rejects_missing_style_reference_before_writing_state(tmp_path, monkeypatch):
    import init_project as init_project_module

    monkeypatch.setattr(init_project_module, "is_git_available", lambda: False)
    project_root = tmp_path / "book"

    with pytest.raises(SystemExit) as exc:
        init_project_module.init_project(
            str(project_root),
            title="测试书",
            genre="仙侠",
            protagonist_name="陆鸣",
            target_chapters=50,
            style_references=[str(tmp_path / "missing.md")],
        )

    assert "无法从本地样文建立文风画像" in str(exc.value)
    assert not (project_root / ".webnovel" / "state.json").exists()
