# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Jose Miguel Hernandez
"""The timeline command: refusals, words never printed, JSON shape, determinism,
imports, escaping, the size cap and the mutation proof (docs/specs/order-timeline.md,
section 10). Each test is named with its row."""

import ast
import copy
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from family_law_toolkit.timeline import records
from tests.timeline_support import (
    FIXTURES, PREFIX, ROOT, SPEC, Workdir, columns, example, load, matter, notice, order_a, run,
    run_data, run_json, run_process, stay, stay_end, sweep_dates, term, term_end, texts, two_ends_stay,
    two_orders, vacatur,
)

USAGE_END = ". Run with --help to see what each flag means."
OTHER = "internal error; the timeline was not produced"
EFFECTS = (
    "no_order_recorded", "starts_later", "unresolved", "stayed", "vacated", "replaced", "ended",
    "restored", "started",
)
FIELD_ORDER = (
    "status", "stay_id", "vacatur_id", "replaced_by", "from", "last_day", "entered_on", "end_id",
    "end_entered_on", "earlier_end", "detail",
)


def changed(change, base=None):
    """(the good file, the same file with `change` made to it)."""
    base = two_orders() if base is None else base
    bad = copy.deepcopy(base)
    change(bad)
    return base, bad


def add(kind, record):
    return lambda data: data[kind].append(record)


def put(path, value):
    def change(data):
        for key in path[:-1]:
            data = data[key]
        data[path[-1]] = value

    return change


def drop(path):
    def change(data):
        for key in path[:-1]:
            data = data[key]
        del data[path[-1]]

    return change


def misspell(path, key, typed):
    """The key at `path` typed as `typed`, its value kept."""

    def change(data):
        for step in path:
            data = data[step]
        data[typed] = data.pop(key)

    return change


def a_stay(**changes):
    return dict(stay("S-9", "A", ["A-1"], "2026-04-02", "2026-04-10"), **changes)


def a_vacatur(**changes):
    return dict(vacatur("V-9", "B", "all", "2026-04-02", "2026-04-10"), **changes)


def an_end(**changes):
    return dict(term_end("E-9", "A", ["A-1"], "2026-04-02", "2026-04-10"), **changes)


def with_stay(data):
    data["stays"].append(a_stay())
    return data


def no_date(record, name):
    return "%s has no %s; the tool does not fill in a date" % (record, name)


def condition(record):
    return "NOT SUPPORTED: %s gives a condition, not a date" % record


def unknown(name, record):
    return 'NOT SUPPORTED: field "%s" in %s is not modelled by this tool' % (name, record)


