from __future__ import annotations

import argparse
import contextlib
import importlib.util
import io
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
INSTALLER_PATH = REPO_ROOT / "install_portable.py"


def _load_installer():
    spec = importlib.util.spec_from_file_location("webnovel_portable_installer", INSTALLER_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _args(tmp_path: Path, **overrides):
    values = {
        "agent": "agent-skills",
        "scope": "user",
        "project": None,
        "target": str(tmp_path / "skills"),
        "force": False,
        "dry_run": False,
    }
    values.update(overrides)
    return argparse.Namespace(**values)


def _quiet_call(function, *args):
    with contextlib.redirect_stdout(io.StringIO()):
        return function(*args)


class PortableInstallerTests(unittest.TestCase):
    def test_project_agent_skill_targets(self):
        installer = _load_installer()
        cases = [
            ("agent-skills", Path(".agents/skills")),
            ("cursor", Path(".cursor/skills")),
            ("gemini", Path(".gemini/skills")),
            ("opencode", Path(".opencode/skills")),
        ]
        with tempfile.TemporaryDirectory() as temporary_dir:
            tmp_path = Path(temporary_dir)
            for agent, relative in cases:
                with self.subTest(agent=agent):
                    args = _args(
                        tmp_path,
                        agent=agent,
                        scope="project",
                        project=str(tmp_path / "book"),
                        target=None,
                    )
                    self.assertEqual(
                        installer._agent_skills_parent(args),
                        (tmp_path / "book").resolve() / relative,
                    )

    def test_agent_skills_install_keeps_full_runtime_and_nine_entries(self):
        installer = _load_installer()
        with tempfile.TemporaryDirectory() as temporary_dir:
            tmp_path = Path(temporary_dir)
            _quiet_call(installer.install_agent_skills, _args(tmp_path))

            skills_root = tmp_path / "skills"
            runtime = skills_root / ".webnovel-writer-runtime"
            self.assertTrue((runtime / "scripts/webnovel.py").is_file())
            self.assertTrue((runtime / "agents/reviewer.md").is_file())
            self.assertTrue((runtime / "dashboard").is_dir())
            self.assertEqual(
                set(installer.PORTABLE_SKILLS),
                {path.parent.name for path in skills_root.glob("webnovel-*/SKILL.md")},
            )
            wrapper = (skills_root / "webnovel-style/SKILL.md").read_text(encoding="utf-8")
            self.assertIn("name: webnovel-style", wrapper)
            self.assertIn(str(runtime / "skills/webnovel-style/SKILL.md"), wrapper)
            self.assertIn(str(runtime), wrapper)

    def test_agent_skills_reinstall_requires_force_and_creates_backups(self):
        installer = _load_installer()
        with tempfile.TemporaryDirectory() as temporary_dir:
            tmp_path = Path(temporary_dir)
            args = _args(tmp_path)
            _quiet_call(installer.install_agent_skills, args)

            with self.assertRaises(FileExistsError):
                _quiet_call(installer.install_agent_skills, args)

            _quiet_call(installer.install_agent_skills, _args(tmp_path, force=True))
            skills_root = tmp_path / "skills"
            self.assertTrue(list(skills_root.glob(".webnovel-writer-runtime.backup-*")))
            self.assertTrue(list(skills_root.glob("webnovel-style.backup-*")))

    def test_agent_skills_dry_run_does_not_write(self):
        installer = _load_installer()
        with tempfile.TemporaryDirectory() as temporary_dir:
            tmp_path = Path(temporary_dir)
            _quiet_call(installer.install_agent_skills, _args(tmp_path, dry_run=True))
            self.assertFalse((tmp_path / "skills").exists())


if __name__ == "__main__":
    unittest.main()
