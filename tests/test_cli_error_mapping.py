# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Jose Miguel Hernandez
"""An input compute() refuses is reported with the flag the person typed, never the Python name.

compute() raises amounts.InputError, which knows which of its words are parameter names; the
command fills in the flags. So an ordinary word that happens to equal a parameter name (such as
"children") is never rewritten.
"""

import contextlib
import io
import unittest
from unittest import mock

from family_law_toolkit.support import __main__ as cli_main
from family_law_toolkit.support.amounts import InputError
from family_law_toolkit.support.guideline import compute

PREFIX = "python3 -m family_law_toolkit.support: error: "
POINTER = ". Run with --help to see what each flag means."
PERCENT = "Write Parent A's share, such as 15 for 15 percent"
COUNT = "Write how many children the support is for, such as 3"


def base_flags(**overrides):
    """The valid base flags, with any flag's value(s) replaced; a list value repeats the flag."""
    flags = {
        "--a-ndi": ["6000.00"],
        "--b-ndi": ["2000.00"],
        "--a-time-percent": ["35"],
        "--children": ["2"],
        "--minimum-wage-hourly": ["21.00"],
    }
    for flag, value in overrides.items():
        flags["--" + flag.replace("_", "-")] = value if isinstance(value, list) else [value]
    argv = []
    for flag, values in flags.items():
        for value in values:
            argv.extend([flag, value])
    return argv


def run_main(argv, error=None):
    """Call main in-process, with compute() raising `error` if one is given."""
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        if error is None:
            code = cli_main.main(argv)
        else:
            with mock.patch.object(cli_main, "compute", side_effect=error):
                code = cli_main.main(argv)
    return code, out.getvalue(), err.getvalue()


