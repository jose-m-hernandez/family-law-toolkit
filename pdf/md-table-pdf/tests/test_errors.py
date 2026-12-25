# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Jose Miguel Hernandez
"""What md-table-pdf says when it stops, and how it finds a font."""
import contextlib
import io
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_md_table_pdf import Base, fx  # noqa: E402
import md_table_pdf as m  # noqa: E402

TABLE = "| A | B |\n|---|---|\n| 1 | 2 |\n"


class MessageTests(Base):
    def assert_stops(self, code, words, text, *extra):
        path = self.md("in.md", text) if isinstance(text, str) else self.raw("in.md", text)
        done = self.run_tool(path, *extra)
        self.assertEqual(done.returncode, code, done.stderr)
        self.assertEqual(done.stdout, "")
        self.assertEqual(done.stderr.count("\n"), 1, done.stderr)
        self.assertTrue(done.stderr.startswith("md_table_pdf: error: "), done.stderr)
        self.assertIn(words, done.stderr)
        self.assertEqual([n for n in os.listdir(self.d) if not n.endswith(".md")], [])
        return done.stderr

    def raw(self, name, data):
        path = os.path.join(self.d, name)
        with open(path, "wb") as f:
            f.write(data)
        return path

    def test_a_row_taller_than_a_page_names_its_line(self):
        tall = " ".join("word%d" % n for n in range(3000))
        self.assert_stops(5, "in.md:4: this table row is taller than a page",
                          "| A | B |\n|---|---|\n| 1 | 2 |\n| %s | x |\n" % tall)

    def test_a_file_that_is_not_utf_8_names_the_line(self):
        self.assert_stops(2, "the first byte that does not fit is on line 2", b"| A |\r\n|\xff--|\r\n| 1 |\n")

    def test_no_table_says_what_a_table_is(self):
        self.assert_stops(2, "A table is a header row, then a row such as |---|---|", "Words only.\n")

    def test_a_missing_file_and_a_missing_folder(self):
        done = self.run_tool("none.md")
        self.assertEqual(done.returncode, 2)
        self.assertIn("No such file or directory. Check the path", done.stderr)
        self.assert_stops(4, "a file in a folder that exists", TABLE, "-o", "none/out.pdf")

    def test_a_failed_self_check_names_the_line_and_not_its_text(self):
        blocks = m.parse("| A | B |\n|---|---|\n| 1 | invented |\n", "in.md")
        data, pages, _, _ = m.render(m.parse(TABLE, "in.md"), None, 9)
        with self.assertRaises(m.ToolError) as caught:
            m.verify(data, blocks, pages, path="in.md")
        self.assertEqual(caught.exception.code, 5)
        self.assertIn("some text of in.md:3 is missing", caught.exception.message)
        self.assertNotIn("invented", caught.exception.message)


class StructureNeedsNoFontTests(unittest.TestCase):
    def test_a_malformed_table_is_reported_without_a_font(self):
        with mock.patch.object(m, "load_fonts", side_effect=AssertionError("a font was asked for")):
            with self.assertRaises(m.ToolError) as caught:
                m.parse("# Title\n\n" + fx.ragged(), "in.md")
            self.assertEqual(caught.exception.code, 3)
            self.assertEqual(len(m.parse(fx.simple(), "in.md")), 3)

    def test_a_paragraph_over_several_lines_keeps_each_lines_number(self):
        blocks = m.parse("one\ntwo\nth\x07ree\n\n" + TABLE, "in.md")
        with self.assertRaises(m.ToolError) as caught:
            m.check_blocks(blocks, "in.md")
        self.assertIn("in.md:3: control/invisible character U+0007", caught.exception.message)


class FontTests(unittest.TestCase):
    def setUp(self):
        patch = mock.patch.dict(os.environ)
        patch.start()
        self.addCleanup(patch.stop)
        os.environ.pop(m.FONT_VARIABLE, None)

    def test_arial_on_a_mac_comes_before_any_other_font(self):
        self.assertEqual([os.path.basename(f[0]) for f in m.FONT_FAMILIES[:2]], ["Arial Unicode.ttf", "Arial.ttf"])
        with mock.patch.object(os.path, "isfile", return_value=True):
            self.assertEqual(m.font_files(), m.FONT_FAMILIES[0])

    def test_a_missing_bold_or_code_file_falls_back_to_the_regular_one(self):
        regular = m.FONT_FAMILIES[1][0]
        with mock.patch.object(os.path, "isfile", side_effect=lambda path: path == regular):
            self.assertEqual(m.font_files(), (regular,) * 3)

    def test_no_font_says_how_to_get_one(self):
        with mock.patch.object(os.path, "isfile", return_value=False):
            with self.assertRaises(m.ToolError) as caught:
                m.font_files()
        self.assertEqual(caught.exception.code, 5)
        self.assertIn("fonts-liberation", caught.exception.message)
        self.assertIn(m.FONT_VARIABLE, caught.exception.message)

    def test_the_variable_names_one_font_for_everything(self):
        chosen = m.font_files()[0]
        os.environ[m.FONT_VARIABLE] = chosen
        self.assertEqual(m.font_files(), (chosen,) * 3)
        os.environ[m.FONT_VARIABLE] = "/no/such/font.ttf"
        with self.assertRaises(m.ToolError) as caught:
            m.font_files()
        self.assertIn("/no/such/font.ttf", caught.exception.message)

    def test_a_file_that_is_not_a_font(self):
        os.environ[m.FONT_VARIABLE] = os.path.abspath(__file__)
        with mock.patch.object(m, "_FONTS", {}), self.assertRaises(m.ToolError) as caught:
            m.load_fonts()
        self.assertEqual(caught.exception.code, 5)
        self.assertIn("is not a TrueType font", caught.exception.message)


class DebugTests(Base):
    def test_debug_lines_say_where_and_never_what(self):
        path = self.md("in.md", TABLE)
        err = io.StringIO()
        with mock.patch.object(m, "render", side_effect=RuntimeError("secret cell")), \
                mock.patch.dict(os.environ, {"FAMILY_LAW_TOOLKIT_DEBUG": "1"}), contextlib.redirect_stderr(err):
            self.assertEqual(m.main([path]), 5)
        self.assertIn("debug:   pdf/md-table-pdf/md_table_pdf.py:", err.getvalue())
        self.assertNotIn("secret", err.getvalue())


if __name__ == "__main__":
    unittest.main()
