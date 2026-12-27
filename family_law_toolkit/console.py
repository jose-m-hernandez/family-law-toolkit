# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Jose Miguel Hernandez
"""What every command line in this repository shares: writing output, and saying what went wrong.

Three rules hold for every tool (docs/decisions/2026-12-25-every-tool-explains-a-failure-the-same-way.md):

1. A run that fails says so on standard error and exits with a non-zero status. It never prints a
   Python traceback, and it never exits 0 when its output was lost.
2. A message names the flag or the file, says what is wrong with it, and says what to do next. It
   does not repeat an amount or a file's text, because those are private.
3. With FAMILY_LAW_TOOLKIT_DEBUG=1 in the environment, a failure also prints where in the code it
   happened. That detail never holds a value the person typed: the exception's own message is
   withheld, and folders outside the toolkit are shortened to a file name.

This module imports only the standard library, and nothing else in the toolkit but its name and
version. The two PDF tools use it too; js/utils/cli.js does the same job for the JavaScript tools.
"""

import argparse
import errno
import os
import sys
import traceback

from family_law_toolkit import TOOLKIT_NAME, __version__

EDUCATIONAL_LINE = "Educational; not legal advice; not certified for court filing; consult counsel. This tool is educational and is not a substitute for the advice of an attorney."
HELP_POINTER = "Run with --help to see what each flag means."
DEBUG_VARIABLE = "FAMILY_LAW_TOOLKIT_DEBUG"
ISSUES_URL = "https://github.com/jose-m-hernandez/family-law-toolkit/issues"

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# What to say for the output errors a person can do something about.
_WRITE_REASONS = {
    errno.EPIPE: "the program reading it stopped early",
    errno.ENOSPC: "the disk is full",
    errno.EBADF: "standard output is closed",
}


class CommandError(Exception):
    """A run that cannot go ahead; the text is what the person reads, as whole sentences."""


class UsageError(CommandError):
    """A command line that cannot be read; the text gains the pointer to --help."""

    def __init__(self, message):
        end = "" if message.endswith("?") else "."
        CommandError.__init__(self, "%s%s %s" % (message.rstrip("."), end, HELP_POINTER))


class WriteFailure(CommandError):
    """Standard output or standard error could not be written."""


class OneLineParser(argparse.ArgumentParser):
    """An argument parser that raises UsageError where argparse would print its usage and exit."""

    def error(self, message):
        raise UsageError(message)


def write(name, text):
    """Write text to sys.stdout or sys.stderr (`name`), as UTF-8 bytes, in one call.

    Bytes, because a terminal or a pipe set to another encoding cannot hold every character a
    report prints. The stream is looked up now, so that a test can replace it. A stream with no
    byte buffer (a notebook, io.StringIO) gets the text itself. Raises WriteFailure.
    """
    stream = getattr(sys, name)
    try:
        if stream is None:
            raise OSError(errno.EBADF, "closed")
        target = getattr(stream, "buffer", None)
        if target is None:
            stream.write(text)
            stream.flush()
        else:
            target.write(text.encode("utf-8"))
            target.flush()
    except Exception as error:
        if name == "stdout":
            _silence_stdout()
        raise WriteFailure(_write_message(error)) from error


def _silence_stdout():
    """Point standard output at the null device, or Python fails again when it flushes at exit."""
    try:
        devnull = os.open(os.devnull, os.O_WRONLY)
        try:
            os.dup2(devnull, sys.stdout.fileno())
        finally:
            os.close(devnull)
    except Exception:
        pass


def _write_message(error):
    """What to print when output could not be written: the reason, and that it may be cut short."""
    number = getattr(error, "errno", None)
    reason = _WRITE_REASONS.get(number)
    if reason is None:
        reason = errno.errorcode.get(number, type(error).__name__)
    return "cannot write output: %s. What was printed, if anything, is not complete." % reason


def debug_on(environ=None):
    """True when FAMILY_LAW_TOOLKIT_DEBUG is set to anything but nothing or 0."""
    value = (os.environ if environ is None else environ).get(DEBUG_VARIABLE, "")
    return value.strip() not in ("", "0")


def _shown_path(filename):
    """A path inside the toolkit from its root; any other path as its file name only."""
    full = os.path.abspath(filename)
    if full.startswith(_ROOT + os.sep):
        return full[len(_ROOT) + 1:].replace(os.sep, "/")
    return os.path.basename(filename)


def _frames(error):
    """The calls an error passed through, outermost first."""
    return traceback.extract_tb(error.__traceback__)


def fault_place(error):
    """`TypeError at family_law_toolkit/compare/report.py:88`: the last toolkit line it passed."""
    place = None
    for frame in _frames(error):
        if os.path.abspath(frame.filename).startswith(_ROOT + os.sep) or place is None:
            place = "%s:%s" % (_shown_path(frame.filename), frame.lineno)
    return type(error).__name__ + (" at " + place if place else "")


def internal_error_message(error, unfinished):
    """The one-line text for a fault in the toolkit itself. `unfinished` says what did not happen."""
    message = "internal error (%s); %s. This is a fault in the toolkit, not in what you gave it." % (
        fault_place(error), unfinished)
    if not debug_on():
        message += " To see where it stopped, run it again with %s=1 set." % DEBUG_VARIABLE
    return message + " You can report it, without your figures or files, at %s" % ISSUES_URL


def debug_lines(error):
    """Where a failure was raised, one line per call, holding nothing the person typed."""
    chain, seen = [], set()
    while error is not None and id(error) not in seen:
        seen.add(id(error))
        chain.append(error)
        error = error.__cause__ or error.__context__
    lines = ["debug: %s %s, Python %d.%d.%d, %s" % (
        (TOOLKIT_NAME, __version__) + tuple(sys.version_info[:3]) + (sys.platform,))]
    for link in chain:
        number = getattr(link, "errno", None)
        code = " (%s)" % errno.errorcode[number] if number in errno.errorcode else ""
        lines.append("debug: %s%s; its message is withheld, because it can repeat what you typed"
                     % (type(link).__name__, code))
        for frame in _frames(link):
            lines.append("debug:   %s:%s in %s" % (_shown_path(frame.filename), frame.lineno, frame.name))
    return lines


def report_failure(program, message, error=None, clean=str):
    """Print `program: error: message` on standard error, then the debug lines if they are on.

    `clean` escapes the message before it is printed; debug lines hold only names from the code.
    Nothing is raised when standard error itself cannot be written: the exit status still tells.
    """
    text = clean("%s: error: %s" % (program, message)) + "\n"
    if error is not None and debug_on():
        text += "".join(line + "\n" for line in debug_lines(error))
    try:
        write("stderr", text)
    except WriteFailure:
        pass


def wants_help(arguments):
    """--help and -h win over every other argument, so they are looked for first."""
    return "-h" in arguments or "--help" in arguments


def run_command(program, run, arguments, unfinished, clean=str):
    """Call run(arguments) and return its exit status, or 2 with one error line when it fails.

    `unfinished` is the clause an internal error uses to say what did not happen, such as "the
    comparison did not finish". Ctrl-C ends the run with status 130, the shell's own convention.
    """
    try:
        return run(arguments)
    except CommandError as error:
        report_failure(program, str(error), error, clean)
    except Exception as error:
        report_failure(program, internal_error_message(error, unfinished), error, clean)
    except KeyboardInterrupt:
        report_failure(program, "stopped from the keyboard; %s." % unfinished, None, clean)
        return 130
    return 2
