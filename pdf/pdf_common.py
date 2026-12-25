# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Jose Miguel Hernandez
"""What the two PDF tools and their tests share: finding poppler, and saying what went wrong.

Each tool is a script in its own folder, so each puts this folder on the import path before it
imports this module, and this module does the same for the repository root, where
family_law_toolkit/console.py holds the error and debug rules every tool follows.
"""

import os
import sys

PDF_DIR = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(PDF_DIR)
if _ROOT not in sys.path:
    sys.path.insert(1, _ROOT)

from family_law_toolkit import console  # noqa: E402

HOMEBREW_BIN = "/opt/homebrew/bin"  # Homebrew on an Apple-silicon Mac


class ToolError(Exception):
    """A run that stops, with the exit status its README gives and whole sentences to print."""

    def __init__(self, code, message):
        Exception.__init__(self, message)
        self.code = code
        self.message = message


def poppler_variable(program):
    """The environment variable that names a poppler program: PAGE_RENDER_PDFINFO for pdfinfo."""
    return "PAGE_RENDER_" + program.upper()


def find_poppler(program):
    """The path of a poppler program (pdftoppm, pdfinfo or pdftotext), or a ToolError, status 2."""
    path = os.environ.get(poppler_variable(program), os.path.join(HOMEBREW_BIN, program))
    if os.path.isfile(path) and os.access(path, os.X_OK):
        return path
    raise ToolError(2, "%s not found at %s" % (program, path))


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
