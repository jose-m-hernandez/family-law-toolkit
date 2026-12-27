# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Jose Miguel Hernandez
"""What page-render says when it stops, and what it leaves in OUTDIR when it does."""
import argparse
import contextlib
import io
import os
import stat
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_page_render import Base, fixtures, page_render, run  # noqa: E402

DEBUG = "FAMILY_LAW_TOOLKIT_DEBUG"


class OutputFolderTests(Base):
    def other_pdf(self, name):
        path = os.path.join(self.tmp, name)
        with open(path, "wb") as f:
            f.write(fixtures.build_pdf(fixtures.SPEC[:1]))
        return path

    def listing(self):
        found = {}
        for name in sorted(os.listdir(self.out)):
            with open(os.path.join(self.out, name), "rb") as f:
                found[name] = f.read()
        return found

    def test_overwrite_never_replaces_another_pdfs_manifest(self):
        self.assertEqual(run(self.pdf, "--pages", "1", "--dpi", "72", "-o", self.out)[0], 0)
        before = self.listing()
        code, out, err = run(self.other_pdf("motion.pdf"), "--pages", "1", "--dpi", "72", "-o", self.out,
                             "--overwrite")
        self.assertEqual((code, out), (4, ""), err)
        self.assertIn("manifest.tsv of another PDF", err)
        self.assertEqual(self.listing(), before)
        # a name that only starts the same is another PDF too
        code, _, err = run(self.other_pdf("filing-p0001.pdf"), "--pages", "1", "--dpi", "72", "-o", self.out,
                           "--overwrite")
        self.assertEqual(code, 4, err)
        # and the same PDF still may
        self.assertEqual(run(self.pdf, "--pages", "1", "--dpi", "72", "-o", self.out, "--overwrite")[0], 0)

    def test_a_failure_while_writing_the_lists_leaves_nothing(self):
        # The images, the manifest and the contact sheet appear together or not at all.
        args = argparse.Namespace(input=self.pdf, pages="1-2", dpi=72, output=self.out, overwrite=False)
        with mock.patch.object(page_render, "write_sheet", side_effect=OSError(28, "No space left")):
            with self.assertRaises(OSError):
                page_render.run(args)
        self.assertEqual(os.listdir(self.out), [])

    def test_a_pdf_named_like_a_working_file(self):
        for name in ("pg.pdf", "one-0001.pdf", "full-0001.pdf"):
            with self.subTest(name):
                out = os.path.join(self.tmp, "out-" + name)
                path = os.path.join(self.tmp, name)
                with open(path, "wb") as f:
                    f.write(fixtures.build_pdf(fixtures.SPEC[:3]))
                code, _, err = run(path, "--pages", "all", "--dpi", "72", "-o", out)
                self.assertEqual(code, 0, err)
                stem = name[:-4]
                self.assertEqual(sorted(os.listdir(out)), sorted(
                    ["%s-p%04d.png" % (stem, n) for n in (1, 2, 3)] + ["contact_sheet.html", "manifest.tsv"]))

    def test_a_name_the_manifest_cannot_list_is_refused(self):
        code, _, err = run(self.other_pdf("two\twords.pdf"), "--pages", "1", "-o", self.out)
        self.assertEqual(code, 2, err)
        self.assertIn("Rename the file", err)
        self.assertFalse(os.path.exists(self.out))


class MessageTests(Base):
    def test_digits_that_are_not_0_to_9_are_a_bad_spec(self):
        # str.isdigit() accepts both; int() then fails on the first and reads the second.
        for spec in ("\u00b2", "\u0663"):
            code, _, err = run(self.pdf, "--pages", spec, "-o", self.out)
            self.assertEqual(code, 3, err)
            self.assertIn("such as 1-3,9, or all", err)

    def test_each_message_is_one_line_that_says_what_to_do(self):
        bad = os.path.join(self.tmp, "bad.pdf")
        with open(bad, "wb") as f:
            f.write(b"%PDF-1.4 invented text of no page")
        for args, words in (
            ((bad, "--pages", "1"), "print or export it to a new PDF"),
            ((self.pdf, "--pages", "99"), "asks for page 99, and the PDF has %d page(s)" % len(fixtures.SPEC)),
            ((self.pdf, "--pages", "3-1"), "runs backwards"),
        ):
            with self.subTest(args=args[2]):
                code, out, err = run(*args, "-o", self.out)
                self.assertNotEqual(code, 0)
                self.assertEqual(out, "")
                self.assertEqual(err.count("\n"), 1, err)
                self.assertTrue(err.startswith("page_render: error: "), err)
                self.assertIn(words, err)
                self.assertNotIn("invented text", err)

    def test_a_failed_pdftotext_run_is_not_a_page_with_no_text(self):
        # a page with no text: an ignored failure gives two empty texts, which count as agreement
        scan = os.path.join(self.tmp, "scan.pdf")
        with open(scan, "wb") as f:
            f.write(fixtures.build_pdf(fixtures.SPEC[:1], draw="rect"))
        failing = os.path.join(self.tmp, "bad-pdftotext")
        with open(failing, "w") as f:
            f.write("#!/bin/sh\nexit 1\n")
        os.chmod(failing, stat.S_IRWXU)
        with mock.patch.dict(os.environ, {"PAGE_RENDER_PDFTOTEXT": failing}):
            code, out, err = run(scan, "--pages", "1", "--dpi", "72", "-o", self.out)
        self.assertEqual((code, out), (2, ""), err)
        self.assertIn("poppler cannot read the PDF (text): no message", err)
        self.assertFalse(os.path.exists(os.path.join(self.out, "manifest.tsv")))

    def test_a_fault_in_the_tool_withholds_its_message(self):
        for debug in ("0", "1"):
            with self.subTest(debug=debug):
                err = io.StringIO()
                with mock.patch.object(page_render, "read_pdf", side_effect=RuntimeError("secret page text")), \
                        mock.patch.dict(os.environ, {DEBUG: debug}), contextlib.redirect_stderr(err):
                    code = page_render.main([self.pdf, "--pages", "1", "-o", self.out])
                text = err.getvalue()
                self.assertEqual(code, 5)
                self.assertIn("internal error (RuntimeError at pdf/page-render/page_render.py:", text)
                self.assertNotIn("secret", text)
                self.assertNotIn("Traceback", text)
                self.assertEqual("debug:   pdf/page-render/page_render.py:" in text, debug == "1")


if __name__ == "__main__":
    unittest.main()