class CliErrorMappingTests(unittest.TestCase):
    def assert_one_error_line(self, argv, expected_text, error=None):
        code, out, err = run_main(argv, error)
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertEqual(err, PREFIX + expected_text + POINTER + "\n")

    def test_every_refusal_of_a_guideline_input_is_pinned(self):
        rows = [
            (base_flags(a_ndi="1,000"), "--a-ndi is not a decimal number. It has a comma. Write it "
             "without one, such as 9500.00"),
            (base_flags(a_ndi="NaN"), "--a-ndi is not a decimal number. Use only the digits 0 to 9 and "
             "one point, such as 9500.00"),
            (base_flags(a_ndi="4000.001"), "--a-ndi has more than 2 decimals. Round it to two "
             "decimals first, such as 9500.00"),
            (base_flags(a_ndi="1" + "0" * 16), "--a-ndi is too large. Check it for extra digits"),
            (base_flags(b_ndi="-0.01"), "--b-ndi must not be negative. Write 0 or a larger amount"),
            (base_flags(a_time_percent="100.01"), "--a-time-percent must be between 0 and 100. " + PERCENT),
            (base_flags(children="two"), "--children must be a whole number. " + COUNT),
            (base_flags(children="11"), "--children must be between 1 and 10. " + COUNT),
            (base_flags(minimum_wage_hourly="0"), "--minimum-wage-hourly must be greater than "
             "zero. Write the dollars per hour, such as 21.00"),
            (
                base_flags(a_time_percent=["30", "100.01"]),
                "--a-time-percent must be between 0 and 100. " + PERCENT,
            ),
            (
                base_flags(a_time_percent=["30", "40"]) + ["--same-time-sharing-arrangement", "yes"],
                "--a-time-percent gives different percentages per child, and "
                "--same-time-sharing-arrangement is yes: the two inputs contradict each other. "
                "Leave --same-time-sharing-arrangement out, or give every child the same percentage",
            ),
            (
                base_flags(a_time_percent=["30", "40", "50"]),
                "--a-time-percent needs one percentage per child: the number of "
                "percentages differs from --children. Give one percentage for all the children, "
                "or one for each",
            ),
        ]
        for argv, text in rows:
            with self.subTest(text=text):
                self.assert_one_error_line(argv, text)

    def test_a_number_written_another_way_is_told_what_to_drop(self):
        for value, hint in (
            ("9,500.00", "It has a comma. Write it without one, such as 9500.00"),
            ("$9500", "It has a dollar sign. Write the number alone, such as 9500.00"),
            ("15%", "It has a percent sign. Write the number alone, such as 9500.00"),
            ("", "It is empty. Write a plain number, such as 9500.00"),
            ("9.500,00", "It has a comma. Write it without one, such as 9500.00"),
            ("about 9500", "Use only the digits 0 to 9 and one point, such as 9500.00"),
        ):
            with self.subTest(value=value):
                self.assert_one_error_line(
                    base_flags(a_ndi=value), "--a-ndi is not a decimal number. " + hint)
        self.assert_one_error_line(
            base_flags(a_time_percent="15%"),
            "--a-time-percent is not a decimal number. It has a percent sign. Write the number "
            "alone, such as 15")

    def test_a_flag_given_twice_is_refused(self):
        # Only --a-time-percent may repeat, once per child. Every other flag used to keep the last
        # value and print a report on it.
        for flag, value in (("--a-ndi", "950"), ("--b-ndi", "2000.00"), ("--children", "1"),
                            ("--minimum-wage-hourly", "21.00")):
            with self.subTest(flag=flag):
                self.assert_one_error_line(
                    base_flags() + [flag, value],
                    flag + " was given more than once. Give it once, with the value you mean")
        arrangement = ["--same-time-sharing-arrangement", "yes"]
        self.assert_one_error_line(
            base_flags() + arrangement + arrangement,
            arrangement[0] + " was given more than once. Give it once, with the value you mean")
        # The first repeated flag, in the order --help lists them, is the one named.
        self.assert_one_error_line(
            base_flags(children=["2", "2"], b_ndi=["1", "2"]),
            "--b-ndi was given more than once. Give it once, with the value you mean")

    def test_a_refusal_that_argv_cannot_reach_names_the_flag_too(self):
        with self.assertRaises(InputError) as not_string:
            compute(6000, "2000.00", "35", 2, "21.00")
        self.assert_one_error_line(
            base_flags(), "--a-ndi must be a decimal string. Pass it as text, such as '9500.00'",
            not_string.exception)

    def test_an_ordinary_word_that_matches_a_parameter_name_is_not_rewritten(self):
        self.assert_one_error_line(
            base_flags(),
            "--a-ndi must be at most the amount for all the children combined",
            InputError("{a_ndi} must be at most the amount for all the children combined", "a_ndi"),
        )

    def test_the_python_text_names_the_parameters_and_never_the_value(self):
        with self.assertRaises(ValueError) as caught:
            compute("6000.00", "2000.00", ["30", "40"], 2, "21.00", same_time_sharing_arrangement="yes")
        error = caught.exception
        self.assertEqual(
            str(error),
            "a_time_percent gives different percentages per child, and "
            "same_time_sharing_arrangement is yes: the two inputs contradict each other",
        )
        self.assertEqual(error.names, ("a_time_percent", "same_time_sharing_arrangement"))

    def test_any_other_error_is_reported_as_a_fault_in_the_toolkit(self):
        # A plain ValueError is not a refusal, so it must not read as the person's mistake, and
        # its text, which could hold a figure, must not be printed.
        code, out, err = run_main(base_flags(), ValueError("a_ndi 6000.00 went wrong"))
        self.assertEqual((code, out), (2, ""))
        self.assertTrue(err.startswith(PREFIX + "internal error (ValueError at "), err)
        self.assertIn("no report was printed", err)
        self.assertNotIn("6000", err)
        self.assertEqual(err.count("\n"), 1)

    def test_an_unknown_flag_is_named_and_the_nearest_flag_offered(self):
        for typed, named, meant in (
            (["--a-nid", "4321.09"], "--a-nid", "--a-ndi"),
            (["--childcare-montly=4321.09"], "--childcare-montly", "--childcare-monthly"),
        ):
            with self.subTest(typed=typed):
                code, out, err = run_main(base_flags()[2:] + typed)
                self.assertEqual((code, out), (2, ""))
                self.assertIn(
                    "error: %s is not a flag of this command. Did you mean %s? Run with --help" % (named, meant), err)
                self.assertNotIn("4321", err)

    def test_an_unknown_flag_like_no_other_offers_nothing(self):
        code, out, err = run_main(base_flags() + ["--zzz", "4321.09"])
        self.assertEqual((code, out), (2, ""))
        self.assertIn("error: --zzz is not a flag of this command" + POINTER, err)

    def test_a_yes_or_no_that_is_neither_is_not_repeated(self):
        for value in ("9500.00", "maybe", ""):
            with self.subTest(value=value):
                code, out, err = run_main(base_flags(same_time_sharing_arrangement=value))
                self.assertEqual((code, out), (2, ""))
                self.assertIn(
                    "error: --same-time-sharing-arrangement must be yes or no. Write yes if all the "
                    "children share one time-sharing arrangement, or no if they do not" + POINTER, err)
                self.assertEqual(err.count("\n"), 1)
                if value:
                    self.assertNotIn(value, err)

    def test_no_flag_repeats_the_value_it_refuses(self):
        for flag in sorted(cli_main._FLAG_FOR_NAME.values()):
            for given in ([flag, "x4321.09"], [flag + "=x4321.09"]):
                with self.subTest(given=given):
                    argv = base_flags()
                    if flag in argv:
                        at = argv.index(flag)
                        del argv[at:at + 2]
                    code, out, err = run_main(argv + given)
                    self.assertEqual((code, out), (2, ""))
                    self.assertIn("error: %s " % flag, err)
                    self.assertNotIn("4321", err)

    def test_an_amount_run_into_a_flag_is_not_repeated(self):
        for typed in ("--a-ndi4321.09", "--a-ndi-4321.09", "--4321.09", "--childcare monthly 4321.09",
                      "--a-ndi:4321.09=1", "--"):
            with self.subTest(typed=typed):
                code, out, err = run_main(base_flags() + [typed])
                self.assertEqual((code, out), (2, ""))
                self.assertIn("is not a flag of this command. Put a space between a flag and its value" + POINTER, err)
                self.assertNotIn("4321", err)

    def test_an_amount_split_by_a_space_is_refused_and_not_repeated(self):
        argv = base_flags()
        argv.insert(argv.index("--a-ndi") + 2, "543.21")
        code, out, err = run_main(argv)
        self.assertEqual((code, out), (2, ""))
        self.assertIn("A value was given that belongs to no flag", err)
        self.assertNotIn("543", err)


if __name__ == "__main__":
    unittest.main()
