# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Jose Miguel Hernandez
"""--format markdown prints the text report's lines as tables; text stays the default.

The figure check rebuilds each table row as "label (section): value" and compares
the lines with the text report's lines, so a figure changed in the Markdown path
makes it fail.
"""

import os
import unittest
from pathlib import Path

from family_law_toolkit.support.report import CLOSING_LINE, IDENTITY_LINE
from tests.test_closing_line import README_ARGS, VARIANTS
from tests.test_report import run_cli

ROOT = Path(__file__).resolve().parent.parent
GOLDEN = ROOT / "tests" / "golden" / "readme_markdown.md"
FORMAT = "--format"
TABLE_HEADER = "| Line | Value | Section |"
TABLE_RULE = "|---|---|---|"
SEC_4_2_ARGS = (
    "--a-ndi", "3000.00", "--b-ndi", "1000.00", "--a-time-percent", "0",
    "--children", "2", "--same-time-sharing-arrangement", "yes",
    "--minimum-wage-hourly", "21.00", "--childcare-monthly", "300.00",
    "--a-adjusted-ndi", "3000.00", "--b-adjusted-ndi", "1000.00",
)
# A total between two rows of the K table, so that its sentence is in one case.
K_GAP_ARGS = (
    "--a-ndi", "2000.00", "--b-ndi", "900.50", "--a-time-percent", "20",
    "--children", "1", "--minimum-wage-hourly", "21.00",
)
# Cases with a figure in every large section: the low-income range, the per-child
# allocation at both ends, the additional-costs split, and a two-page report.
CASES = dict(VARIANTS)
CASES["section 4.2 layout"] = SEC_4_2_ARGS
CASES["between two K table rows"] = K_GAP_ARGS


def markdown_args(args):
    return tuple(args) + (FORMAT, "markdown")


def text_lines_of(text):
    """The text report's lines: no leading spaces, no blank lines, identity lines dropped."""
    lines = []
    for line in text.replace("\f", "\n").split("\n"):
        line = line.strip(" ")
        if line and line != IDENTITY_LINE:
            lines.append(line)
    return lines


def markdown_lines_of(markdown):
    """Rebuild the text lines from the Markdown: a table row is "label (section): value"."""
    lines = []
    for line in markdown.split("\n"):
        if not line or line in (IDENTITY_LINE, TABLE_HEADER, TABLE_RULE):
            continue
        if line.startswith("|"):
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            if len(cells) != 3:
                raise AssertionError("a table row must have three cells: %r" % line)
            label, value, section = cells
            lines.append("%s (%s): %s" % (label, section, value) if section else "%s: %s" % (label, value))
        elif line.startswith("**") and line.endswith("**"):
            lines.append(line[2:-2])
        else:
            lines.append(line.strip(" "))
    return lines


