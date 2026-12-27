# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Jose Miguel Hernandez
"""The calculator's report: every fixed sentence, and the order of the lines.

Every page starts with the identity line. There are two layouts of one report: render_report(result)
is the plain text, and render_markdown(result) prints the same lines with the figures in tables.
Both read one list of body lines from _body(), so a figure cannot differ between them, and neither
takes an option that could drop the identity line or a note.
"""

from family_law_toolkit import TOOLKIT_NAME, __version__, pages
from family_law_toolkit.pages import BODY_LINES_PER_PAGE, PAGE_LINES  # noqa: F401  (tests read both)
from family_law_toolkit.support.amounts import cents_text, fixed, money, plain
from family_law_toolkit.support.guideline import allocation, k_table_gap
from family_law_toolkit.support.statute import OPERATIVE


class _Row(str):
    """A figure line, "  Label (section): value", with its three cells kept.

    The text report prints the string; the Markdown report prints the cells. A type and not a
    parse, because some plain sentences also contain ": ", so the Markdown layout could not tell
    a figure from a sentence by its text.
    """

    def __new__(cls, label, value, section="", indent="  "):
        text = indent + label + (" (%s)" % section if section else "") + ": " + value
        row = super().__new__(cls, text)
        row.cells = (label, value, section)
        return row


class _Title(str):
    """A section title. The text report prints it as is; Markdown prints it in bold."""


IDENTITY_LINE = (
    TOOLKIT_NAME
    + " v"
    + __version__
    + " — not certified for court filing; not affiliated with DissoMaster or XSpouse"
)
CLOSING_LINE = (
    "This report is arithmetic on the figures you entered. It is not legal advice "
    "and is not a substitute for the advice of an attorney."
)
# Printed on every report, above the closing line. Reviewed wording: change it only with a new review.
UNCERTIFIED_LINE = (
    "California Family Code section 3830(a) bars a court from using computer software to "
    "assist in determining child or spousal support unless the software conforms to "
    "Judicial Council rules of court. This toolkit is not certified."
)
# On every report: other versions of these sections could give other figures, and nothing else on
# the page says which versions these come from. The one date serves all three sections
# (tests/test_statute.py reads it in each filed text). Change the words only with a review.
TEXT_USED_LINE = (
    "This uses California Family Code sections 4055, 4061 and 4062 as operative %s. "
    "It does not compute support under earlier or later versions of those sections." % OPERATIVE
)
TABLE_HEADER = "| Line | Value | Section |"
TABLE_RULE = "|---|---|---|"

NOTE_NDI = (
    "You enter net disposable income yourself. "
    "This version does not work it out from deductions (FC 4059)."
)
NOTE_TIME_SHARE = (
    "You enter the share of time yourself. "
    "The default-proceeding rule (FC 4055(b)(6)) is not applied."
)
NOTE_PER_CHILD_NO_FLAG = (
    "The per-child allocation (FC 4055(b)(8)) is shown only if you add "
    "--same-time-sharing-arrangement yes. It does not apply when the children "
    "have different time-sharing arrangements."
)
NOTE_PER_CHILD_DIFFERENT = (
    "The per-child allocation (FC 4055(b)(8)) does not apply, because the "
    "children have different time-sharing arrangements."
)
NOTE_PER_CHILD_DIFFERENT_SHARES = "This toolkit reads different percentages of time for different children as different time-sharing arrangements, so the per-child allocation (FC 4055(b)(8)) does not apply."
NOTE_PER_CHILD_NO_PAYER = (
    "Guideline support is 0.00, so there is no amount to allocate per child "
    "(FC 4055(b)(8))."
)
ECHO_SAME_TIME_SHARING_LABEL = "All children share one time-sharing arrangement"

ALLOCATION_HEADING = "Allocation per child (FC 4055(b)(8))"
ALLOCATION_UNLESS_LINE = (
    "  The statute uses this allocation unless the court orders otherwise "
    "(FC 4055(b)(8))."
)
ALLOCATION_HOW_LINE = (
    "  Child 1 is the amount of support for 1 child. Child 2 is the amount for 2 "
    "children less the amount for 1 child, and so on. Together they add up to "
    "%s."
)
ALLOCATION_ROUNDING_LINE = (
    "  This toolkit rounds the amount for each number of children to the cent "
    "before taking the differences; FC 4055 does not say how to round."
)
ALLOCATION_ZERO_LINE = (
    "  Where an amount above shows 0.00, the exact amount is above zero but "
    "under one cent. It shows 0.00 because this toolkit rounds the running "
    "totals to the cent before taking the differences. It is not an allocation "
    "of zero support."
)
ALLOCATION_TOP_LINE = "  At the top of the support range (no low-income reduction):"
ALLOCATION_BOTTOM_LINE = (
    "  At the bottom of the support range (the largest permitted reduction):"
)
ALLOCATION_RANGE_LINE = (
    "  The court sets the amount within the range, and FC 4055(b)(8) then "
    "allocates the amount it orders. No allocation is shown for amounts between "
    "the two ends shown."
)
ALLOCATION_REDUCTION_LINE = (
    "  This toolkit applies the largest reduction to the amount for each number "
    "of children; FC 4055(b)(7) does not say that the (b)(8) amounts are adjusted."
)