# One case or more for each row of section 6 that is about a record:
# (name, (good file, bad file), message).
RECORD_CASES = (
    ("last day on an order", changed(put(("orders", 0, "last_day"), None)),
     "NOT SUPPORTED: order A has a last day; a last day goes on a term"),
    ("unknown key on a notice", changed(add("notices", dict(notice("N-9", "A", "2026-02-01", None), delivery="x"))),
     unknown("delivery", "notice N-9")),
    ("unknown key on a term", changed(put(("orders", 0, "terms", 0, "until"), "x")), unknown("until", "term A-1")),
    ("unknown key at the top", changed(put(("extra",), [])), unknown("extra", "the file")),
    ("a misspelt order id key", changed(misspell(("orders", 0), "order_id", "id")), unknown("id", "an order")),
    ("a misspelt term id key", changed(misspell(("orders", 0, "terms", 0), "term_id", "id")),
     unknown("id", "a term")),
    ("unknown key in restores",
     changed(add("vacaturs", a_vacatur(restores={"term_ids": ["A-2"], "on": "2026-04-10", "who": 1}))),
     unknown("who", "vacatur V-9")),
    ("a condition as a last day", changed(add("stays", a_stay(last_day="until further order"))),
     condition("stay S-9")),
    ("a day that is not in the calendar", changed(put(("orders", 0, "entered_on"), "2026-02-30")),
     condition("order A")),
    ("an object as a date", changed(add("ends", an_end(last_day={"event": "x"}))), condition("later end E-9")),
    ("no effective_from", changed(drop(("orders", 0, "effective_from"))), no_date("order A", "effective_from")),
    ("no entered_on on an order", changed(drop(("orders", 0, "entered_on"))), no_date("order A", "entered_on")),
    ("no starts_on", changed(add("stays", a_stay(starts_on=None))), no_date("stay S-9", "starts_on")),
    ("no vacated_from", changed(add("vacaturs", a_vacatur(vacated_from=None))),
     no_date("vacatur V-9", "vacated_from")),
    ("no notice_on", changed(add("notices", notice("N-9", "A", None, None))), no_date("notice N-9", "notice_on")),
    ("no last_day on a later end", changed(add("ends", an_end(last_day=None))),
     no_date("later end E-9", "last_day")),
    ("no on in restores", changed(add("vacaturs", a_vacatur(restores={"term_ids": ["A-2"]}))),
     no_date("vacatur V-9", "on")),
    ("an order that is not in the file", changed(add("stays", a_stay(order_id="Z"))),
     "stay S-9 names Z, which is not in the file"),
    ("a term that is not in the file", changed(add("stays", a_stay(term_ids=["A-7"]))),
     "stay S-9 names A-7, which is not in the file"),
    ("a replaced term that is not in the file", changed(put(("orders", 1, "terms", 0, "replaces"), ["A-7"])),
     "term B-1 names A-7, which is not in the file"),
    ("a stay that is not in the file", changed(add("ends", stay_end("E-9", "S-7", "2026-04-02", "2026-04-10"))),
     "later end E-9 names S-7, which is not in the file"),
    ("an id used twice", changed(add("stays", a_stay()), with_stay(two_orders())), "S-9 is used twice"),
    ("a term that replaces its own order", changed(put(("orders", 0, "terms", 0, "replaces"), ["A-2"])),
     "term A-1 replaces A-2, a term of its own order"),
    ("restores a term nothing vacated replaces",
     changed(add("vacaturs", a_vacatur(restores={"term_ids": ["A-1"], "on": "2026-04-10"}))),
     "vacatur V-9 restores A-1, which no term it vacates replaces"),
    ("restores before vacated_from",
     changed(add("vacaturs", a_vacatur(restores={"term_ids": ["A-2"], "on": "2026-04-09"}))),
     "vacatur V-9 restores a term before vacated_from"),
    ("a later end that names both", changed(add("ends", an_end(stay_id="S-9")), with_stay(two_orders())),
     "later end E-9 names both terms and a stay, or neither"),
    ("a later end that names neither",
     changed(add("ends", {"end_id": "E-9", "entered_on": "2026-04-02", "last_day": "2026-04-10"})),
     "later end E-9 names both terms and a stay, or neither"),
    ("a later end for all", changed(add("ends", an_end(term_ids="all"))),
     'later end E-9 uses "all" for a later end; list each term id'),
    ("a later end after a stated last day",
     changed(add("ends", an_end(last_day="2026-07-01")), two_orders(a1={"last_day": "2026-06-30"})),
     "later end E-9 ends A-1 after its stated last day"),
    ("a later end before the start", changed(add("ends", an_end(last_day="2026-01-31"))),
     "later end E-9 ends A-1 before it starts"),
    ("a term that ends before it starts", changed(put(("orders", 0, "terms", 0, "last_day"), "2026-01-31")),
     "term A-1 ends before it starts"),
    ("a stay that ends before it starts", changed(add("stays", a_stay(last_day="2026-04-09"))),
     "stay S-9 ends before it starts"),
    ("a list left out", changed(drop(("ends",))), OTHER),
    ("a label that is not text", changed(put(("orders", 0, "label"), 7)), OTHER),
    ("a term of another order", changed(add("stays", a_stay(term_ids=["B-1"]))), OTHER),
)


def usage_cases(path):
    ask = ["--orders", path, "--as-of", "2026-04-20"]
    return (
        ["--as-of", "2026-04-20"], ["--orders", path], ask + ["--nope"], ask + ["--format", "yaml"],
        ask + ["--orders", path], ["--ord", path, "--as-of", "2026-04-20"],
    )