class MarkdownReportTests(unittest.TestCase):
    def test_readme_inputs_print_the_reviewed_layout(self):
        done = run_cli(*markdown_args(README_ARGS))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stderr, "")
        self.assertEqual(done.stdout, GOLDEN.read_text(encoding="utf-8"))

    def test_every_figure_in_markdown_equals_the_text_report(self):
        for name, args in CASES.items():
            with self.subTest(case=name):
                text = run_cli(*args)
                markdown = run_cli(*markdown_args(args))
                self.assertEqual(text.returncode, 0, text.stderr)
                self.assertEqual(markdown.returncode, 0, markdown.stderr)
                self.assertEqual(markdown.stderr, "")
                self.assertEqual(markdown_lines_of(markdown.stdout), text_lines_of(text.stdout))

    def test_identity_opens_every_page_and_closing_line_ends_once(self):
        for name, args in CASES.items():
            with self.subTest(case=name):
                text = run_cli(*args).stdout
                markdown = run_cli(*markdown_args(args)).stdout
                self.assertNotIn("\f", markdown)
                self.assertEqual(markdown.split("\n")[0], IDENTITY_LINE)
                pages = len(text.split("\f"))
                self.assertEqual(markdown.split("\n").count(IDENTITY_LINE), pages)
                self.assertEqual(markdown.count(CLOSING_LINE), 1)
                self.assertEqual(markdown.rstrip("\n").split("\n")[-1], CLOSING_LINE)

    def test_no_table_cell_holds_a_pipe(self):
        for name, args in CASES.items():
            with self.subTest(case=name):
                markdown = run_cli(*markdown_args(args)).stdout
                for line in markdown.split("\n"):
                    if line.startswith("|") and line not in (TABLE_HEADER, TABLE_RULE):
                        self.assertEqual(line.strip("|").count("|"), 2, line)

    def test_the_two_page_variant_repeats_the_identity_line_as_a_paragraph(self):
        args = VARIANTS["five children, flag yes (two pages)"]
        markdown = run_cli(*markdown_args(args)).stdout
        blocks = markdown.split("\n\n")
        self.assertEqual(blocks.count(IDENTITY_LINE), 2)

    def test_text_is_the_default_and_is_unchanged_by_the_flag(self):
        for name, args in VARIANTS.items():
            with self.subTest(case=name):
                default = run_cli(*args)
                explicit = run_cli(*args, FORMAT, "text")
                self.assertEqual(default.returncode, 0, default.stderr)
                self.assertEqual(default.stdout, explicit.stdout)
                self.assertNotIn("|", default.stdout)

    def test_a_repeated_format_is_refused(self):
        done = run_cli(*README_ARGS, FORMAT, "markdown", FORMAT, "text")
        self.assertEqual((done.returncode, done.stdout), (2, ""))
        self.assertIn("--format was given more than once.", done.stderr)

    def test_an_unknown_format_is_one_line_on_stderr_and_exit_2(self):
        done = run_cli(*README_ARGS, FORMAT, "html")
        self.assertEqual(done.returncode, 2)
        self.assertEqual(done.stdout, "")
        self.assertEqual(
            done.stderr,
            "python3 -m family_law_toolkit.support: error: --format must be text or markdown."
            " Run with --help to see what each flag means.\n",
        )

    def test_a_refusal_is_the_same_in_both_formats(self):
        refused = README_ARGS + ("--childcare-monthly", "600.00")
        text = run_cli(*refused)
        markdown = run_cli(*markdown_args(refused))
        self.assertEqual(text.returncode, 2)
        self.assertEqual(markdown.returncode, 2)
        self.assertEqual(text.stderr, markdown.stderr)
        self.assertEqual(markdown.stdout, "")

    def test_the_flag_is_not_echoed_in_the_report(self):
        markdown = run_cli(*markdown_args(README_ARGS)).stdout
        self.assertNotIn("--format", markdown)

    def test_help_names_the_flag_and_its_default(self):
        text = run_cli("--help").stdout
        self.assertIn("[--format text|markdown]", text)
        self.assertIn(
            "  --format text|markdown\n"
            "      How the report is printed. The default is text. Both carry the same\n"
            "      figures and the same notes.\n",
            text,
        )

    def test_readme_markdown_example_is_a_real_run_one_blockquote(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8").split("\n")
        start = readme.index("> " + IDENTITY_LINE)
        end = readme.index("> " + CLOSING_LINE, start)
        quoted = readme[start:end + 1]
        self.assertTrue(all(line.startswith(">") for line in quoted), quoted)
        stripped = [line[2:] if line.startswith("> ") else "" for line in quoted]
        block = "\n".join(stripped) + "\n"
        self.assertEqual(block, GOLDEN.read_text(encoding="utf-8"))
        # No local path: the running user's home folder is not in the example.
        self.assertNotIn(os.path.expanduser("~"), block)
        # The command sits in the same quote, with the prompt the README uses.
        self.assertIn(
            "> $ python3 -m family_law_toolkit.support --a-ndi 9500.00 --b-ndi 3500.00"
            " --a-time-percent 15 --children 3 --minimum-wage-hourly 21.00 --format markdown",
            readme,
        )


if __name__ == "__main__":
    unittest.main()
