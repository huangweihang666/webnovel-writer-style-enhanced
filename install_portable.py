#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Install the complete enhanced plugin for Claude Code, Codex, or Agent Skills hosts.

The installer never deletes an existing installation. ``--force`` first moves it
to a timestamped backup. Reference novels and book projects are not copied.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any


PLUGIN_NAME = "webnovel-writer"
MARKETPLACE_NAME = "webnovel-writer-style-marketplace"
PACKAGE_ROOT = Path(__file__).resolve().parent
MARKETPLACE_PLUGIN_SOURCE = PACKAGE_ROOT / "plugins" / PLUGIN_NAME
CANONICAL_PLUGIN_SOURCE = PACKAGE_ROOT / PLUGIN_NAME
PORTABLE_RUNTIME_NAME = f".{PLUGIN_NAME}-runtime"
PORTABLE_SKILLS = (
    "webnovel-init",
    "webnovel-plan",
    "webnovel-write",
    "webnovel-review",
    "webnovel-query",
    "webnovel-doctor",
    "webnovel-dashboard",
    "webnovel-style",
    "webnovel-learn",
)


def _plugin_source() -> Path:
    """Prefer the repo-marketplace mirror and keep old packages compatible."""
    if MARKETPLACE_PLUGIN_SOURCE.is_dir():
        return MARKETPLACE_PLUGIN_SOURCE
    return CANONICAL_PLUGIN_SOURCE


def _stamp() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S-%f")


def _copy_with_backup(source: Path, destination: Path, force: bool, dry_run: bool) -> Path | None:
    backup: Path | None = None
    if destination.exists():
        if not force:
            raise FileExistsError(f"目标已存在: {destination}；检查后使用 --force 更新")
        backup = destination.with_name(f"{destination.name}.backup-{_stamp()}")

    print(f"插件来源: {source}")
    print(f"安装目标: {destination}")
    if backup:
        print(f"旧版本备份: {backup}")
    if dry_run:
        return backup

    destination.parent.mkdir(parents=True, exist_ok=True)
    if backup:
        destination.rename(backup)
    temporary = destination.parent / f".{destination.name}.installing-{os.getpid()}"
    try:
        shutil.copytree(source, temporary)
        temporary.rename(destination)
    except Exception:
        if temporary.exists():
            shutil.rmtree(temporary, ignore_errors=True)
        if backup and backup.exists() and not destination.exists():
            backup.rename(destination)
        raise
    return backup


def _load_marketplace(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {
            "name": "personal",
            "interface": {"displayName": "Personal"},
            "plugins": [],
        }
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("plugins"), list):
        raise ValueError(f"marketplace.json 结构不合法: {path}")
    return data


def _write_json_with_backup(path: Path, data: dict[str, Any], dry_run: bool) -> Path | None:
    backup = None
    if path.exists():
        backup = path.with_name(f"{path.name}.backup-{_stamp()}")
        print(f"Marketplace 备份: {backup}")
    if dry_run:
        return backup
    path.parent.mkdir(parents=True, exist_ok=True)
    if backup:
        shutil.copy2(path, backup)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, delete=False, suffix=".tmp"
    ) as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        temporary = Path(handle.name)
    temporary.replace(path)
    return backup


def install_codex(args: argparse.Namespace) -> None:
    if args.scope == "user":
        base = Path.home()
    else:
        base = Path(args.project or Path.cwd()).expanduser().resolve()
    destination = base / "plugins" / PLUGIN_NAME
    marketplace_path = base / ".agents" / "plugins" / "marketplace.json"

    _copy_with_backup(_plugin_source(), destination, args.force, args.dry_run)
    marketplace = _load_marketplace(marketplace_path)
    entry = {
        "name": PLUGIN_NAME,
        "source": {"source": "local", "path": f"./plugins/{PLUGIN_NAME}"},
        "policy": {
            "installation": "INSTALLED_BY_DEFAULT",
            "authentication": "ON_USE",
        },
        "category": "Productivity",
    }
    plugins = [item for item in marketplace["plugins"] if item.get("name") != PLUGIN_NAME]
    plugins.append(entry)
    marketplace["plugins"] = plugins
    _write_json_with_backup(marketplace_path, marketplace, args.dry_run)
    print(f"Codex Marketplace: {marketplace_path}")
    print("完成后新建任务，调用 $webnovel-style 或 $webnovel-write。")


def install_claude(args: argparse.Namespace) -> None:
    executable = shutil.which("claude")
    if not executable:
        raise FileNotFoundError(
            "未找到 claude CLI。安装 Claude Code 后，运行 "
            f"claude plugin marketplace add {PACKAGE_ROOT} --scope {args.scope}"
        )
    commands = [
        [executable, "plugin", "marketplace", "add", str(PACKAGE_ROOT), "--scope", args.scope],
        [
            executable,
            "plugin",
            "install",
            f"{PLUGIN_NAME}@{MARKETPLACE_NAME}",
            "--scope",
            args.scope,
        ],
    ]
    for command in commands:
        print("执行:", " ".join(command))
        if not args.dry_run:
            subprocess.run(command, check=True)
    print("完成后新建会话，调用 /webnovel-style 或 /webnovel-write。")


def install_generic(args: argparse.Namespace) -> None:
    if not args.target:
        raise ValueError("generic 安装必须提供 --target，指向 Agent 的插件父目录")
    destination = Path(args.target).expanduser().resolve() / PLUGIN_NAME
    _copy_with_backup(_plugin_source(), destination, args.force, args.dry_run)
    print(f"把 WEBNOVEL_PLUGIN_ROOT 设为: {destination}")
    print(f"让 Agent 发现技能目录: {destination / 'skills'}")


