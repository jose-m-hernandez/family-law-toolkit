# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Jose Miguel Hernandez
"""Fixed sentences the support report must print about the law, on invented numbers."""

import unittest

from tests.test_additional_support import adjusted, costs, guideline
from tests.test_report import run_cli

FORMULA_ONLY = (
    "This is the formula amount only. The formula amount is presumed correct, "
    "but a court may order a different amount for reasons listed in Family Code "
    "section 4057(b), such as an agreement between the parents or special "
    "circumstances. This report does not consider any of them."
)
PLAIN = guideline("5000.00", "3000.00", "20")
WITH_COSTS = PLAIN + costs("600.00") + adjusted("5000.00", "3000.00")


class FormulaAmountOnlyTests(unittest.TestCase):
    def test_once_in_text_and_markdown_with_and_without_costs(self):
        for args in (PLAIN, WITH_COSTS):
            for layout in ("text", "markdown"):
                with self.subTest(costs=args is WITH_COSTS, layout=layout):
                    done = run_cli(*args, "--format", layout)
                    self.assertEqual(done.returncode, 0, done.stderr)
                    self.assertEqual(done.stdout.count(FORMULA_ONLY), 1)
                    # With costs, the costs note names the section once more.
                    self.assertEqual(done.stdout.count("4057"), 2 if args is WITH_COSTS else 1)


GAP_START = "The total net income, "
# (Parent A, Parent B, total, the row used as printed, K from the other row)
# K of the other row at H% 20, A being the high earner: 1.2 x the row fraction.
GAPS = (
    ("2000.00", "900.50", "2900.50", "$2,901\u20135,000", "0.240007"),
    ("3000.00", "2000.50", "5000.50", "$5,001\u201310,000", "0.299566"),
    ("6000.00", "4000.50", "10000.50", "$10,001\u201315,000", "0.300000"),
)


class KTableGapTests(unittest.TestCase):
    def test_a_total_between_two_rows_says_so(self):
        for a, b, total, used, other_k in GAPS:
            with self.subTest(total=total):
                done = run_cli(*guideline(a, b, "20"))
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertIn(
                    "  " + GAP_START + total + ", falls between two rows of the "
                    "table in Family Code section 4055(b)(3), which is printed in "
                    "whole dollars. The statute does not say which row applies. "
                    "This report used the row for " + used + ". The other row "
                    "gives K = " + other_k + ".",
                    done.stdout.split("\n"),
                )

    def test_a_total_outside_the_gaps_has_no_such_line(self):
        for a, b in (
            ("2000.00", "900.00"),
            ("2000.00", "901.00"),
            ("3000.00", "2000.00"),
            ("3000.00", "2001.00"),
            ("6000.00", "4000.00"),
            ("6000.00", "4001.00"),
            ("9000.00", "6000.50"),
        ):
            with self.subTest(a=a, b=b):
                done = run_cli(*guideline(a, b, "20"))
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertNotIn(GAP_START, done.stdout)


if __name__ == "__main__":
    unittest.main()
