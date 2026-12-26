# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Jose Miguel Hernandez
"""The California guideline child-support formula (Family Code 4055), with the
FC 4055(b)(8) allocation per child: the arithmetic only, no report text.

compute() and allocation() are the two entry points. The numbers from the law are in statute.py;
reading an input and rounding a result are in amounts.py. Net disposable income is an input here;
Family Code 4059 deductions are not computed. All arithmetic is exact (fractions.Fraction).
"""

import dataclasses
from fractions import Fraction

from family_law_toolkit.support.amounts import (  # noqa: F401  (the four printers stay importable here)
    InputError,
    cents_text,
    fixed,
    money,
    parse_amount,
    parse_percent,
    parse_wage,
    plain,
    round_to_cents,
)
from family_law_toolkit.support.statute import (
    HOURS_PER_WEEK,
    K_PRINTED_RANGES,
    K_ROWS,
    MONTHS_PER_YEAR,
    MULTIPLIERS,
    WEEKS_PER_YEAR,
)

SAME_TIME_SHARING_CHOICES = ("yes", "no")  # the optional input, reading R10


@dataclasses.dataclass(frozen=True)
class LowIncomeAdjustment:
    """The FC 4055(b)(7) test and the FC 4055(c) range."""

    threshold: Fraction
    applies: bool
    max_reduction: Fraction
    range_low: Fraction
    range_high: Fraction


@dataclasses.dataclass(frozen=True)
class GuidelineResult:
    """Exact results of the step 1 computation, named as in tests/golden/."""

    tn: Fraction
    high_earner: str
    h_percent: Fraction
    k_row: int
    k: Fraction
    cs_formula: Fraction
    multiplier: Fraction
    cs_total: Fraction
    payer: str
    support: Fraction
    lia: LowIncomeAdjustment
    # The inputs as given, so the report can echo them.
    a_ndi: Fraction
    b_ndi: Fraction
    a_time_percent: Fraction
    children: int
    minimum_wage_hourly: Fraction
    # Optional input (R10): do all the children share one time-sharing
    # arrangement? None when it was not given.
    same_time_sharing_arrangement: object = None
    # One share of time per child, as parsed, when a list was given (R12, R13);
    # None when a single value was given.
    a_time_percent_by_child: object = None
    # The additional child support split (FC 4062, 4061), attached by the
    # command after compute(); None when no cost was entered.
    additional: object = None


@dataclasses.dataclass(frozen=True)
class AllocationEnd:
    """The FC 4055(b)(8) allocation for one end of the amount.

    exact_cumulative: the exact amounts for 1, 2, ... n children (Fractions).
    cumulative: the same amounts rounded half-up to whole cents (ints).
    per_child: youngest first; the first child's cumulative amount, then the
    differences between consecutive rounded cumulative amounts (reading R8).
    """

    exact_cumulative: tuple
    cumulative: tuple
    per_child: tuple


@dataclasses.dataclass(frozen=True)
class Allocation:
    """top: no low-income reduction. bottom: the largest reduction (R7), or None."""

    top: AllocationEnd
    bottom: object = None


