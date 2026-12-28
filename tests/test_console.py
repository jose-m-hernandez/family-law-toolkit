# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Jose Miguel Hernandez
"""The rules every command shares: no traceback, no lost output that looks like success, and no
private value in an error or a debug line."""

import ast
import errno
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from family_law_toolkit import console
from family_law_toolkit.compare import __main__ as compare_main
from family_law_toolkit.support import __main__ as support_main
from tests.compare_support import FakeStream

ROOT = Path(__file__).resolve().parent.parent
SUPPORT = [
    sys.executable, "-m", "family_law_toolkit.support", "--a-ndi", "9500.00", "--b-ndi", "3500.00",
    "--a-time-percent", "15", "--children", "3", "--minimum-wage-hourly", "21.00",
]
COMPARE = [
    sys.executable, "-m", "family_law_toolkit.compare", "--old", "docs/examples/letter-a.txt",
    "--new", "docs/examples/letter-b.txt",
]


def run(command, **options):
    env = dict(os.environ)
    env.pop(console.DEBUG_VARIABLE, None)
    env.update(options.pop("env", {}))
    options.setdefault("stdout", subprocess.PIPE)
    return subprocess.run(command, cwd=str(ROOT), env=env, stdin=subprocess.DEVNULL,
                          stderr=subprocess.PIPE, timeout=60, **options)


class OutputTests(unittest.TestCase):
    """A report that could not be written is a failure, with one line saying why."""

    def assert_lost_output(self, done, reason):
        err = done.stderr.decode("utf-8")
        self.assertEqual(done.returncode, 2, err)
        self.assertNotIn("Traceback", err)
        self.assertEqual(err.count("\n"), 1, err)
        self.assertIn("error: cannot write output: " + reason, err)

    @unittest.skipUnless(os.path.exists("/dev/full"), "this system has no /dev/full")
    def test_a_full_disk(self):
        for command in (SUPPORT, SUPPORT[:3] + ["--help"], COMPARE):
            with self.subTest(command=command[2:4]), open("/dev/full", "wb") as full:
                self.assert_lost_output(run(command, stdout=full), "the disk is full")

    def test_a_reader_that_stopped_early(self):
        for command in (SUPPORT, COMPARE):
            with self.subTest(command=command[2]):
                read_end, write_end = os.pipe()
                os.close(read_end)
                try:
                    done = run(command, stdout=write_end)
                finally:
                    os.close(write_end)
                self.assert_lost_output(done, "the program reading it stopped early")

    def test_a_closed_standard_output(self):
        for command in (SUPPORT, COMPARE):
            with self.subTest(command=command[2]):
                done = run(["sh", "-c", 'exec "$0" "$@" >&-'] + command)
                self.assert_lost_output(done, "standard output is closed")

    def test_a_terminal_set_to_another_encoding_still_gets_the_report(self):
        for command, status in ((SUPPORT, 0), (COMPARE, 1)):
            with self.subTest(command=command[2]):
                plain = run(command)
                narrow = run(command, env={"PYTHONIOENCODING": "ascii"})
                self.assertEqual((narrow.returncode, narrow.stderr), (status, b""))
                self.assertEqual(narrow.stdout, plain.stdout)

    def test_a_text_only_stream_gets_the_text(self):
        with mock.patch.object(sys, "stdout", io.StringIO()) as out:
            console.write("stdout", "a — b\n")
        self.assertEqual(out.getvalue(), "a — b\n")


