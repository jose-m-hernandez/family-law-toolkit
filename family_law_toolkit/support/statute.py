# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Jose Miguel Hernandez
"""The numbers the calculator takes from the law, and nothing else.

Every figure here is printed in docs/sources/fc4055.txt, the filed text of Family Code section
4055, and tests/test_statute.py reads that file and compares. So a new version of the section is
two edits that cannot drift apart: replace the filed text (docs/sources/README.md says how), then
make this file agree with it. The minimum wage is not here, because the person types it.

How a figure is used where the text is silent (a "reading", R1 to R13) is in
docs/derivations/guideline-step-1.md and guideline-step-2.md.
"""

from fractions import Fraction

# The version these figures come from: added by Stats. 2023, ch. 213, sec. 3 (SB 343).
OPERATIVE = "September 1, 2024"  # FC 4055(d), 4061(e) and 4062(c)

# FC 4055(b)(3), one row per line of the table. Each row is
#   (upper bound of TN, constant, coefficient of TN, coefficient of 1/TN)
# so the row fraction is  constant + coefficient_tn * TN + coefficient_inv / TN.
# Upper bounds are inclusive (reading R3); None means "over $15,000".
K_ROWS = (
    # row 1: $0-2,900: 0.165 + TN/82,857
    (Fraction(2900), Fraction("0.165"), Fraction(1, 82857), Fraction(0)),
    # row 2: $2,901-5,000: 0.131 + TN/42,149
    (Fraction(5000), Fraction("0.131"), Fraction(1, 42149), Fraction(0)),
    # row 3: $5,001-10,000: 0.250
    (Fraction(10000), Fraction("0.250"), Fraction(0), Fraction(0)),
    # row 4: $10,001-15,000: 0.10 + 1,499/TN
    (Fraction(15000), Fraction("0.10"), Fraction(0), Fraction(1499)),
    # row 5: over $15,000: 0.12 + 1,200/TN
    (None, Fraction("0.12"), Fraction(0), Fraction(1200)),
)

# The range each row of K_ROWS prints in FC 4055(b)(3), in the statute's words. The report quotes
# one when a total falls between two of them, because the ranges are in whole dollars.
K_PRINTED_RANGES = (
    "$0–2,900",
    "$2,901–5,000",
    "$5,001–10,000",
    "$10,001–15,000",
    "Over $15,000",
)

# FC 4055(b)(4), by number of children. The table starts at two; one child has no multiplier.
MULTIPLIERS = {
    1: Fraction(1),
    2: Fraction("1.6"),
    3: Fraction(2),
    4: Fraction("2.3"),
    5: Fraction("2.5"),
    6: Fraction("2.625"),
    7: Fraction("2.75"),
    8: Fraction("2.813"),
    9: Fraction("2.844"),
    10: Fraction("2.86"),
}

# FC 4055(b)(7): full-time minimum wage is 40 hours a week, 52 weeks a year. Dividing the year by
# 12 to get a monthly figure is this toolkit's reading (R2).
HOURS_PER_WEEK = 40
WEEKS_PER_YEAR = 52
MONTHS_PER_YEAR = 12