def _parse_children(name, value):
    """The number of children, 1 to 10, or InputError."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise InputError("{%s} must be a whole number" % name, name)
    if value not in MULTIPLIERS:
        raise InputError(
            "{%s} must be between 1 and 10" % name, name,
            hint="Write how many children the support is for, such as 3.",
        )
    return value


def _parse_same_time_sharing(name, value):
    """"yes", "no" or None, or InputError."""
    if value is None:
        return None
    if not isinstance(value, str) or value not in SAME_TIME_SHARING_CHOICES:
        raise InputError(
            "{%s} must be yes or no" % name, name,
            hint="Write yes if all the children share one time-sharing arrangement, or no if they do not.",
        )
    return value


def _shares_differ(shares):
    """True when one share of time was given per child and they are not all the same."""
    return shares is not None and any(share != shares[0] for share in shares)


def k_row_for(tn):
    """Return the 1-based K table row for TN (FC 4055(b)(3), reading R3)."""
    for index, (upper, _, _, _) in enumerate(K_ROWS, start=1):
        if upper is None or tn <= upper:
            return index
    raise AssertionError("unreachable: the last row has no upper bound")


def row_fraction(row, tn):
    """The fraction of FC 4055(b)(3) for a table row at total income TN."""
    _, constant, coefficient_tn, coefficient_inv = K_ROWS[row - 1]
    value = constant + coefficient_tn * tn
    if coefficient_inv:
        value += coefficient_inv / tn
    return value


def k_for(row, tn, h_percent):
    """K of FC 4055(b)(3) for one table row: (1 + H%) up to 50 percent, (2 - H%) above, times the row fraction."""
    h_fraction = h_percent / 100
    time_factor = 1 + h_fraction if h_percent <= 50 else 2 - h_fraction
    return time_factor * row_fraction(row, tn)


def k_table_gap(result):
    """(printed range of the row used, K the other row gives) when TN is in neither range, else None.

    The ranges are printed in whole dollars, so a total such as 2,900.50 falls between two of
    them. The row used is the higher one (reading R3); the other is the one below. "Over $15,000"
    follows $10,001-15,000 with no gap.
    """
    row = result.k_row
    if row not in (2, 3, 4) or result.tn >= K_ROWS[row - 2][0] + 1:
        return None
    return K_PRINTED_RANGES[row - 1], k_for(row - 1, result.tn, result.h_percent)


def low_income_threshold(minimum_wage_hourly):
    """Monthly full-time minimum-wage income (FC 4055(b)(7); readings R1, R2)."""
    return (
        Fraction(minimum_wage_hourly)
        * HOURS_PER_WEEK
        * WEEKS_PER_YEAR
        / MONTHS_PER_YEAR
    )


def compute(
    a_ndi,
    b_ndi,
    a_time_percent,
    children,
    minimum_wage_hourly,
    same_time_sharing_arrangement=None,
):
    """Run the guideline formula and return a GuidelineResult.

    a_ndi, b_ndi and minimum_wage_hourly are decimal strings in dollars. a_time_percent is one
    decimal string, or a list of them, one per child. children is an int from 1 to 10.
    same_time_sharing_arrangement is "yes", "no" or None. Raises amounts.InputError, a ValueError,
    for an input that cannot be used; its text names the parameter and never the value.
    """
    a_net = parse_amount("a_ndi", a_ndi)
    b_net = parse_amount("b_ndi", b_ndi)
    if isinstance(a_time_percent, (list, tuple)):
        by_child = tuple(parse_percent("a_time_percent", item) for item in a_time_percent)
    else:
        by_child = None
        a_time = parse_percent("a_time_percent", a_time_percent)
    count = _parse_children("children", children)
    wage = parse_wage("minimum_wage_hourly", minimum_wage_hourly)
    arrangement = _parse_same_time_sharing(
        "same_time_sharing_arrangement", same_time_sharing_arrangement
    )

    if by_child is not None:
        if len(by_child) != count:
            raise InputError(
                "{a_time_percent} needs one percentage per child: the number of "
                "percentages differs from {children}",
                "a_time_percent", "children",
                hint="Give one percentage for all the children, or one for each.",
            )
        if arrangement == "yes" and _shares_differ(by_child):
            raise InputError(
                "{a_time_percent} gives different percentages per child, and "
                "{same_time_sharing_arrangement} is yes: the two inputs "
                "contradict each other",
                "a_time_percent", "same_time_sharing_arrangement",
                hint="Leave {same_time_sharing_arrangement} out, or give every child the same percentage.",
            )
        # The exact mean of Parent A's shares, never rounded (reading R13).
        a_time = sum(by_child, Fraction(0)) / len(by_child)

    # FC 4055(b)(1)(E): TN is the total of both parents' NDI.
    tn = a_net + b_net
    # FC 4055(b)(1)(C): HN is the high earner's NDI; a tie goes to Parent A.
    high_earner = "A" if a_net >= b_net else "B"
    low_earner = "B" if high_earner == "A" else "A"
    hn = a_net if high_earner == "A" else b_net
    # FC 4055(b)(1)(D): H% is the high earner's share of time (kept as a
    # percent). With one share of time for all children it is that share; with
    # one share per child it is the exact mean of the high earner's per-child
    # shares, which is the mean of A's shares or 100 minus it (readings R12, R13).
    h_percent = a_time if high_earner == "A" else 100 - a_time
    h_fraction = h_percent / 100

    # FC 4055(b)(3): the row for TN, and K on that row.
    k_row = k_row_for(tn)
    k = k_for(k_row, tn, h_percent)

    # FC 4055(a): CS = K[HN - (H%)(TN)].
    cs_formula = k * (hn - h_fraction * tn)
    # FC 4055(b)(4): multiply by the children multiplier.
    multiplier = MULTIPLIERS[count]
    cs_total = cs_formula * multiplier

    # FC 4055(b)(5): a positive result is paid by the high earner, a negative
    # one by the lower earner.
    if cs_total > 0:
        payer = high_earner
    elif cs_total < 0:
        payer = low_earner
    else:
        payer = "none"
    support = abs(cs_total)

    # FC 4055(b)(7), (c): the low-income test on the payer's NDI, strictly
    # "less than", reported as a range and never as a single figure.
    threshold = low_income_threshold(wage)
    payer_ndi = {"A": a_net, "B": b_net}.get(payer)
    applies = payer_ndi is not None and payer_ndi < threshold
    if applies:
        max_reduction = support * (threshold - payer_ndi) / threshold
    else:
        max_reduction = Fraction(0)
    lia = LowIncomeAdjustment(
        threshold=threshold,
        applies=applies,
        max_reduction=max_reduction,
        range_low=support - max_reduction,
        range_high=support,
    )
    return GuidelineResult(
        tn=tn,
        high_earner=high_earner,
        h_percent=h_percent,
        k_row=k_row,
        k=k,
        cs_formula=cs_formula,
        multiplier=multiplier,
        cs_total=cs_total,
        payer=payer,
        support=support,
        lia=lia,
        a_ndi=a_net,
        b_ndi=b_net,
        a_time_percent=a_time,
        children=count,
        minimum_wage_hourly=wage,
        same_time_sharing_arrangement=arrangement,
        a_time_percent_by_child=by_child,
    )


def allocation(result):
    """The FC 4055(b)(8) allocation per child, or None when none is shown.

    It is shown only for two or more children, when the person said the
    children share one time-sharing arrangement (yes), and when there is a
    paying parent. The exact amount for k children is |CS| x the (b)(4)
    multiplier for k (the (b)(1)-(b)(4) amounts); each is rounded to the cent
    for display, and a child's amount is the difference between the displayed
    amounts for consecutive child counts (reading R8). When the (b)(7)
    adjustment applies, the bottom end uses each amount reduced by the largest
    permitted reduction, the same fraction for every child count (reading R7).
    It is also not shown when one share of time was entered per child and the
    shares differ, because those children do not share one arrangement (reading R12).
    """
    if (
        result.children < 2
        or result.same_time_sharing_arrangement != "yes"
        or result.payer == "none"
    ):
        return None
    if _shares_differ(result.a_time_percent_by_child):
        return None
    base = abs(result.cs_formula)
    factors = [("top", Fraction(1))]
    if result.lia.applies:
        factors.append(("bottom", 1 - result.lia.max_reduction / result.support))
    ends = {}
    for name, factor in factors:
        exact = tuple(
            base * MULTIPLIERS[count] * factor for count in range(1, result.children + 1)
        )
        shown = tuple(round_to_cents(value) for value in exact)
        per_child = (shown[0],) + tuple(b - a for a, b in zip(shown, shown[1:]))
        ends[name] = AllocationEnd(
            exact_cumulative=exact, cumulative=shown, per_child=per_child
        )
    return Allocation(top=ends["top"], bottom=ends.get("bottom"))