class CommandTestCase(unittest.TestCase):
    def setUp(self):
        self.work = Workdir()
        self.addCleanup(self.work.cleanup)

    def assert_refused(self, argv, message):
        """Exit 2, one line on standard error; in JSON one object, in text nothing."""
        self.assertEqual(run(*argv), (2, "", PREFIX + message + "\n"), argv)
        code, out, err = run(*argv, "--format", "json")
        self.assertEqual((code, err), (2, PREFIX + message + "\n"), argv)
        self.assertEqual(out, json.dumps({"status": "refused", "reason": message}, ensure_ascii=False) + "\n")

    def assert_printed(self, path):
        code, out, err = run("--orders", path, "--as-of", "2026-04-20")
        self.assertEqual((code, err), (0, ""))
        self.assertIn("\nOrder A, term A-1: ", out)
        self.assertIn("\n  Effect   | ", out)

    def messages_from_the_file(self):
        """(message, argv) for the section 6 rows about the file and the flags."""
        folder = self.work.path
        good = self.work.write(two_orders(), "good.json")
        missing = os.path.join(folder, "none.json")
        big = self.work.write(b" " * 200001, "big.json")
        bom = self.work.write(b"\xef\xbb\xbf" + json.dumps(two_orders()).encode(), "bom.json")
        latin = self.work.write(b'{"orders": "\xe9"}', "latin.json")
        prose = self.work.write(b"not json", "prose.json")
        nan = self.work.write(b'{"orders": NaN}', "nan.json")
        twice = json.dumps(two_orders()).replace('"term_id": "A-1",', '"term_id": "A-1", "term_id": "A-1",')
        twice_top = json.dumps(two_orders()).replace('"ends": []', '"ends": [], "ends": []')
        cases = []
        for path, reason in (
            (missing, "no such file. Check the spelling; a path is read from the folder the command runs in."),
            (folder, "it is a folder. Name one text file inside it."),
            (os.devnull, "it is not a regular file. Save its text to a file first."),
        ):
            cases.append(("cannot read --orders %s: %s" % (path, reason), path))
        cases += [
            ("--orders %s is larger than 200,000 bytes" % big, big),
            ("--orders %s starts with a byte-order mark; remove it and run again" % bom, bom),
            ("--orders %s cannot be read as JSON in UTF-8" % latin, latin),
            ("--orders %s cannot be read as JSON in UTF-8" % prose, prose),
            ("--orders %s cannot be read as JSON in UTF-8" % nan, nan),
        ]
        for name, text, record in (("twice.json", twice, "term A-1"), ("top.json", twice_top, "the file")):
            path = self.work.write(text.encode(), name)
            cases.append(("--orders %s repeats a key in %s" % (path, record), path))
        found = [(message, ["--orders", path, "--as-of", "2026-04-20"]) for message, path in cases]
        found.append(("--as-of is not a calendar date, YYYY-MM-DD", ["--orders", good, "--as-of", "2026-02-30"]))
        found.append(("--as-of is not a calendar date, YYYY-MM-DD", ["--orders", good, "--as-of", "20260420"]))
        return found


class CommandTests(CommandTestCase):
    def test_t14_every_record_refusal(self):
        for name, (_, bad), message in RECORD_CASES:
            with self.subTest(name):
                self.assert_refused(["--orders", self.work.write(bad), "--as-of", "2026-04-20"], message)

    def test_t14_every_file_and_date_refusal(self):
        for message, argv in self.messages_from_the_file():
            with self.subTest(message):
                self.assert_refused(argv, message)

    @unittest.skipIf(os.name != "posix" or os.geteuid() == 0, "not run: needs a file this user cannot read")
    def test_t14_a_file_without_read_permission(self):
        path = self.work.write(two_orders())
        os.chmod(path, 0)
        self.assert_refused(
            ["--orders", path, "--as-of", "2026-04-20"],
            "cannot read --orders %s: permission denied. Allow your account to read it, or use a copy "
            "you can open." % path,
        )

    def test_t14_usage_errors(self):
        path = self.work.write(two_orders())
        for argv in usage_cases(path):
            with self.subTest(argv[-2:]):
                code, out, err = run(*argv)
                self.assertEqual((code, out, err.count("\n")), (2, "", 1))
                self.assertTrue(err.startswith(PREFIX), err)
                self.assertTrue(err.endswith(USAGE_END + "\n"), err)
        code, out, _ = run("--format=json", "--nope")
        self.assertEqual((code, json.loads(out)["status"]), (2, "refused"))

    def test_t14_the_real_command_refuses_with_one_line(self):
        data = two_orders()
        data["stays"].append(a_stay(last_day="until further order"))
        done = run_process("--orders", self.work.write(data), "--as-of", "2026-04-20")
        self.assertEqual((done.returncode, done.stdout), (2, b""))
        self.assertEqual(done.stderr, (PREFIX + condition("stay S-9") + "\n").encode())

    def test_t15_the_same_file_without_the_bad_record_prints(self):
        for name, (good, _), _ in RECORD_CASES:
            with self.subTest(name):
                self.assert_printed(self.work.write(good))


