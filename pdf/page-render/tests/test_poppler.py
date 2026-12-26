# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Jose Miguel Hernandez
"""Where the poppler programs are looked for, and what is said when they are not there."""
import os
import stat
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_page_render import Base, run  # noqa: E402
import pdf_common  # noqa: E402


class FindPopplerTests(Base):
    def setUp(self):
        Base.setUp(self)
        patch = mock.patch.dict(os.environ, {"PATH": os.path.join(self.tmp, "path")})
        patch.start()
        self.addCleanup(patch.stop)
        os.environ.pop("PAGE_RENDER_PDFINFO", None)
        bins = [os.path.join(self.tmp, name) for name in ("silicon", "intel")]
        patch = mock.patch.object(pdf_common, "HOMEBREW_BINS", tuple(bins))
        patch.start()
        self.addCleanup(patch.stop)

    def program(self, folder, mode=stat.S_IRWXU):
        folder = os.path.join(self.tmp, folder)
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, "pdfinfo")
        with open(path, "w") as f:
            f.write("#!/bin/sh\n")
        os.chmod(path, mode)
        return path

    def test_the_order_is_variable_homebrew_then_path(self):
        on_path = self.program("path")
        self.assertEqual(pdf_common.find_poppler("pdfinfo"), on_path)
        intel = self.program("intel")
        self.assertEqual(pdf_common.find_poppler("pdfinfo"), intel)
        silicon = self.program("silicon")
        self.assertEqual(pdf_common.find_poppler("pdfinfo"), silicon)
        chosen = self.program("chosen")
        os.environ["PAGE_RENDER_PDFINFO"] = chosen
        self.assertEqual(pdf_common.find_poppler("pdfinfo"), chosen)

    def test_nothing_found_says_how_to_install_it_and_names_the_variable(self):
        with self.assertRaises(pdf_common.ToolError) as caught:
            pdf_common.find_poppler("pdfinfo")
        self.assertEqual(caught.exception.code, 2)
        for words in ("brew install poppler", "apt install poppler-utils", "PAGE_RENDER_PDFINFO", "PATH"):
            self.assertIn(words, caught.exception.message)

    def test_a_variable_that_names_nothing_is_not_skipped(self):
        self.program("path")
        os.environ["PAGE_RENDER_PDFINFO"] = os.path.join(self.tmp, "gone")
        with self.assertRaises(pdf_common.ToolError) as caught:
            pdf_common.find_poppler("pdfinfo")
        self.assertIn("PAGE_RENDER_PDFINFO is set to", caught.exception.message)


class InputFirstTests(Base):
    def test_a_missing_input_is_reported_before_a_missing_poppler(self):
        code, _, err = run(os.path.join(self.tmp, "nope.pdf"), "--pages", "1", "-o", self.out,
                           PAGE_RENDER_PDFTOPPM="/nonexistent/pdftoppm")
        self.assertEqual(code, 2)
        self.assertIn("input not found", err)


if __name__ == "__main__":
    unittest.main()
