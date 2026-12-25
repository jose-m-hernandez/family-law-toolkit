# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Jose Miguel Hernandez
"""Both tools, run with a Python that lacks the packages, name the package and what to do."""
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_md_table_pdf import Base, TOOL, fx  # noqa: E402

PAGE_RENDER = os.path.join(os.path.dirname(os.path.dirname(HERE)), "page-render", "page_render.py")


class MissingPackageTests(Base):
    def run_bare(self, *command):
        """Run a tool with no installed packages in reach: -S leaves them off the import path."""
        env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        return subprocess.run([sys.executable, "-S"] + list(command), cwd=self.d, env=env,
                              capture_output=True, text=True)

    def assert_names_the_package(self, done, code, names):
        self.assertEqual((done.returncode, done.stdout), (code, ""), done.stderr)
        self.assertEqual(done.stderr.count("\n"), 1, done.stderr)
        self.assertIn(names + " not installed for this Python (" + sys.executable, done.stderr)
        self.assertIn("virtual environment", done.stderr)
        self.assertIn("pdf/requirements.txt", done.stderr)

    def test_md_table_pdf(self):
        path = self.md("in.md", fx.simple())
        self.assert_names_the_package(self.run_bare(TOOL, path), 5, "reportlab and pypdf are")
        self.assert_names_the_package(self.run_bare(TOOL, path, "--title", "x"), 5, "reportlab and pypdf are")
        # a fault in the input is still reported first, because reading it needs no package
        done = self.run_bare(TOOL, self.md("ragged.md", fx.ragged()))
        self.assertEqual(done.returncode, 3, done.stderr)

    def test_page_render(self):
        path = os.path.join(self.d, "scan.pdf")
        with open(path, "wb") as f:
            f.write(b"%PDF-1.4\n")
        self.assert_names_the_package(
            self.run_bare(PAGE_RENDER, path, "--pages", "1", "-o", "out"), 2, "pypdf is")

    def test_help_needs_no_package(self):
        for tool in (TOOL, PAGE_RENDER):
            done = self.run_bare(tool, "--help")
            self.assertEqual((done.returncode, done.stderr), (0, ""))


if __name__ == "__main__":
    unittest.main()
