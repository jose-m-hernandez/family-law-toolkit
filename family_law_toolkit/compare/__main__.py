# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Jose Miguel Hernandez
"""Command line: python3 -m family_law_toolkit.compare --old FILE --new FILE.

This file reads the two files and turns every refusal into a sentence (docs/specs/compare-drafts.md,
sections 3 and 7). What counts as a difference is in differences.py, and the report in report.py.
Exit status: 0 the files are identical byte for byte, 1 they differ, 2 the comparison could not run.
"""

import errno
import os
import stat
import sys

from family_law_toolkit import console
from family_law_toolkit.compare import differences, report

_LIMIT = "{:,}".format(differences.MAX_BYTES)
_PROG = "python3 -m family_law_toolkit.compare"
_UNFINISHED = "the comparison did not finish"
_REFUSED_SUFFIXES = (".pdf", ".docx", ".doc", ".rtf", ".odt")
# Section 7's messages: what is wrong, then what to do next.
_NOT_PLAIN = (
    "is not a plain-text file; this version reads plain text and Markdown only. "
    "Save its text as a .txt file and compare that."
)
_NO_TEXT = (
    "has no text to compare: it is empty or holds only blank space. "
    "Check that it is the file you meant."
)
_SPLIT = "Split both files at the same place and compare the parts."

_HELP_TEXT = """\
usage: python3 -m family_law_toolkit.compare --old FILE --new FILE

Compare the text of two files.
{educational}

Required:
  --old FILE
      One file: plain text or Markdown
  --new FILE
      The other file: plain text or Markdown

Each file is read as UTF-8 text, up to {limit} bytes. PDF and Word files are
not read. "Old" and "new" are your labels; this tool does not check which file
is older.
It lists differences in the text. It does not say whether any difference
matters.
The report is not a certified comparison and is not a court record.

Exit status: 0 the files are identical byte for byte, 1 they differ, 2 the
comparison could not run.""".format(educational=console.EDUCATIONAL_LINE, limit=_LIMIT)


def _build_parser():
    """Two required options, each `append`, so that one given twice can be seen and refused."""
    parser = console.OneLineParser(prog=_PROG, allow_abbrev=False, add_help=False)
    parser.add_argument("--old", required=True, action="append")
    parser.add_argument("--new", required=True, action="append")
    return parser


def _reason(error):
    """Section 7 row 2: why a file cannot be read, and what to do about it."""
    if error.errno in (errno.ENOENT, errno.ENOTDIR):
        return (
            "no such file. Check the spelling; a path is read from the folder the "
            "command runs in."
        )
    if error.errno in (errno.EACCES, errno.EPERM):
        return "permission denied. Allow your account to read it, or use a copy you can open."
    return "it could not be read (%s). Copy it to another place and compare the copy." % (
        errno.errorcode.get(error.errno, "no error number"))


def _read(option, path):
    """Section 7 rows 2 to 4 for one file."""
    try:
        mode = os.stat(path).st_mode
    except OSError as error:
        raise console.CommandError("cannot read %s %s: %s" % (option, path, _reason(error))) from error
    if stat.S_ISDIR(mode):
        raise console.CommandError("cannot read %s %s: it is a folder. Name one text file inside it." % (option, path))
    if not stat.S_ISREG(mode):
        raise console.CommandError("cannot read %s %s: it is not a regular file. Save its text to a file first." % (option, path))
    try:
        with open(path, "rb") as handle:
            data = handle.read(differences.MAX_BYTES + 1)
    except OSError as error:
        raise console.CommandError("cannot read %s %s: %s" % (option, path, _reason(error))) from error
    if len(data) > differences.MAX_BYTES:
        raise console.CommandError(
            "%s %s is larger than %s bytes. %s" % (option, path, _LIMIT, _SPLIT))
    if path.lower().endswith(_REFUSED_SUFFIXES):
        raise console.CommandError("%s %s %s" % (option, path, _NOT_PLAIN))
    return data


def _refusal(option, path, data, reason):
    """Section 7 rows 6 to 8: a file whose content check() refused."""
    if reason == "not-plain-text":
        words = _NOT_PLAIN
    elif reason == "not-utf-8":
        words = (
            "cannot be read as UTF-8: the first byte that does not fit is on line %d. "
            "Save the file again as UTF-8 text." % differences.first_bad_line(data)
        )
    else:
        words = _NO_TEXT
    return console.CommandError("%s %s %s" % (option, path, words))


def _paths(arguments):
    """Section 3.1: the two paths, once each, and neither a lone dash."""
    args = _build_parser().parse_args(arguments)
    paths = {}
    for name in ("old", "new"):
        values = getattr(args, name)
        if len(values) > 1:
            raise console.UsageError("--%s was given more than once" % name)
        if values[0] == "-":
            raise console.UsageError("--%s cannot be -" % name)
        paths[name] = values[0]
    return paths


def _run(arguments):
    """The checks of section 7 in their order, then the report. Returns 0 or 1."""
    if console.wants_help(arguments):
        console.write("stdout", _HELP_TEXT + "\n")
        return 0
    paths = _paths(arguments)
    data = {name: _read("--" + name, paths[name]) for name in ("old", "new")}
    if os.path.samefile(paths["old"], paths["new"]):
        raise console.CommandError("--old and --new name the same file. Give two different files.")
    for name in ("old", "new"):
        try:
            differences.check(data[name])
        except differences.Refused as refused:
            raise _refusal("--" + name, paths[name], data[name], refused.reason) from refused
    try:
        result = differences.compare(data["old"], data["new"])
    except differences.TooManyParagraphs as error:
        raise console.CommandError(
            "too many paragraphs lie between the first and last differences to compare "
            "within this tool's limit. " + _SPLIT
        ) from error
    console.write("stdout", report.render_report(result, paths["old"], paths["new"]))
    return 0 if result.identical else 1


def _clean(line):
    """5.3: no path or argument can start an output line or move the cursor."""
    return report.escape(line, space=True)


def main(argv=None):
    """Run the command. Exit status: 0 identical bytes, 1 the files differ, 2 it could not run."""
    arguments = sys.argv[1:] if argv is None else list(argv)
    return console.run_command(_PROG, _run, arguments, _UNFINISHED, _clean)


if __name__ == "__main__":
    sys.exit(main())
