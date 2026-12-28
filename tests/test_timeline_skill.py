# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Jose Miguel Hernandez
"""The timeline skill (docs/specs/order-timeline.md, section 8): one source file,
each harness's path wired to it, and no command or flag that does not exist."""

import os
import re
import shutil
import unittest

from family_law_toolkit.timeline import __main__ as cli_main
from tests.test_skill import ROOT, named_flags, named_modules, tracked_mode

SOURCE_DIR = ROOT / "skills" / "order-timeline"
SOURCE = SOURCE_DIR / "SKILL.md"
WIRED = (".claude/skills/order-timeline", ".codex/skills/order-timeline")


class TimelineSkillTests(unittest.TestCase):
    def test_frontmatter(self):
        head = SOURCE.read_text(encoding="utf-8").split("\n---\n", 1)[0].split("\n")
        self.assertEqual(head[0], "---")
        self.assertIn("name: order-timeline", head)

    def test_each_wired_path_is_a_tracked_relative_link_to_the_source(self):
        if shutil.which("git") is None or not (ROOT / ".git").exists():
            self.skipTest("not run: git or the repository metadata is not available here")
        for rel in WIRED:
            with self.subTest(path=rel):
                self.assertEqual(tracked_mode(rel), "120000")
                self.assertFalse(os.path.isabs(os.readlink(str(ROOT / rel))))
                self.assertEqual((ROOT / rel).resolve(), SOURCE_DIR.resolve())

    def test_every_command_and_flag_it_names_exists(self):
        text = SOURCE.read_text(encoding="utf-8")
        self.assertEqual(named_modules(text), ["family_law_toolkit.timeline"])
        known = set(re.findall(r"--[a-z][a-z-]*", cli_main._HELP_TEXT)) | {"--help"}
        self.assertLessEqual(set(named_flags(text)), known)
        self.assertLessEqual({"--orders", "--as-of", "--format"}, set(named_flags(text)))


if __name__ == "__main__":
    unittest.main()
