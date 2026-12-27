# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Jose Miguel Hernandez
"""Command line: python3 -m family_law_toolkit.support --a-ndi ... (five flags required, seven optional).

This file turns flags into the inputs of guideline.compute() and additional.compute_additional(),
and their errors into sentences about the flags the person typed. It does no arithmetic and writes
no report text: those are in guideline.py, additional.py and report.py.
"""

import dataclasses
import difflib
import re
import sys

from family_law_toolkit import console
from family_law_toolkit.support.additional import (
    AdditionalSupportRefused,
    compute_additional,
)
from family_law_toolkit.support.amounts import InputError, parse_amount, parse_percent
from family_law_toolkit.support.guideline import compute
from family_law_toolkit.support.report import render_markdown, render_report

_PROG = "python3 -m family_law_toolkit.support"
_UNFINISHED = "no report was printed"
_FLAG_SHAPE = re.compile(r"--[A-Za-z]+(?:-[A-Za-z]+)*\Z")

# Each input's name in compute() and compute_additional(), and the flag that gives it. "format" is
# not an input (it only picks the layout); it is here so that a repeat or a bad value is refused
# the same way as for any other flag.
_FLAG_FOR_NAME = {
    "a_ndi": "--a-ndi",
    "b_ndi": "--b-ndi",
    "a_time_percent": "--a-time-percent",
    "children": "--children",
    "minimum_wage_hourly": "--minimum-wage-hourly",
    "same_time_sharing_arrangement": "--same-time-sharing-arrangement",
    "childcare_monthly": "--childcare-monthly",
    "uninsured_health_monthly": "--uninsured-health-monthly",
    "a_adjusted_ndi": "--a-adjusted-ndi",
    "b_adjusted_ndi": "--b-adjusted-ndi",
    "a_cost_share_percent": "--a-cost-share-percent",
    "format": "--format",
}
# The layouts --format accepts. Only the names are kept here: the renderer is chosen where the
# report is printed (in _run), so a renderer swapped at run time is the one that runs.
_LAYOUTS = ("text", "markdown")
_REQUIRED = ("a_ndi", "b_ndi", "a_time_percent", "children", "minimum_wage_hourly")

# The inputs of the additional child support section, in the order their values are checked.
_COST_SHARE = "a_cost_share_percent"
_ADDITIONAL = (
    "childcare_monthly",
    "uninsured_health_monthly",
    "a_adjusted_ndi",
    "b_adjusted_ndi",
    _COST_SHARE,
)
# The one flag that may repeat: once per child.
_REPEATABLE = "a_time_percent"

# Shown in the refusals that ask for the income figures (docs/specs/add-ons.md, 3.3).
E3 = (
    "If no spousal support is or has been ordered, enter the same figures you "
    "gave for `--a-ndi` and `--b-ndi`."
)


