# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Jose Miguel Hernandez
"""What the two PDF tools and their tests share: finding poppler, and saying what went wrong.

Each tool is a script in its own folder, so each puts this folder on the import path before it
imports this module, and this module does the same for the repository root, where
family_law_toolkit/console.py holds the error and debug rules every tool follows.
"""

import importlib.util
import os
import shutil
import sys

PDF_DIR = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(PDF_DIR)
if _ROOT not in sys.path:
    sys.path.insert(1, _ROOT)

from family_law_toolkit import console  # noqa: E402

# Where Homebrew puts poppler: on an Apple-silicon Mac, then on an Intel one. They come before the
# PATH, so a Mac that worked before uses the same programs as before.
HOMEBREW_BINS = ("/opt/homebrew/bin", "/usr/local/bin")


class ToolError(Exception):
    """A run that stops, with the exit status its README gives and whole sentences to print."""

    def __init__(self, code, message):
        Exception.__init__(self, message)
        self.code = code
        self.message = message


def need_packages(code, *names):
    """Stop with status `code` when a package from pdf/requirements.txt is not installed.

    It names this Python, because the usual cause is a tool run with the system's python3 instead of
    the virtual environment's.
    """
    missing = [name for name in names if importlib.util.find_spec(name) is None]
    if missing:
        raise ToolError(code, "%s not installed for this Python (%s). Run the tool with the python of the "
                        "virtual environment you installed pdf/requirements.txt into; the README's section "
                        "on the PDF tools shows how to make one"
                        % (" and ".join(missing) + (" is" if len(missing) == 1 else " are"), sys.executable))


def poppler_variable(program):
    """The environment variable that names a poppler program: PAGE_RENDER_PDFINFO for pdfinfo."""
    return "PAGE_RENDER_" + program.upper()


def find_poppler(program):
    """The path of a poppler program (pdftoppm, pdfinfo or pdftotext), or a ToolError, status 2.

    The environment variable wins, and is an error when it names nothing that can run. Then come
    Homebrew's two folders, then the PATH.
    """
    variable = poppler_variable(program)
    chosen = os.environ.get(variable)
    if chosen:
        if os.path.isfile(chosen) and os.access(chosen, os.X_OK):
            return chosen
        raise ToolError(2, "%s is set to %s, which is not a program that can run. Correct it or unset it"
                        % (variable, chosen))
    for folder in HOMEBREW_BINS:
        path = os.path.join(folder, program)
        if os.path.isfile(path) and os.access(path, os.X_OK):
            return path
    found = shutil.which(program)
    if found:
        return found
    raise ToolError(2, "%s, one of the poppler programs, was not found in %s or on the PATH. Install "
                    "poppler (macOS: brew install poppler; Debian or Ubuntu: apt install poppler-utils), "
                    "or set %s to its full path" % (program, " or ".join(HOMEBREW_BINS), variable))


def run_tool(program, run, unfinished):
    """Call run() and return its exit status, turning every failure into one error line.

    A ToolError exits with its own status; anything else is a fault in the tool, status 5.
    `unfinished` is the clause that says what did not happen, such as "no PDF was written".
    """
    try:
        return run()
    except ToolError as error:
        console.report_failure(program, error.message, error)
        return error.code
    except console.CommandError as error:
        console.report_failure(program, str(error), error)
        return 5
    except Exception as error:
        console.report_failure(program, console.internal_error_message(error, unfinished), error)
        return 5
    except KeyboardInterrupt:
        console.report_failure(program, "stopped from the keyboard; %s." % unfinished)
        return 130