LOW_INCOME_HEADING = "Low-income adjustment (FC 4055(b)(7); range under FC 4055(c))"
READING_R2_LINE = (
    "  This toolkit reads the monthly threshold as the hourly minimum wage "
    "x 40 x 52 / 12 (FC 4055(b)(7))."
)
READING_AVERAGE_LINE = (
    "  This toolkit reads the average in FC 4055(b)(1)(D) as the high earner's "
    "percentages of time with each child, added up and divided by the number "
    "of children. The formula uses the exact average; H% above is shown "
    "rounded to two decimals."
)
# Printed only when the total falls between two printed ranges of the K table. The blanks: the
# total, the printed range of the row used, K from the other row. Reviewed wording: change it only
# with a new review.
K_GAP_LINE = (
    "  The total net income, %s, falls between two rows of the table in Family "
    "Code section 4055(b)(3), which is printed in whole dollars. The statute "
    "does not say which row applies. This report used the row for %s. The other "
    "row gives K = %s."
)
NO_SINGLE_FIGURE_LINE = (
    "  The presumption is rebuttable and no single figure in the range is chosen."
)

# Printed on every report, with or without costs, directly under the formula amount. With costs,
# NOTE_ADDITIONAL_BASIC names section 4057(b) a second time, for where the FC 4061(b)(1) costs
# step starts. Reviewed wording: change it only with a new review.
FORMULA_ONLY_LINE = (
    "  This is the formula amount only. The formula amount is presumed correct, "
    "but a court may order a different amount for reasons listed in Family Code "
    "section 4057(b), such as an agreement between the parents or special "
    "circumstances. This report does not consider any of them."
)

# Additional child support (FC 4062, 4061). Wording is unsigned until reviewed.
ADDITIONAL_REST_HEADING = "Additional child support (FC 4062)"
ADDITIONAL_REST_LINE = (
    "  No additional child support costs were entered. "
    "This report does not say that none apply."
)
ADDITIONAL_HEADING = "Additional child support (FC 4062), split under FC 4061"
ADDITIONAL_COSTS_LINE = "  Costs you entered, monthly:"
ADDITIONAL_CHILDCARE_LABEL = (
    "Childcare costs related to employment or to reasonably necessary "
    "education or training for employment skills"
)
ADDITIONAL_CHILDCARE_SECTION = "FC 4062(a)(1)"
ADDITIONAL_HEALTH_LABEL = (
    "The reasonable uninsured health care costs for the children"
)
ADDITIONAL_HEALTH_SECTION = "FC 4062(a)(2)"
ADDITIONAL_NOT_ENTERED = "(not entered)"
ADDITIONAL_TOTAL_LABEL = "Total"
ADDITIONAL_FIGURES_LINE = (
    "  Net disposable income figures used (you entered them; "
    "this report did not adjust them):"
)
ADDITIONAL_A_TYPED_LABEL = "Parent A, as you entered it"
ADDITIONAL_B_TYPED_LABEL = "Parent B, as you entered it"
ADDITIONAL_REDUCTION_HEADING = (
    "  Basic support is taken first (FC 4061(b)(1)); then the paying parent's "
    "figure is reduced by it (FC 4061(d)):"
)
ADDITIONAL_ZERO_SUPPORT_LINE = (
    "    Basic support prints 0.00, so the reduction is 0.00 and both figures "
    "stay as typed (FC 4061(d))."
)
ADDITIONAL_SPLIT_HEADING = "  Split in proportion to those figures (FC 4061(a), (b)(2)):"
ADDITIONAL_CHOSEN_LINE = "  Split you entered: Parent A %s%%, Parent B %s%%"
ADDITIONAL_TOP_LINE = "  At the top of the support range, %s:"
ADDITIONAL_BOTTOM_LINE = "  At the bottom of the support range, %s:"

