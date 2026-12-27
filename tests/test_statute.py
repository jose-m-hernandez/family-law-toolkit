# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Jose Miguel Hernandez
"""support/statute.py says what docs/sources/fc4055.txt, the filed text of the law, says.

The figures are read out of the filed text here, by code that shares nothing with the calculator,
so replacing the text without updating statute.py (or the reverse) fails. The operative date is
also read in the filed texts of sections 4061 and 4062, because the report gives it for all three.
"""

import re
import unittest
from fractions import Fraction
from pathlib import Path

from family_law_toolkit.support import statute

ROOT = Path(__file__).resolve().parent.parent
TEXT = (ROOT / "docs" / "sources" / "fc4055.txt").read_text(encoding="utf-8")


def number(text):
    return Fraction(text.replace(",", "").replace("$", ""))


def filed_k_rows(text):
    """The (b)(3) table as (upper bound or None, constant, coefficient of TN, of 1/TN)."""
    lines = text[text.index("Total Net Disposable Income Per Month"):text.index("For example, if H%")]
    lines = lines.split("\n")[2:]
    rows = []
    for income, formula in zip(lines[0::2], lines[1::2]):
        upper = None if income.startswith("Over") else number(income.split("\u2013")[1])
        constant, _, rest = formula.partition(" + ")
        per_tn = re.fullmatch(r"TN/([0-9,]+)", rest)
        over_tn = re.fullmatch(r"([0-9,]+)/TN", rest)
        rows.append((
            upper,
            number(constant),
            1 / number(per_tn.group(1)) if per_tn else Fraction(0),
            number(over_tn.group(1)) if over_tn else Fraction(0),
        ))
    return tuple(rows)


def filed_multipliers(text):
    """The (b)(4) table, by number of children."""
    found = re.findall(r"^([0-9]+) children\n([0-9.]+)$", text, re.M)
    return {int(children): Fraction(value) for children, value in found}


class StatuteTests(unittest.TestCase):
    def test_the_k_table_is_the_filed_one(self):
        self.assertEqual(len(statute.K_ROWS), 5)
        self.assertEqual(statute.K_ROWS, filed_k_rows(TEXT))

    def test_the_printed_ranges_are_the_filed_ones(self):
        # The report quotes these, so each must be the statute's own words.
        filed = re.findall(r"^(\$[0-9,]+\u2013[0-9,]+|Over \$[0-9,]+)$", TEXT, re.M)
        self.assertEqual(list(statute.K_PRINTED_RANGES), filed)

    def test_each_income_band_starts_where_the_one_before_it_ends(self):
        # The filed bands are "$0-2,900", "$2,901-5,000", ...: K_ROWS keeps only the upper bounds.
        bands = re.findall(r"^\$([0-9,]+)\u2013([0-9,]+)$", TEXT, re.M)
        self.assertEqual(len(bands), 4)
        for (_, upper), (lower, _) in zip(bands, bands[1:]):
            self.assertEqual(number(lower), number(upper) + 1)

    def test_the_multipliers_are_the_filed_ones(self):
        filed = filed_multipliers(TEXT)
        self.assertEqual(sorted(filed), list(range(2, 11)))
        self.assertEqual({1: Fraction(1), **filed}, statute.MULTIPLIERS)

    def test_the_hours_and_weeks_are_the_filed_ones(self):
        self.assertIn(
            "at %d hours per week, %d weeks per year" % (statute.HOURS_PER_WEEK, statute.WEEKS_PER_YEAR),
            TEXT,
        )
        self.assertEqual(statute.MONTHS_PER_YEAR, 12)

    def test_the_operative_date_is_the_filed_one(self):
        self.assertIn("(d)This section shall be operative %s." % statute.OPERATIVE, TEXT)

    def test_the_cost_sections_are_operative_on_the_same_date(self):
        # the report gives one date for all three sections, so each filed text has to carry it
        for name, letter in (("fc4061.txt", "e"), ("fc4062.txt", "c")):
            with self.subTest(name):
                filed = (ROOT / "docs" / "sources" / name).read_text(encoding="utf-8")
                self.assertIn("(%s)This section shall be operative %s." % (letter, statute.OPERATIVE), filed)

    def test_the_reader_sees_a_changed_figure(self):
        # Positive control: one figure changed in the filed text is caught.
        self.assertNotEqual(filed_k_rows(TEXT.replace("42,149", "42,150")), statute.K_ROWS)
        self.assertNotEqual(
            filed_multipliers(TEXT.replace("2.813", "2.831")), filed_multipliers(TEXT))


if __name__ == "__main__":
    unittest.main()