_HELP_TEXT = """\
usage: python3 -m family_law_toolkit.support --a-ndi AMOUNT --b-ndi AMOUNT
       --a-time-percent PERCENT --children COUNT
       --minimum-wage-hourly AMOUNT [--same-time-sharing-arrangement yes|no]
       [--childcare-monthly AMOUNT] [--uninsured-health-monthly AMOUNT]
       [--a-adjusted-ndi AMOUNT --b-adjusted-ndi AMOUNT]
       [--a-cost-share-percent PERCENT] [--format text|markdown]

Guideline child support (California Family Code section 4055)
Educational; not legal advice; not certified for court filing; consult counsel. This tool is educational and is not a substitute for the advice of an attorney.
This uses California Family Code sections 4055, 4061 and 4062 as operative
September 1, 2024. It does not compute support under earlier or later
versions of those sections.

Required:
  --a-ndi AMOUNT
      Parent A net disposable income
  --b-ndi AMOUNT
      Parent B net disposable income
  --a-time-percent PERCENT
      Parent A's share of time
      Repeat the flag once per child to enter a share for each child.
  --children COUNT
      Number of children
  --minimum-wage-hourly AMOUNT
      Hourly state minimum wage used (Lab. Code 1182.12)
Optional:
  --same-time-sharing-arrangement yes|no
      All children share one time-sharing arrangement
      It has an effect only with two or more children.
  --format text|markdown
      How the report is printed. The default is text. Both carry the same
      figures and the same notes.
Additional child support (optional):
  --childcare-monthly AMOUNT
      FC 4062(a)(1) names:
      "Childcare costs, if those expenses are actually incurred, related to
      employment or to reasonably necessary education or training for
      employment skills, as described in Section 4063, unless those costs are
      specifically included in the guideline calculation itself."
  --uninsured-health-monthly AMOUNT
      FC 4062(a)(2) names:
      "The reasonable uninsured health care costs for the children as provided
      in Section 4063."
  --a-adjusted-ndi AMOUNT
      Parent A's net disposable income, after any spousal-support adjustment
      you worked out.
      Not reduced for child support: this report makes the FC 4061(d)
      reduction itself.
      If no spousal support is or has been ordered, enter the same figures you
      gave for `--a-ndi` and `--b-ndi`.
  --b-adjusted-ndi AMOUNT
      Parent B's net disposable income, after any spousal-support adjustment
      you worked out.
      Not reduced for child support: this report makes the FC 4061(d)
      reduction itself.
      If no spousal support is or has been ordered, enter the same figures you
      gave for `--a-ndi` and `--b-ndi`.
  --a-cost-share-percent PERCENT
      Parent A's share of the additional child support costs, as you choose it.
These figures are yours to work out. Cost and income figures are monthly
dollars. Give --a-cost-share-percent, or both --a-adjusted-ndi and
--b-adjusted-ndi, with any cost.

Write AMOUNT and PERCENT as plain numbers with at most two decimals, such as
9500.00: no commas, no dollar sign. PERCENT is from 0 to 100. COUNT is a whole
number from 1 to 10.
Net disposable income amounts are monthly dollars; the minimum wage is per
hour.
Parent A and Parent B are labels for the two parents. Use the same labels for
every input.
You enter net disposable income yourself. This version does not work it out
from deductions (FC 4059).
You enter the share of time yourself. The default-proceeding rule (FC
4055(b)(6)) is not applied.
The per-child allocation (FC 4055(b)(8)) is shown only if you add
--same-time-sharing-arrangement yes. It does not apply when the children have
different time-sharing arrangements.
For help working out the figures for your own case, you can ask a lawyer, your
court's self-help center, or its family law facilitator.

Example, with invented numbers:
    python3 -m family_law_toolkit.support --a-ndi 9500.00 --b-ndi 3500.00 --a-time-percent 15 --children 3 --minimum-wage-hourly 21.00

Example with costs, with invented numbers:
    python3 -m family_law_toolkit.support --a-ndi 5000.00 --b-ndi 3000.00 \\
      --a-time-percent 20 --children 1 --minimum-wage-hourly 21.00 \\
      --childcare-monthly 600.00 --uninsured-health-monthly 120.00 \\
      --a-adjusted-ndi 5000.00 --b-adjusted-ndi 3000.00"""


def _build_parser():
    """The twelve options. Each is `append`, so that a flag given twice can be seen and refused."""
    parser = console.OneLineParser(prog=_PROG, allow_abbrev=False, add_help=False)
    for name, flag in _FLAG_FOR_NAME.items():
        parser.add_argument(
            flag,
            dest=name,
            action="append",
            required=name in _REQUIRED,  # no `choices`: the parser would repeat the value it refused
        )
    return parser


def _input_problem(error):
    """An InputError as the sentence the person reads, naming the flag they typed."""
    return console.UsageError(error.worded(_FLAG_FOR_NAME))


def _single_values(args):
    """Every option's one value, or None when it was not given; a repeat is refused."""
    values = {}
    for name, flag in _FLAG_FOR_NAME.items():
        given = getattr(args, name) or []
        if name == _REPEATABLE:
            values[name] = given[0] if len(given) == 1 else given
        elif len(given) > 1:
            raise console.UsageError(
                "%s was given more than once. Give it once, with the value you mean" % flag)
        else:
            values[name] = given[0] if given else None
    return values


def _parse(arguments):
    """The arguments as parsed. What does not belong is refused without repeating any value.

    An unknown flag is looked for first. The parser would report a misspelled --a-ndi only as
    --a-ndi missing, and would print the amount beside an unknown flag.
    """
    for item in arguments:
        flag = item.split("=", 1)[0]
        if flag.startswith("--") and flag not in _FLAG_FOR_NAME.values():
            if not _FLAG_SHAPE.match(flag):  # a value run into the flag, such as --a-ndi9500
                raise console.UsageError(
                    "An argument that starts with -- is not a flag of this command. Put a space "
                    "between a flag and its value")
            near = difflib.get_close_matches(flag, _FLAG_FOR_NAME.values(), n=1)
            raise console.UsageError("%s is not a flag of this command%s" % (
                flag, ". Did you mean %s?" % near[0] if near else ""))
    args, stray = _build_parser().parse_known_args(arguments)
    if stray:
        raise console.UsageError(
            "A value was given that belongs to no flag. Each flag takes one value, with no space in it")
    return args


