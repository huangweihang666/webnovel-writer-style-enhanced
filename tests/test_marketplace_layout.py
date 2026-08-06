from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]


class MarketplaceLayoutTests(unittest.TestCase):
    def test_claude_and_codex_marketplaces_use_shared_release_copy(self):
        claude_marketplace = json.loads(
            (REPO_ROOT / ".claude-plugin/marketplace.json").read_text(encoding="utf-8")
        )
        codex_marketplace = json.loads(
            (REPO_ROOT / ".agents/plugins/marketplace.json").read_text(encoding="utf-8")
        )

        self.assertEqual(
            claude_marketplace["plugins"][0]["source"],
            "./plugins/webnovel-writer",
        )
        self.assertEqual(
            codex_marketplace["plugins"][0]["source"],
            {"source": "local", "path": "./plugins/webnovel-writer"},
        )
        self.assertEqual(
            codex_marketplace["plugins"][0]["policy"],
            {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
        )

    def test_marketplace_plugin_copy_is_in_sync(self):
        completed = subprocess.run(
            [sys.executable, "scripts/sync_marketplace_mirror.py", "--check"],
            cwd=REPO_ROOT,
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)


if __name__ == "__main__":
    unittest.main()