def listed_words():
    """The section 9.1 list, read from the spec."""
    text = SPEC.read_text(encoding="utf-8").split("### 9.1 Words")[1].split("### 9.2")[0]
    paragraph = [p for p in text.strip().split("\n\n") if p.startswith("violated, ")][0]
    return [word.strip() for word in " ".join(paragraph.split()).rstrip(".").split(",")]


def words_in(text):
    flat = " ".join(text.split())
    return [w for w in listed_words() if re.search(r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % w, flat, re.I)]


class NeverPrintTests(CommandTestCase):
    def test_t16_no_listed_word_in_any_generated_line(self):
        self.assertGreater(len(listed_words()), 40)
        generated = []
        for name, data in FIXTURES.items():
            self.assertEqual(words_in(json.dumps(data)), [], name)  # so a hit is the tool's
            loaded = load(data)
            path = self.work.write(data)
            for as_of in sweep_dates(data):
                for left, right in columns(loaded, as_of).values():
                    generated += texts(left) + texts(right)
                for extra in ((), ("--format", "json")):
                    code, out, err = run("--orders", path, "--as-of", as_of, *extra)
                    self.assertEqual((code, err), (0, ""), (name, as_of))
                    generated.append(out)
        # Messages are checked without the temporary path, which is not the tool's text.
        for _, (_, bad), _ in RECORD_CASES:
            generated += run("--orders", self.work.write(bad), "--as-of", "2026-04-20")[2:]
        for message, argv in self.messages_from_the_file():
            generated.append(run(*argv)[2].replace(self.work.path, "FILE"))
        for argv in usage_cases("orders.json"):
            generated.append(run(*argv)[2])
        generated.append(run("--help")[1])
        for text in generated:
            self.assertEqual(words_in(text), [], text)

    def test_t16_the_check_sees_a_planted_word(self):
        out = run_data(example(), "2026-04-20")[1]
        self.assertEqual(words_in(out + "\nThis term is in\nforce."), ["in force"])
        self.assertEqual(words_in(out + " violated"), ["violated"])


