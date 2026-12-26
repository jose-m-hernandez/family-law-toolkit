# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Jose Miguel Hernandez
"""Every command printed in docs/derivations/ still gives the output printed under it.

The golden cases are only as good as the hand derivations behind them, so the working is run, not
trusted. The commands use fractions.Fraction as a calculator and must not import the toolkit; a
derivation that did would only show that the calculator agrees with itself.

guideline-step-1.md writes its steps as inline expressions, not commands, and is not run here; its
results are the golden values in tests/golden/guideline_step1.json.
"""

import contextlib
import io
import re
import unittest
from pathlib import Path

DERIVATIONS = Path(__file__).resolve().parent.parent / "docs" / "derivations"
HELPER = re.compile(r'^ +P="(.*)"$', re.MULTILINE)
STEP = re.compile(r'^ +python3 -I -c "(\$P; )?(.*)"\n +-> (.*)$', re.MULTILINE)
COMMAND = re.compile(r'^ +python3 ', re.MULTILINE)
# How many commands each file prints, so that a change of layout cannot quietly run fewer.
FILES = {"guideline-step-2.md": 77, "add-ons.md": 11}


# A note some steps add after their output; the amount in it is checked too.
EQUAL_TO_SHOWN = re.compile(r", equal to the shown ([0-9.]+)\.$")


def printed(code):
    """What the code prints, its lines joined as the page joins them, with only Python's own names."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        exec(compile(code, "derivation", "exec"), {"__name__": "derivation"})
    return " | ".join(out.getvalue().rstrip("\n").split("\n"))


class DerivationTests(unittest.TestCase):
    def test_every_printed_command_gives_its_printed_output(self):
        for name, count in FILES.items():
            text = (DERIVATIONS / name).read_text(encoding="utf-8")
            helpers = HELPER.findall(text)
            self.assertEqual(len(helpers), 1, name)
            steps = STEP.findall(text)
            self.assertEqual((len(steps), len(COMMAND.findall(text))), (count, count), name)
            for number, (uses_helper, code, expected) in enumerate(steps, 1):
                with self.subTest(file=name, command=number):
                    if uses_helper:
                        code = helpers[0] + "; " + code
                    self.assertNotIn("family_law_toolkit", code)
                    # Characters a shell would change inside double quotes.
                    self.assertNotRegex(code, r'[$`\\]')
                    note = EQUAL_TO_SHOWN.search(expected)
                    if note:
                        expected = expected[:note.start()]
                        self.assertEqual(note.group(1), expected)
                    self.assertEqual(printed(code), expected)


if __name__ == "__main__":
    unittest.main()