def _whole_number(name, text):
    """A count typed on the command line. int() alone would also take 1_0 for 10."""
    text = text.strip()
    if not re.match(r"[0-9]+\Z", text) or len(text) > 9:
        raise InputError("{%s} must be a whole number" % name, name,
                         hint="Write how many children the support is for, such as 3.")
    return int(text)


def _additional_values(values):
    """The additional child support inputs as Fractions, or None where not given."""
    parsed = {}
    for name in _ADDITIONAL:
        parse = parse_percent if name == _COST_SHARE else parse_amount
        parsed[name] = None if values[name] is None else parse(name, values[name])
    return parsed


def _combination_refusal(values):
    """The refusal for a combination of the new options, or None (spec 3.3)."""
    share = values[_COST_SHARE]
    a_adjusted = values["a_adjusted_ndi"]
    b_adjusted = values["b_adjusted_ndi"]
    adjusted_given = [
        _FLAG_FOR_NAME[name]
        for name in ("a_adjusted_ndi", "b_adjusted_ndi")
        if values[name] is not None
    ]
    cost_given = (
        values["childcare_monthly"] is not None
        or values["uninsured_health_monthly"] is not None
    )
    if share is not None and adjusted_given:
        return (
            "--a-cost-share-percent was given together with an adjusted-income "
            "option, so it is unclear which split to use. Give one or the other."
        )
    if len(adjusted_given) == 1:
        return (
            "Only %s was given, and this report needs both --a-adjusted-ndi and "
            "--b-adjusted-ndi. %s" % (adjusted_given[0], E3)
        )
    if a_adjusted is not None and b_adjusted is not None and not cost_given:
        return (
            "--a-adjusted-ndi and --b-adjusted-ndi were given with no cost, so "
            "they would go unused. Give --childcare-monthly or "
            "--uninsured-health-monthly, or leave them out."
        )
    if share is not None and not cost_given:
        return (
            "--a-cost-share-percent was given with no cost, so it would go unused. "
            "Give --childcare-monthly or --uninsured-health-monthly, or leave it out."
        )
    if cost_given and share is None and a_adjusted is None:
        return (
            "A cost was entered without a way to split it: give "
            "--a-cost-share-percent, or give both --a-adjusted-ndi and "
            "--b-adjusted-ndi. %s" % E3
        )
    return None


def _run(arguments):
    """Parse, check, compute, print. Returns 0; every refusal is an exception."""
    if console.wants_help(arguments):
        console.write("stdout", _HELP_TEXT + "\n")
        return 0
    values = _single_values(_parse(arguments))
    layout = "text" if values["format"] is None else values["format"]
    if layout not in _LAYOUTS:  # not repeated back: a value typed here by mistake can be an amount
        raise console.UsageError("--format must be text or markdown")
    try:
        extra = _additional_values(values)
        refusal = _combination_refusal(extra)
        if refusal is not None:
            raise console.UsageError(refusal)
        result = compute(
            values["a_ndi"],
            values["b_ndi"],
            values["a_time_percent"],
            _whole_number("children", values["children"]),
            values["minimum_wage_hourly"],
            values["same_time_sharing_arrangement"],
        )
        if extra["childcare_monthly"] is not None or extra["uninsured_health_monthly"] is not None:
            additional = compute_additional(result, *[extra[name] for name in _ADDITIONAL])
            result = dataclasses.replace(result, additional=additional)
    except InputError as error:
        raise _input_problem(error) from error
    except AdditionalSupportRefused as error:
        raise console.UsageError(str(error)) from error
    render = render_markdown if layout == "markdown" else render_report
    console.write("stdout", render(result) + "\n")
    return 0


def main(argv=None):
    """Run the command. Exit status: 0 the report was printed, 2 it could not be."""
    arguments = sys.argv[1:] if argv is None else list(argv)
    return console.run_command(_PROG, _run, arguments, _UNFINISHED)


if __name__ == "__main__":
    sys.exit(main())