class JsonTests(CommandTestCase):
    def check_effect(self, effect):
        self.assertIn(effect["status"], EFFECTS)
        self.assertEqual(list(effect), [key for key in FIELD_ORDER if key in effect])
        needs = {
            "starts_later": {"from"}, "unresolved": {"detail"}, "stayed": {"stay_id", "from", "last_day", "entered_on"},
            "vacated": {"vacatur_id", "from", "entered_on"}, "replaced": {"replaced_by", "from"},
            "ended": {"last_day"}, "restored": {"vacatur_id", "from"}, "started": {"from"},
        }
        self.assertLessEqual(needs.get(effect["status"], set()), set(effect))

    def test_t17_shape_key_order_and_closed_statuses(self):
        seen = set()
        for name, data in FIXTURES.items():
            for as_of in sweep_dates(data):
                found = run_json(data, as_of)
                self.assertEqual(list(found), ["label", "as_of", "counts", "rows"])
                self.assertEqual(list(found["counts"]), ["orders", "notices", "stays", "vacaturs", "ends"])
                for row in found["rows"]:
                    self.assertEqual(list(row), ["order_id", "term_id", "on_or_before", "all_entries"])
                    for column in (row["on_or_before"], row["all_entries"]):
                        self.assertEqual(list(column), ["effect", "notice"])
                        self.check_effect(column["effect"])
                        seen.add(column["effect"]["status"])
                        status = column["notice"]["status"]
                        self.assertIn(status, ("notice_recorded", "no_notice_entry"))
                        for entry in column["notice"].get("entries", []):
                            self.assertEqual(list(entry), ["notice_id", "notice_on", "entered_on"])
                self.assertNotIn("effective_from", json.dumps(found), name)
        self.assertEqual(seen, set(EFFECTS))

    def test_t17_several_statuses_in_the_fields_and_detail(self):
        effect = run_json(FIXTURES["several statuses"], "2026-04-20")["rows"][0]["all_entries"]["effect"]
        self.assertEqual(effect, {
            "status": "stayed", "stay_id": "S-1", "from": "2026-04-10", "last_day": None,
            "entered_on": "2026-04-03", "earlier_end": None,
            "detail": [
                "stayed by S-2, from 2026-04-12 (entered 2026-04-02); no last day in this column",
                "vacated by V-1, from 2026-04-05 (entered 2026-04-05)",
            ],
        })
        effect = run_json(FIXTURES["two replacers"], "2026-05-02")["rows"][1]["all_entries"]["effect"]
        self.assertEqual(effect, {
            "status": "replaced", "replaced_by": ["B-1", "C-1"], "from": "2026-04-01", "earlier_end": None,
            "detail": ["replaced by C-1 from 2026-05-01"],
        })

    def test_t18_two_runs_give_the_same_bytes(self):
        path = self.work.write(FIXTURES["two ends on a replacing term"])
        for extra in ((), ("--format", "json")):
            argv = ("--orders", path, "--as-of", "2026-05-21", *extra)
            first, second = run_process(*argv), run_process(*argv)
            self.assertEqual((first.returncode, first.stderr), (0, b""))
            self.assertEqual(first.stdout, second.stdout)

    def test_t18_no_date_that_was_not_typed(self):
        date = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
        for name, data in FIXTURES.items():
            typed = set(date.findall(json.dumps(data)))
            path = self.work.write(data)
            for as_of in sweep_dates(data):
                for extra in ((), ("--format", "json")):
                    out = run("--orders", path, "--as-of", as_of, *extra)[1]
                    self.assertLessEqual(set(date.findall(out)), typed | {as_of}, (name, as_of))


class SourceAndLimitTests(CommandTestCase):
    def test_t19_standard_library_only_and_no_network_module(self):
        allowed = {
            "argparse", "dataclasses", "datetime", "errno", "json", "os", "re", "stat", "sys",
            "textwrap", "typing", "family_law_toolkit",
        }
        files = sorted((ROOT / "family_law_toolkit" / "timeline").glob("*.py"))
        self.assertEqual(len(files), 5)
        for path in files:
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom):
                    names = [node.module or ""]
                else:
                    continue
                for name in names:
                    self.assertIn(name.split(".")[0], allowed, path.name)

    def test_t20_labels_and_ids_are_escaped(self):
        data = two_orders(a1={"label": 'one\ntwo \x1b "q" <x> \u2028 end'})
        data["orders"][1]["order_id"] = "B\nC"
        code, out, _ = run_data(data, "2026-04-20")
        self.assertEqual(code, 0)
        self.assertIn(
            "Order A, term A-1: one<U+000A>two <U+001B> <U+0022>q<U+0022> <U+003C>x> <U+2028> end\n", out
        )
        self.assertIn("\nOrder B<U+000A>C, term B-1: ", out)
        for raw in ("\x1b", "\u2028"):
            self.assertNotIn(raw, out)
        bad = two_orders()
        bad["orders"][0]["a\nb\ud800"] = 1
        code, out, err = run_data(bad, "2026-04-20")
        self.assertEqual(err, PREFIX + unknown("a<U+000A>b<U+D800>", "order A") + "\n")

    def test_t20_a_wrapped_label_indents_its_further_lines(self):
        # Sixteen words fill the first line, so the wrap falls just before "Effect".
        words = ("word " * 16).rstrip()
        code, out, _ = run_data(two_orders(a1={"label": words + " Effect   | invented"}), "2026-04-20")
        self.assertEqual(code, 0)
        self.assertEqual(
            out.split("\n\n")[1].split("\n")[:2], ["Order A, term A-1: " + words, "    Effect   | invented"]
        )

    def test_t20_a_listed_word_in_a_label_prints_as_typed(self):
        plain = run_data(two_orders(), "2026-04-20")[1]
        code, out, _ = run_data(two_orders(a1={"label": "violated"}), "2026-04-20")
        self.assertEqual(code, 0)
        self.assertEqual([line for line in out.split("\n") if words_in(line)], ["Order A, term A-1: violated"])
        self.assertEqual(out.count("\n"), plain.count("\n"))

    def test_t21_size_cap(self):
        body = json.dumps(two_orders()).encode("utf-8")
        for size, status in ((200000, 0), (200001, 2)):
            path = self.work.write(body + b" " * (size - len(body)))
            self.assertEqual(os.path.getsize(path), size)
            self.assertEqual(run("--orders", path, "--as-of", "2026-04-20")[0], status, size)

    def test_help(self):
        done = run_process("--help")
        self.assertEqual((done.returncode, done.stderr), (0, b""))
        help_text = done.stdout.decode("utf-8")
        for line in (SPEC.read_text(encoding="utf-8").split("```text\n")[1].split("```")[0]).splitlines():
            self.assertIn("\n" + line + "\n", help_text)
        self.assertEqual(run("-h"), (0, help_text, ""))


