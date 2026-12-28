# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Jose Miguel Hernandez
"""Command line: python3 -m family_law_toolkit.timeline --orders FILE --as-of YYYY-MM-DD.

Exit status 0 prints a timeline; 2 prints one line on standard error and no timeline
(spec docs/specs/order-timeline.md, sections 3.1 and 6). Writing and reporting a failure are
family_law_toolkit/console.py's, as for every tool.
"""

import argparse
import sys

from family_law_toolkit import console
from family_law_toolkit.timeline import records, report, status

_PROG = "python3 -m family_law_toolkit.timeline"
# Spec section 6 puts this shorter name before ": error:", not the command as typed.
_NAME = "family_law_toolkit.timeline"
_UNFINISHED = "the timeline was not produced"
_OTHER = "internal error; the timeline was not produced"

_HELP_TEXT = """\
usage: python3 -m family_law_toolkit.timeline --orders FILE --as-of YYYY-MM-DD
                                              [--format text|json]

Show, for one date, what the entries you typed say about each term and about
notice of it: first using only the entries dated on or before that date, then
using every entry in the file.
{educational}

Required:
  --orders FILE
      Your JSON file of orders, notices, stays, vacaturs and later ends
  --as-of YYYY-MM-DD
      The date to ask about

Optional:
  --format text|json
      The form of the output; text if you do not give it

The file is read as UTF-8 JSON, up to 200,000 bytes.

For entered_on, type the date the court's record shows for this entry.
One decision can have a minutes date and a later date for the written order.
This tool does not choose between them.
For a notice, use the date the paper showing it went into the court's record.
For notices only, type null for entered_on if there is no entry date.
This tool cannot see a conflict with a term that no entry names.

It reports what the entries say. It does not say whether an order was followed,
whether any notice was enough, or what to do.

Where two later ends give a term different last days, both ids are named once
the first of those days has passed. In JSON, a term that has ended this way
carries the earlier end as earlier_end when its status is ended. When another
status comes first, earlier_end is null and detail names both days.

Exit status: 0 the timeline was printed, 2 it was not produced.
""".format(educational=report.EDUCATIONAL_LINE)


class _Parser(console.OneLineParser):
    def error(self, message):
        # argparse puts typed words into some messages, so they are escaped as file text is.
        raise console.UsageError(records.shown(message))


def _format(value):
    # Not argparse's `choices`: its message holds a word section 9.1 bars.
    if value not in ("text", "json"):
        raise argparse.ArgumentTypeError("use text or json")
    return value


def _parse(arguments):
    parser = _Parser(prog=_PROG, allow_abbrev=False, add_help=False)
    parser.add_argument("--orders", required=True, action="append")
    parser.add_argument("--as-of", required=True, action="append")
    parser.add_argument("--format", action="append", type=_format)
    args = parser.parse_args(arguments)
    # As the compare command: a repeated flag would silently drop a value.
    for name, values in (("orders", args.orders), ("as-of", args.as_of), ("format", args.format)):
        if values and len(values) > 1:
            raise console.UsageError("--%s was given more than once" % name)
    return args


def _asks_for_json(arguments):
    """Read from the raw arguments, so a refusal is one JSON object even when the
    command line itself could not be parsed."""
    return "--format=json" in arguments or any(
        flag == "--format" and value == "json" for flag, value in zip(arguments, arguments[1:])
    )


def _refuse_json(arguments, reason):
    """Spec section 6: in JSON mode a refused run is one object on standard output."""
    if _asks_for_json(arguments):
        try:
            console.write("stdout", report.dumps({"status": "refused", "reason": reason}))
        except console.WriteFailure:
            pass  # the line on standard error and the exit status still say it


def _timeline(arguments):
    args = _parse(arguments)
    as_of = records.parse_date(args.as_of[0])
    if as_of is None:
        raise records.Refused("--as-of is not a calendar date, YYYY-MM-DD")
    matter = records.load(args.orders[0])
    left = status.evaluate(matter, as_of, everything=False)
    right = status.evaluate(matter, as_of, everything=True)
    render = report.render_json if args.format == ["json"] else report.render_text
    return render(as_of, matter, left, right)


def _run(arguments):
    if console.wants_help(arguments):
        console.write("stdout", _HELP_TEXT)
        return 0
    try:
        console.write("stdout", _timeline(arguments))
        return 0
    except console.CommandError as error:
        _refuse_json(arguments, str(error))
        raise
    except Exception as error:
        # Spec section 6, "any other error": records.OtherError or anything unforeseen. It is
        # caught here, not left to console.internal_error_message, whose sentence holds a word
        # section 9.1 bars and calls every such run a toolkit fault; OtherError is often a file
        # this tool does not take. The debug lines still say where it was raised.
        _refuse_json(arguments, _OTHER)
        raise console.CommandError(_OTHER) from error


def main(argv=None):
    """Run the command. Exit status: 0 printed, 2 not produced, 130 stopped from the keyboard."""
    arguments = sys.argv[1:] if argv is None else list(argv)
    return console.run_command(_NAME, _run, arguments, _UNFINISHED)


if __name__ == "__main__":
    sys.exit(main())