def _agent_skills_parent(args: argparse.Namespace) -> Path:
    if args.target:
        return Path(args.target).expanduser().resolve()

    project_root = Path(args.project or Path.cwd()).expanduser().resolve()
    if args.agent == "cursor":
        return Path.home() / ".cursor" / "skills" if args.scope == "user" else project_root / ".cursor" / "skills"
    if args.agent == "gemini":
        return Path.home() / ".gemini" / "skills" if args.scope == "user" else project_root / ".gemini" / "skills"
    if args.agent == "opencode":
        return Path.home() / ".config" / "opencode" / "skills" if args.scope == "user" else project_root / ".opencode" / "skills"
    return Path.home() / ".agents" / "skills" if args.scope == "user" else project_root / ".agents" / "skills"


def _skill_description(skill_root: Path, skill_name: str) -> str:
    skill_file = skill_root / "skills" / skill_name / "SKILL.md"
    try:
        content = skill_file.read_text(encoding="utf-8-sig")
    except OSError:
        return f"使用 Webnovel Writer 完成 {skill_name} 小说工作流。"
    if not content.startswith("---"):
        return f"使用 Webnovel Writer 完成 {skill_name} 小说工作流。"
    for line in content.splitlines()[1:]:
        if line.strip() == "---":
            break
        if line.startswith("description:"):
            description = line.partition(":")[2].strip().strip('"\'')
            if description:
                return description
    return f"使用 Webnovel Writer 完成 {skill_name} 小说工作流。"


def _portable_wrapper(skill_root: Path, runtime_destination: Path, skill_name: str) -> str:
    canonical_skill = runtime_destination / "skills" / skill_name / "SKILL.md"
    description = _skill_description(skill_root, skill_name)
    runtime_json = json.dumps(str(runtime_destination), ensure_ascii=False)
    canonical_json = json.dumps(str(canonical_skill), ensure_ascii=False)
    description_json = json.dumps(description, ensure_ascii=False)
    return f"""---
name: {skill_name}
description: {description_json}
---

# Webnovel Writer 可移植入口

这是完整插件的跨 Agent 适配入口，不是删减版提示词。

1. 必须完整读取并遵循规范 Skill：`{canonical_skill}`。
2. 将 `WEBNOVEL_PLUGIN_ROOT` 解析为 {runtime_json}，将 `SCRIPTS_DIR` 解析为该目录下的 `scripts/`。
3. 规范 Skill 中所有 `../../references`、`../../agents`、模板和资源路径，都必须相对规范 Skill 所在目录解析。
4. 平台没有 Claude Code 的 `Agent` 工具时，执行规范 Skill 写明的 `inline_fallback`，不得跳过审查、拆书或数据链。
5. Windows 或非 POSIX shell 不执行 `export` 语句；直接把命令中的变量替换为上述绝对路径。
6. 如果本入口被移动到别处，重新运行安装器以刷新运行时路径。

规范 Skill 文件：{canonical_json}
"""


def install_agent_skills(args: argparse.Namespace) -> None:
    source = _plugin_source()
    skills_parent = _agent_skills_parent(args)
    runtime_destination = skills_parent / PORTABLE_RUNTIME_NAME
    wrapper_destinations = [skills_parent / name for name in PORTABLE_SKILLS]
    occupied = [path for path in [runtime_destination, *wrapper_destinations] if path.exists()]
    if occupied and not args.force:
        preview = "\n".join(f"- {path}" for path in occupied[:10])
        raise FileExistsError(f"以下目标已存在；检查后使用 --force 更新:\n{preview}")

    print(f"Agent Skills 目录: {skills_parent}")
    _copy_with_backup(source, runtime_destination, args.force, args.dry_run)

    with tempfile.TemporaryDirectory(prefix="webnovel-skill-wrappers-") as temporary_dir:
        wrapper_root = Path(temporary_dir)
        for skill_name, destination in zip(PORTABLE_SKILLS, wrapper_destinations):
            wrapper_source = wrapper_root / skill_name
            if not args.dry_run:
                wrapper_source.mkdir(parents=True)
                (wrapper_source / "SKILL.md").write_text(
                    _portable_wrapper(source, runtime_destination, skill_name),
                    encoding="utf-8",
                    newline="\n",
                )
            else:
                print(f"技能入口: {destination}")
                continue
            _copy_with_backup(wrapper_source, destination, args.force, False)

    print(f"已安装 {len(PORTABLE_SKILLS)} 个 Skill 入口，共享运行时: {runtime_destination}")
    print("重启或刷新 Agent Skills 后，可调用 webnovel-style、webnovel-write 等技能。")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="安装完整的 webnovel-writer 文风增强版")
    parser.add_argument(
        "--agent",
        choices=[
            "claude",
            "codex",
            "agent-skills",
            "cursor",
            "gemini",
            "opencode",
            "generic",
        ],
        required=True,
    )
    parser.add_argument("--scope", choices=["user", "project"], default="user")
    parser.add_argument("--project", help="project scope 的目标项目；默认当前目录")
    parser.add_argument(
        "--target",
        help="generic 的插件父目录；Agent Skills 模式下为 skills 父目录",
    )
    parser.add_argument("--force", action="store_true", help="更新已有安装；旧目录先备份")
    parser.add_argument("--dry-run", action="store_true", help="只显示将执行的动作")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    plugin_source = _plugin_source()
    if not plugin_source.is_dir():
        print(f"安装包不完整，缺少: {plugin_source}", file=sys.stderr)
        return 2
    try:
        if args.agent == "codex":
            install_codex(args)
        elif args.agent == "claude":
            install_claude(args)
        elif args.agent == "generic":
            install_generic(args)
        else:
            install_agent_skills(args)
    except (OSError, ValueError, subprocess.CalledProcessError, json.JSONDecodeError) as exc:
        print(f"安装失败: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