class ReadmeTests(unittest.TestCase):
    def test_readme_example_is_what_the_command_prints(self):
        command = (
            "    python3 -m family_law_toolkit.timeline --orders docs/examples/orders.json --as-of 2026-04-20"
        )
        done = run_process("--orders", "docs/examples/orders.json", "--as-of", "2026-04-20")
        self.assertEqual((done.returncode, done.stderr), (0, b""))
        printed = done.stdout.decode("utf-8")
        indented = "".join("    " + line if line.strip() else line for line in printed.splitlines(True))
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertEqual(readme.count(command + "\n"), 1)
        self.assertIn("\n" + indented, readme)


class MutationProofTests(unittest.TestCase):
    """T22: a copy of the tool with one check taken out must turn T8 or T14 red."""

    T8 = "tests.test_timeline_columns.ColumnTests.test_t08_guard_no_started_or_restored_while_covered_or_unresolved"
    T14 = "tests.test_timeline_cli.CommandTests.test_t14_every_record_refusal"

    def run_in_copy(self, test, file_name=None, old="", new=""):
        where = Path(tempfile.mkdtemp(prefix="timeline-mutant-"))
        self.addCleanup(shutil.rmtree, str(where), True)
        for folder in ("family_law_toolkit", "tests", "docs"):
            shutil.copytree(str(ROOT / folder), str(where / folder), ignore=shutil.ignore_patterns("__pycache__"))
        if file_name:
            path = where / "family_law_toolkit" / "timeline" / file_name
            source = path.read_text(encoding="utf-8")
            self.assertEqual(source.count(old), 1, old)  # the mutant must really be made
            path.write_text(source.replace(old, new), encoding="utf-8")
        return subprocess.run(
            [sys.executable, "-B", "-m", "unittest", test], cwd=str(where), env={"PATH": os.defpath},
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120,
        )

    def test_t22_the_copy_without_a_mutant_passes(self):
        for test in (self.T8, self.T14):
            done = self.run_in_copy(test)
            self.assertEqual(done.returncode, 0, done.stderr.decode())

    def test_t22_each_mutant_turns_its_test_red(self):
        mutants = (
            ("no stay check", self.T8, "status.py", "stayed[t].append((stay, until))", "pass"),
            ("no vacatur check", self.T8, "status.py", "vacated[t].append(vacatur)", "pass"),
            ("no guard before restored", self.T8, "status.py",
             'if any(effect.status in ("unresolved", "stayed", "vacated") for effect in found):', "if False:"),
            ("last day on an order let through", self.T14, "records.py",
             'if "last_day" in obj:', "if False:"),
            ("unknown keys let through", self.T14, "records.py", "if key not in allowed:", "if False:"),
            ("end after a stated last day let through", self.T14, "records.py",
             "if own is not None and last_day > own:", "if False:"),
        )
        for name, test, file_name, old, new in mutants:
            with self.subTest(name):
                done = self.run_in_copy(test, file_name, old, new)
                report = done.stderr.decode()
                self.assertEqual(done.returncode, 1, report)
                self.assertIn("AssertionError", report)


if __name__ == "__main__":
    unittest.main()