NOTE_ADDITIONAL_INCOME = (
    "You enter each parent's adjusted net disposable income yourself. "
    "This report does not adjust income for spousal support (FC 4061(c))."
)
NOTE_ADDITIONAL_MAY = (
    "Costs the court may order (FC 4062(b)) are not computed here, and nothing "
    "in this report shows them as owed."
)
NOTE_ADDITIONAL_DECIDE = (
    "This report does not decide which costs count, whether a cost is actually "
    "incurred or reasonable, or whether a cost is already included in the "
    "guideline figure. For those questions you can ask a lawyer, your court's "
    "self-help center, or its family law facilitator."
)
NOTE_ADDITIONAL_BASIC = (
    "The basic support amount above is this report's own arithmetic. FC "
    "4061(d) reduces by the basic support \"ordered to be paid\", which can "
    "differ from this figure. Family Code section 4061(b)(1) starts from the "
    "basic support amount as adjusted for any section 4057(b) factors. This "
    "report starts from the formula amount, with no such adjustment."
)


def paginate(body_lines):
    """This report's pages: pages.paginate with this report's identity line."""
    return pages.paginate(body_lines, IDENTITY_LINE, BODY_LINES_PER_PAGE)


def _parent(letter):
    """`Parent A` for "A"; "none" stays as it is."""
    return "none" if letter == "none" else "Parent " + letter


def _support_row(result):
    """The support line; in a low-income range its label says it is only the top of the range."""
    label = "Support amount"
    if result.lia.applies:
        # Not an answer: the range below is the output (FC 4055(c)).
        label = "Top of the support range, before any low-income reduction"
    return _Row(label, money(result.support), "FC 4055(a), (b)(4)")


def _low_income_lines(result):
    """The FC 4055(b)(7) section: the threshold, and the range when the adjustment applies."""
    lia = result.lia
    lines = [
        _Title(LOW_INCOME_HEADING),
        _Row(
            "Threshold",
            money(lia.threshold) + " = hourly minimum wage x 40 x 52 / 12",
            "FC 4055(b)(7)",
        ),
    ]
    if lia.applies:
        lines += [
            "  The paying parent's net disposable income is less than the threshold: "
            "a rebuttable presumption that the paying parent is entitled to a "
            "low-income adjustment applies (FC 4055(b)(7)).",
            _Row("Permitted reduction", "0.00 to " + money(lia.max_reduction), "FC 4055(b)(7), (c)"),
            _Row(
                "Support range",
                "%s to %s" % (money(lia.range_low), money(lia.range_high)),
                "FC 4055(c)",
            ),
            NO_SINGLE_FIGURE_LINE,
            READING_R2_LINE,
        ]
    elif result.payer == "none":
        lines.append(
            "  There is no paying parent, so the low-income adjustment does not apply "
            "(FC 4055(b)(7))."
        )
    else:
        lines.append(
            "  The paying parent's net disposable income is not less than the threshold, "
            "so the low-income adjustment does not apply (FC 4055(b)(7))."
        )
    return lines


def _allocation_end_lines(end, children, total_words):
    """C3, C4 and C5 for one end of the amount."""
    lines = []
    for count, shown in enumerate(end.cumulative, start=1):
        lines.append(
            _Row(
                "Amount of support for %d %s" % (count, "child" if count == 1 else "children"),
                cents_text(shown),
                "FC 4055(b)(4)",
            )
        )
    for position, shown in enumerate(end.per_child, start=1):
        tag = ""
        if position == 1:
            tag = ", youngest"
        if position == children:
            tag = ", oldest"
        lines.append(_Row("Child %d%s" % (position, tag), cents_text(shown), "FC 4055(b)(8)"))
    lines.append(ALLOCATION_HOW_LINE % total_words)
    return lines


def _allocation_lines(result, shown):
    """The allocation block (strings C and D), for a non-None allocation."""
    lines = [_Title(ALLOCATION_HEADING), ALLOCATION_UNLESS_LINE]
    if shown.bottom is None:
        lines += _allocation_end_lines(shown.top, result.children, "the support amount above")
        lines.append(ALLOCATION_ROUNDING_LINE)
    else:
        lines.append(ALLOCATION_TOP_LINE)
        lines += _allocation_end_lines(shown.top, result.children, "that end of the range")
        lines.append(ALLOCATION_BOTTOM_LINE)
        lines += _allocation_end_lines(shown.bottom, result.children, "that end of the range")
        lines += [ALLOCATION_ROUNDING_LINE, ALLOCATION_RANGE_LINE, ALLOCATION_REDUCTION_LINE]
    ends = [shown.top] + ([shown.bottom] if shown.bottom is not None else [])
    if any(amount == 0 for end in ends for amount in end.per_child):
        lines.append(ALLOCATION_ZERO_LINE)
    return lines