class FailureTests(unittest.TestCase):
    """What a person sees when a command stops."""

    SECRET = "4321.09"

    def fail_inside(self, main, target, name, argv, debug):
        out, err = FakeStream(), FakeStream()
        environ = {console.DEBUG_VARIABLE: "1" if debug else "0"}
        with mock.patch.object(sys, "stdout", out), mock.patch.object(sys, "stderr", err), \
                mock.patch.dict(os.environ, environ), \
                mock.patch.object(target, name, side_effect=RuntimeError("boom " + self.SECRET)):
            code = main(argv)
        self.assertEqual((code, out.value()), (2, b""))
        return err.value().decode("utf-8")

    def cases(self):
        yield support_main.main, support_main, "render_report", SUPPORT[3:]
        old, new = COMPARE[4], COMPARE[6]
        yield compare_main.main, compare_main.differences, "compare", [
            "--old", str(ROOT / old), "--new", str(ROOT / new)]

    def test_a_fault_in_the_toolkit_is_one_line_that_says_so(self):
        for main, target, name, argv in self.cases():
            with self.subTest(name=name):
                err = self.fail_inside(main, target, name, argv, debug=False)
                self.assertEqual(err.count("\n"), 1, err)
                self.assertIn("internal error (RuntimeError at family_law_toolkit/", err)
                self.assertIn("a fault in the toolkit, not in what you gave it", err)
                self.assertIn(console.DEBUG_VARIABLE + "=1", err)
                self.assertIn(console.ISSUES_URL, err)
                self.assertNotIn(self.SECRET, err)
                self.assertNotIn("boom", err)

    def test_debug_lines_say_where_and_never_what(self):
        for main, target, name, argv in self.cases():
            with self.subTest(name=name):
                err = self.fail_inside(main, target, name, argv, debug=True)
                lines = err.rstrip("\n").split("\n")
                self.assertTrue(all(line.startswith("debug: ") for line in lines[1:]), err)
                self.assertRegex(err, r"debug:   family_law_toolkit/\w+/__main__\.py:\d+ in _run")
                self.assertNotIn(self.SECRET, err)
                self.assertNotIn("boom", err)
                self.assertNotIn(str(ROOT), err)

    def test_a_refused_amount_is_never_repeated_even_with_debug_on(self):
        command = list(SUPPORT)
        command[4] = "4,321.09"
        done = run(command, env={console.DEBUG_VARIABLE: "1"})
        err = done.stderr.decode("utf-8")
        self.assertEqual((done.returncode, done.stdout), (2, b""))
        self.assertIn("--a-ndi is not a decimal number", err.split("\n")[0])
        self.assertIn("amounts.py", err)
        self.assertNotIn("321", err)

    def test_a_missing_file_shows_the_system_error_name_with_debug_on(self):
        command = COMPARE[:4] + ["nowhere/none.txt"] + COMPARE[5:]
        quiet = run(command).stderr.decode("utf-8")
        self.assertEqual(quiet.count("\n"), 1)
        loud = run(command, env={console.DEBUG_VARIABLE: "1"}).stderr.decode("utf-8")
        self.assertTrue(loud.startswith(quiet))
        self.assertIn("debug: FileNotFoundError (ENOENT)", loud)

    def test_ctrl_c_is_one_line_and_status_130(self):
        def stop(arguments):
            raise KeyboardInterrupt

        with mock.patch.object(sys, "stderr", FakeStream()) as err:
            code = console.run_command("tool", stop, [], "nothing was printed")
        self.assertEqual(code, 130)
        self.assertEqual(err.value(), b"tool: error: stopped from the keyboard; nothing was printed.\n")

    def test_standard_error_that_cannot_be_written_changes_nothing_else(self):
        def refuse(arguments):
            raise console.CommandError("no")

        with mock.patch.object(sys, "stderr", None):
            self.assertEqual(console.run_command("tool", refuse, [], "nothing"), 2)

    def test_debug_is_off_unless_set(self):
        for value, expected in ((None, False), ("", False), ("0", False), (" ", False), ("1", True), ("yes", True)):
            with self.subTest(value=value):
                environ = {} if value is None else {console.DEBUG_VARIABLE: value}
                self.assertEqual(console.debug_on(environ), expected)

    def test_a_path_outside_the_toolkit_is_shortened_to_its_name(self):
        with tempfile.TemporaryDirectory() as folder:
            source = os.path.join(folder, "helper.py")
            try:
                exec(compile("raise OSError(%d, 'x')" % errno.EIO, source, "exec"), {})
            except OSError as error:
                text = "\n".join(console.debug_lines(error))
        self.assertIn("debug:   helper.py:1", text)
        self.assertIn("OSError (EIO)", text)
        self.assertNotIn(folder, text)


class LayeringTests(unittest.TestCase):
    """docs/architecture.md's rule on who may import whom."""

    ALLOWED = {
        "__init__.py": set(),
        "console.py": {"family_law_toolkit"},
        "pages.py": set(),
        "compare/differences.py": set(),
        "compare/report.py": {"family_law_toolkit", "family_law_toolkit.compare.differences",
                              "family_law_toolkit.console", "family_law_toolkit.pages"},
        "compare/__main__.py": {"family_law_toolkit", "family_law_toolkit.compare"},
        "support/statute.py": set(),
        "support/amounts.py": set(),
        "support/guideline.py": {"family_law_toolkit.support.amounts", "family_law_toolkit.support.statute"},
        "support/additional.py": {"family_law_toolkit.support.amounts"},
        "support/report.py": {"family_law_toolkit", "family_law_toolkit.pages",
                              "family_law_toolkit.support.amounts", "family_law_toolkit.support.guideline",
                              "family_law_toolkit.support.statute"},
        "support/__main__.py": {"family_law_toolkit", "family_law_toolkit.support.additional",
                                "family_law_toolkit.support.amounts", "family_law_toolkit.support.guideline",
                                "family_law_toolkit.support.report"},
        "compare/__init__.py": set(),
        "support/__init__.py": set(),
        "timeline/__init__.py": set(),
        # It reuses compare's escaping and size cap, so that both tools print and read alike.
        "timeline/records.py": {"family_law_toolkit.compare.differences", "family_law_toolkit.compare.report",
                                "family_law_toolkit.console"},
        "timeline/status.py": {"family_law_toolkit.timeline.records"},
        "timeline/report.py": {"family_law_toolkit.timeline.records"},
        "timeline/__main__.py": {"family_law_toolkit", "family_law_toolkit.timeline"},
    }

    def test_each_module_imports_only_the_layers_below_it(self):
        package = ROOT / "family_law_toolkit"
        found = {}
        for path in package.rglob("*.py"):
            names = set()
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.ImportFrom) and node.module.startswith("family_law_toolkit"):
                    names.add(node.module)
                elif isinstance(node, ast.Import):
                    names |= {a.name for a in node.names if a.name.startswith("family_law_toolkit")}
            found[path.relative_to(package).as_posix()] = names
        self.assertEqual(found, self.ALLOWED)


if __name__ == "__main__":
    unittest.main()
