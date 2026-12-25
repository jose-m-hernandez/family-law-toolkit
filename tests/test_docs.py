# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Jose Miguel Hernandez
"""The pages point at things that exist: every relative link, and every repository path they name.

CHANGELOG.md is left out, because it names files as they were at the time.
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = sorted(
    path for path in ROOT.rglob("*.md")
    if path.name != "CHANGELOG.md" and not {".git", ".venv"} & set(path.relative_to(ROOT).parts)
)
LINK = re.compile(r"\]\(([^)\s]+)\)")
CODE = re.compile(r"`([^`\n]+)`")
FOLDERS = ("ci/", "docs/", "family_law_toolkit/", "js/", "pdf/", "skills/", "tests/", ".github/")
HEADING = re.compile(r"^#+ +(.*)$", re.MULTILINE)
FENCE = re.compile(r"^```.*?^```", re.MULTILINE | re.DOTALL)


def anchors(text):
    """The names GitHub gives a page's headings: lower case, spaces to hyphens, signs dropped."""
    names = set()
    for heading in HEADING.findall(FENCE.sub("", text)):
        names.add(re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-"))
    return names


class PagesTests(unittest.TestCase):
    def test_every_relative_link_resolves(self):
        seen = 0
        for page in PAGES:
            for target in LINK.findall(page.read_text(encoding="utf-8")):
                if re.match(r"[a-z]+:", target):
                    continue
                seen += 1
                with self.subTest(page=page.relative_to(ROOT).as_posix(), link=target):
                    name, _, anchor = target.partition("#")
                    found = (page.parent / name).resolve() if name else page
                    self.assertTrue(found.exists())
                    if anchor:
                        self.assertIn(anchor, anchors(found.read_text(encoding="utf-8")))
        self.assertGreater(seen, 15)

    def test_every_repository_path_named_in_code_type_exists(self):
        seen = 0
        for page in PAGES:
            for name in CODE.findall(page.read_text(encoding="utf-8")):
                if not name.startswith(FOLDERS) or re.search(r"[ *<>]", name):
                    continue
                seen += 1
                with self.subTest(page=page.relative_to(ROOT).as_posix(), path=name):
                    self.assertTrue((ROOT / name).exists() or (page.parent / name).exists())
        self.assertGreater(seen, 50)


if __name__ == "__main__":
    unittest.main()