def _percent_text(hundredths):
    """Hundredths of a percent as text: 5702 is 57.02."""
    return cents_text(hundredths)


def _additional_end_lines(end, a_typed, b_typed):
    """The reduction lines for one end of the support amount."""
    lines = [ADDITIONAL_REDUCTION_HEADING]
    if end.support_cents == 0:
        lines.append(ADDITIONAL_ZERO_SUPPORT_LINE)
        return lines
    support = cents_text(end.support_cents)
    if end.paying == "A":
        paying, typed, reduced = "A", a_typed, end.a_reduced
        other, other_figure = "B", end.b_reduced
    else:
        paying, typed, reduced = "B", b_typed, end.b_reduced
        other, other_figure = "A", end.a_reduced
    lines += [
        _Row(
            "Parent %s, the paying parent in this report" % paying,
            "%s - %s = %s" % (money(typed), support, money(reduced)),
            indent="    ",
        ),
        _Row(
            "Parent %s is not increased by support received" % other,
            money(other_figure),
            indent="    ",
        ),
    ]
    return lines


def _additional_lines(result):
    """The additional child support section, for any GuidelineResult."""
    extra = result.additional
    if extra is None:
        return [_Title(ADDITIONAL_REST_HEADING), ADDITIONAL_REST_LINE]

    def cost(label, section, value):
        shown = ADDITIONAL_NOT_ENTERED if value is None else money(value)
        return _Row(label, shown, section, indent="    ")

    lines = [
        _Title(ADDITIONAL_HEADING),
        ADDITIONAL_COSTS_LINE,
        cost(ADDITIONAL_CHILDCARE_LABEL, ADDITIONAL_CHILDCARE_SECTION, extra.childcare),
        cost(ADDITIONAL_HEALTH_LABEL, ADDITIONAL_HEALTH_SECTION, extra.health),
        _Row(ADDITIONAL_TOTAL_LABEL, cents_text(extra.total_cents), indent="    "),
    ]
    if extra.share_percent is not None:
        lines += [
            ADDITIONAL_CHOSEN_LINE
            % (plain(extra.share_percent, 2), plain(100 - extra.share_percent, 2)),
            _Row("Parent A", cents_text(extra.a_cents), indent="    "),
            _Row("Parent B", cents_text(extra.b_cents), indent="    "),
        ]
        return lines
    lines += [
        ADDITIONAL_FIGURES_LINE,
        _Row(ADDITIONAL_A_TYPED_LABEL, money(extra.a_adjusted), indent="    "),
        _Row(ADDITIONAL_B_TYPED_LABEL, money(extra.b_adjusted), indent="    "),
    ]
    for end in extra.ends:
        if extra.ranged:
            heading = ADDITIONAL_TOP_LINE if end.label == "top" else ADDITIONAL_BOTTOM_LINE
            lines.append(heading % cents_text(end.support_cents))
        lines += _additional_end_lines(end, extra.a_adjusted, extra.b_adjusted)
        denominator = money(end.a_reduced + end.b_reduced)
        lines += [
            ADDITIONAL_SPLIT_HEADING,
            _Row(
                "Parent A",
                "%s / %s = %s%%: %s"
                % (
                    money(end.a_reduced),
                    denominator,
                    _percent_text(end.a_percent_hundredths),
                    cents_text(end.a_cents),
                ),
                indent="    ",
            ),
            _Row(
                "Parent B",
                "%s / %s = %s%%: %s"
                % (
                    money(end.b_reduced),
                    denominator,
                    _percent_text(end.b_percent_hundredths),
                    cents_text(end.b_cents),
                ),
                indent="    ",
            ),
        ]
    return lines


def _additional_notes(result):
    """The closing notes of spec section 5 (N1 to N4) that go with a split."""
    extra = result.additional
    if extra is None:
        return []
    notes = []
    if extra.share_percent is None:
        notes.append(NOTE_ADDITIONAL_INCOME)
    notes += [NOTE_ADDITIONAL_MAY, NOTE_ADDITIONAL_DECIDE, NOTE_ADDITIONAL_BASIC]
    return notes


def _body(result):
    """The report's body lines in order, for a GuidelineResult. Both layouts use these."""
    hn = result.a_ndi if result.high_earner == "A" else result.b_ndi
    arrangement = result.same_time_sharing_arrangement
    echo = result.children >= 2 and arrangement is not None
    shown = allocation(result)
    by_child = result.a_time_percent_by_child
    if by_child is None:
        share_row = _Row("Parent A's share of time", plain(result.a_time_percent, 2) + "%")
    else:
        share_row = _Row(
            "Parent A's share of time, by child",
            ", ".join(plain(share, 2) + "%" for share in by_child),
        )
    differ = by_child is not None and any(share != by_child[0] for share in by_child)
    body = [
        _Title("Guideline child support (California Family Code section 4055)"),
        "Amounts are monthly dollars, rounded to the nearest cent (halves round up).",
        TEXT_USED_LINE,
        "",
        _Title("Inputs as given"),
        _Row("Parent A net disposable income", money(result.a_ndi)),
        _Row("Parent B net disposable income", money(result.b_ndi)),
        share_row,
        _Row("Number of children", "%d" % result.children),
        _Row("Hourly state minimum wage used", money(result.minimum_wage_hourly), "Lab. Code 1182.12"),
    ]
    if echo:
        body.append(_Row(ECHO_SAME_TIME_SHARING_LABEL, arrangement))
    body += [
        "",
        _Title("Formula"),
        _Row("Total net disposable income, TN", money(result.tn), "FC 4055(b)(1)(E)"),
        _Row("High earner", _parent(result.high_earner), "FC 4055(b)(1)(C)"),
        _Row("High earner's share of time, H%", plain(result.h_percent, 2) + "%", "FC 4055(b)(1)(D)"),
    ]
    if by_child is not None:
        body.append(READING_AVERAGE_LINE)
    body += [
        _Row("K table row", "%d" % result.k_row, "FC 4055(b)(3)"),
        _Row("K", fixed(result.k, 6), "FC 4055(b)(3)"),
    ]
    gap = k_table_gap(result)
    if gap is not None:
        used_range, other_k = gap
        body.append(K_GAP_LINE % (money(result.tn), used_range, fixed(other_k, 6)))
    body += [
        _Row("HN, the high earner's net disposable income", money(hn)),
        _Row("Formula result, CS = K[HN - (H%)(TN)]", money(result.cs_formula), "FC 4055(a)"),
        _Row("Children multiplier", plain(result.multiplier, 3), "FC 4055(b)(4)"),
        _Row("CS times multiplier", money(result.cs_total), "FC 4055(b)(4)"),
        _Row("Paying parent", _parent(result.payer), "FC 4055(b)(5)"),
        _support_row(result),
        FORMULA_ONLY_LINE,
        "",
    ]
    body += _low_income_lines(result)
    if shown is not None:
        body += [""] + _allocation_lines(result, shown)
    body += [""] + _additional_lines(result)
    body += ["", NOTE_NDI, NOTE_TIME_SHARE]
    if result.children >= 2:
        if arrangement == "no":
            body.append(NOTE_PER_CHILD_DIFFERENT)
        elif differ:
            body.append(NOTE_PER_CHILD_DIFFERENT_SHARES)
        elif arrangement is None:
            body.append(NOTE_PER_CHILD_NO_FLAG)
        elif shown is None:
            body.append(NOTE_PER_CHILD_NO_PAYER)
    body += _additional_notes(result)
    body += ["", UNCERTIFIED_LINE, "", CLOSING_LINE]
    return body


def render_report(result):
    """Return the full report text for a GuidelineResult."""
    return "\f".join(paginate(_body(result)))


def render_markdown(result):
    """Return the same report as Markdown, figures in tables, for a GuidelineResult.

    The identity line opens every page as a plain paragraph, at the lines where the text report's
    pages break. Like render_report, the result has no final newline; the command adds one.
    """
    return _markdown(pages.split(_body(result), BODY_LINES_PER_PAGE))


def _markdown(chunks):
    """The body lines of each page as Markdown blocks: tables, bold titles, paragraphs."""
    blocks = []
    rows = []

    def close_table():
        # A table ends where a paragraph, a title, a blank line or a page does.
        if rows:
            blocks.append("\n".join([TABLE_HEADER, TABLE_RULE] + rows))
            rows.clear()

    for chunk in chunks:
        close_table()
        blocks.append(IDENTITY_LINE)
        for line in chunk:
            if isinstance(line, _Row):
                label, value, section = line.cells
                rows.append("| %s | %s | %s |" % (label, value, section))
                continue
            close_table()
            if isinstance(line, _Title):
                blocks.append("**%s**" % line)
            elif line:
                blocks.append(line.lstrip(" "))
    close_table()
    return "\n\n".join(blocks)
