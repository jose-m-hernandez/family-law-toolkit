# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Jose Miguel Hernandez
"""What the two columns say (docs/specs/order-timeline.md, section 10). Each test
is named with its row."""

import json
import unittest

from tests.timeline_support import (
    FIXTURES, PREFIX, Workdir, chain, columns, day, example, load, loop, matter, notice, order, order_a,
    order_b, run, run_data, run_json, run_process, spec_blocks, stay, stay_end, statuses, sweep_dates,
    term, term_end, texts, two_ends_stay, two_ends_term, two_orders, two_replacers, vacatur,
)

NO_ORDER = "no order entry in this column"


def unsaid(older, as_of):
    return "; no entry in this column says what that does to %s on %s" % (older, as_of)


def started(start, as_of, tail=""):
    return "started %s; no entry in this column changes it on %s%s" % (start, as_of, tail)


class ColumnTests(unittest.TestCase):
    def at(self, name_or_data, as_of):
        data = FIXTURES[name_or_data] if isinstance(name_or_data, str) else name_or_data
        return columns(load(data), as_of)

    def both(self, found, term_id):
        left, right = found[term_id]
        return texts(left), texts(right)

    def assert_both(self, found, term_id, expected):
        self.assertEqual(self.both(found, term_id), (expected, expected))

    # -- the worked example ---------------------------------------------

    def test_t01_worked_example_text_byte_for_byte(self):
        blocks = [b for b in spec_blocks("text") if b.startswith("Order timeline as of")]
        self.assertEqual(len(blocks), 2)
        work = Workdir()
        self.addCleanup(work.cleanup)
        path = work.write(example())
        for as_of, expected in zip(("2026-04-20", "2026-06-20"), blocks):
            with self.subTest(as_of):
                done = run_process("--orders", path, "--as-of", as_of)
                self.assertEqual((done.returncode, done.stderr), (0, b""))
                self.assertEqual(done.stdout, expected.encode("utf-8"))

    def test_t01_worked_example_json_row(self):
        (block,) = spec_blocks("json")
        row = run_json(example(), "2026-04-20")["rows"][0]
        # Parsed and written again, so that key order is compared too.
        self.assertEqual(json.dumps(row), json.dumps(json.loads(block)))

    def test_t01_worked_example_json_of_query_two(self):
        found = run_json(example(), "2026-06-20")
        self.assertEqual(found["counts"], {"orders": 2, "notices": 2, "stays": 1, "vacaturs": 1, "ends": 0})
        reason = "replacing term B-1 is vacated by V-1 from 2026-06-09" + unsaid("A-2", "2026-06-20")
        self.assertEqual(
            found["rows"][1]["all_entries"]["effect"],
            {"status": "unresolved", "earlier_end": None, "detail": [reason]},
        )

    def test_t01_refusal_example_byte_for_byte(self):
        (expected,) = [b for b in spec_blocks("text") if b.startswith(PREFIX)]
        data = example()
        data["stays"].append(stay("S-2", "A", ["A-1"], "2026-05-05", "2026-05-05", "until further order"))
        self.assertEqual(run_data(data, "2026-04-20"), (2, "", expected))

    def test_t02_empty_file(self):
        code, out, err = run_data(matter(), "2026-04-20")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out, (
            "Order timeline as of 2026-04-20\nEducational; not legal advice.\n"
            "Records read: 0 orders, 0 notices, 0 stays, 0 vacaturs, 0 later ends. Refused: none.\n"
        ))
        found = run_json(matter(), "2026-04-20")
        self.assertEqual(found["rows"], [])
        self.assertEqual(set(found["counts"].values()), {0})

    def test_t03_before_every_entry_date(self):
        found = self.at("example", "2026-01-01")
        self.assertEqual(sorted(found), ["A-1", "A-2", "B-1"])
        for term_id, (left, right) in found.items():
            with self.subTest(term_id):
                self.assertEqual((statuses(left), texts(left)), (["no_order_recorded"], [NO_ORDER]))
                self.assertNotIn("no_order_recorded", statuses(right))

    def test_t04_after_every_entry_date(self):
        for name in ("example", "null notice", "restores", "stay with a later end"):
            with self.subTest(name):
                found = self.at(name, "2026-12-31")
                for term_id, (left, right) in found.items():
                    self.assertEqual(texts(left), texts(right), term_id)
                    typed_late = [n for n in right.notices if n.entered_on is not None]
                    self.assertEqual(left.notices, typed_late, term_id)
        left, right = self.at("null notice", "2026-12-31")["B-1"]
        self.assertNotEqual(left.notices, right.notices)

    # -- replacement ----------------------------------------------------

    def test_t05_replacement_of_one_term(self):
        found = self.at(two_orders(), "2026-04-01")
        self.assert_both(found, "A-2", ["replaced by B-1 from 2026-04-01"])
        self.assert_both(found, "A-1", [started("2026-02-01", "2026-04-01")])
        found = self.at(two_orders(), "2026-03-31")
        self.assert_both(found, "A-2", [started("2026-02-01", "2026-03-31")])

    def test_t06_every_term_replaced(self):
        found = self.at("every term replaced", "2026-04-20")
        self.assert_both(found, "A-1", ["replaced by B-1 from 2026-04-01"])
        self.assert_both(found, "A-2", ["replaced by B-2 from 2026-04-01"])

    # -- stays, vacaturs, last days --------------------------------------

    def test_t07_stay_that_starts_before_its_entry_date(self):
        left, right = self.at("example", "2026-04-20")["A-1"]
        self.assertEqual((statuses(left), statuses(right)), (["started"], ["stayed"]))

    def test_t08_guard_no_started_or_restored_while_covered_or_unresolved(self):
        covered = {"stayed": 0, "vacated": 0}
        for name, data in FIXTURES.items():
            loaded = load(data)
            of_order = {o["order_id"]: [t["term_id"] for t in o["terms"]] for o in data["orders"]}
            for as_of in sweep_dates(data):
                found = columns(loaded, as_of)
                for column in (0, 1):
                    def seen(entry):
                        return column == 1 or (entry["entered_on"] is not None and entry["entered_on"] <= as_of)

                    def named(entry):
                        ids = entry["term_ids"]
                        return of_order[entry["order_id"]] if ids == "all" else ids

                    # Worked from the file, not from the tool: what surely covers each term.
                    expected = []
                    for record in filter(seen, data["stays"]):
                        ends = [e["last_day"] for e in filter(seen, data["ends"])
                                if e.get("stay_id") == record["stay_id"]]
                        bounds = ends + ([record["last_day"]] if record["last_day"] else [])
                        if record["starts_on"] <= as_of and (not bounds or as_of <= min(bounds)):
                            expected += [(t, "stayed") for t in named(record)]
                    for record in filter(seen, data["vacaturs"]):
                        if record["vacated_from"] <= as_of:
                            expected += [(t, "vacated") for t in named(record)]
                    for term_id, wanted in expected:
                        covered[wanted] += 1
                        self.assertIn(wanted, statuses(found[term_id][column]), (name, as_of, column, term_id))
                    for term_id, cells in found.items():
                        here = set(statuses(cells[column]))
                        if here & {"stayed", "vacated", "unresolved"}:
                            self.assertFalse(here & {"started", "restored"}, (name, as_of, column, term_id))
        self.assertTrue(covered["stayed"] and covered["vacated"], covered)

    def test_t09_vacatur_from_its_day(self):
        data = example()
        self.assert_both(self.at(data, "2026-06-08"), "B-1", [started("2026-04-01", "2026-06-08")])
        found = self.at(data, "2026-06-09")
        self.assert_both(found, "B-1", ["vacated by V-1, from 2026-06-09 (entered 2026-06-09)"])

    def test_t09_vacatur_with_no_vacated_from_is_refused(self):
        data = example()
        del data["vacaturs"][0]["vacated_from"]
        message = "vacatur V-1 has no vacated_from; the tool does not fill in a date"
        self.assertEqual(run_data(data, "2026-06-20"), (2, "", PREFIX + message + "\n"))

    def test_t10_last_day_of_a_term(self):
        tail = "; last day 2026-03-15"
        for as_of in ("2026-03-14", "2026-03-15"):
            self.assert_both(self.at("last days", as_of), "A-1", [started("2026-02-01", as_of, tail)])
        self.assert_both(self.at("last days", "2026-03-16"), "A-1", ["ended; last day 2026-03-15"])

    def test_t10_last_day_of_a_stay(self):
        line = "stayed by S-1, from 2026-02-10 (entered 2026-02-05); last day 2026-02-20"
        for as_of in ("2026-02-19", "2026-02-20"):
            self.assert_both(self.at("last days", as_of), "A-2", [line])
        self.assert_both(self.at("last days", "2026-02-21"), "A-2", [started("2026-02-01", "2026-02-21")])

    # -- notices ---------------------------------------------------------

    def test_t11_notice_dated_or_entered_after_the_date(self):
        data = matter(orders=[order_a()], notices=[notice("N-1", "A", "2026-03-10", "2026-02-01")])
        for cell in self.at(data, "2026-03-09")["A-1"]:
            self.assertEqual(cell.notices, [])
        left, right = self.at("example", "2026-04-20")["B-1"]
        self.assertEqual((left.notices, [n.notice_id for n in right.notices]), ([], ["N-B"]))

    def test_t12_two_notices_in_date_order_with_the_first_marked(self):
        code, out, _ = run_data(FIXTURES["two notices"], "2026-03-05")
        self.assertEqual(code, 0)
        block = out.split("\n\n")[1].split("\n")
        notice_at = [i for i, line in enumerate(block) if line.startswith("  Notice")][0]
        self.assertEqual([line.split("|")[1].strip() for line in block[notice_at:]], [
            "notice 2026-02-02 (entered 2026-02-03);", "earliest date typed",
            "notice 2026-03-01 (entered 2026-03-02)",
        ])
        _, right = self.at("two notices", "2026-03-05")["A-2"]
        self.assertEqual([n.notice_id for n in right.notices], ["N-1", "N-2", "N-3"])

    def test_t12_same_date_marks_the_first_in_the_file(self):
        data = matter(orders=[order_a()], notices=[
            notice("N-9", "A", "2026-03-01", "2026-03-04"), notice("N-1", "A", "2026-03-01", "2026-03-02"),
        ])
        code, out, _ = run_data(data, "2026-03-05")
        flat = " ".join(line.split("|")[1].strip() for line in out.split("\n") if line.count("|") == 2)
        self.assertEqual(code, 0)
        self.assertIn("(entered 2026-03-04); earliest date typed notice 2026-03-01 (entered 2026-03-02)", flat)

    # -- a vacated or troubled replacing term ----------------------------

    def test_t13_vacated_replacing_term_then_restores(self):
        reason = "UNRESOLVED: replacing term B-1 is vacated by V-1 from 2026-06-09"
        for as_of in ("2026-06-09", "2026-06-20"):
            self.assert_both(self.at("restores", as_of), "A-2", [reason + unsaid("A-2", as_of)])
        for as_of in ("2026-06-21", "2026-07-30"):
            self.assert_both(self.at("restores", as_of), "A-2", ["restored from 2026-06-21 by V-1"])

    def test_t13_restores_is_listed_behind_replaced_and_ended(self):
        restored = "also restored from 2026-06-21 by V-1"
        self.assert_both(
            self.at("restored but replaced again", "2026-06-21"), "A-1",
            ["replaced by C-1 from 2026-05-01", restored],
        )
        self.assert_both(
            self.at("restored but ended", "2026-06-21"), "A-1",
            ["ended; last day 2026-05-31", restored + "; last day 2026-05-31"],
        )
        effect = run_json(FIXTURES["restored but replaced again"], "2026-06-21")["rows"][0]["all_entries"]["effect"]
        self.assertEqual(effect, {
            "status": "replaced", "replaced_by": ["C-1"], "from": "2026-05-01", "earlier_end": None,
            "detail": ["restored from 2026-06-21 by V-1"],
        })

    def test_t13_restores_is_listed_behind_starts_later(self):
        self.assert_both(
            self.at("restored but starts later", "2026-06-21"), "A-1",
            ["starts later, on 2026-07-01", "also restored from 2026-06-21 by V-1"],
        )

    def test_t13_restores_is_listed_behind_no_order_entry(self):
        left, _ = self.at("restored before its order", "2026-06-21")["A-1"]
        self.assertEqual(texts(left), [NO_ORDER, "also restored from 2026-06-21 by V-1"])

    def test_t13_no_restored_line_beside_stayed_vacated_or_unresolved(self):
        # The guard before `restored` in status._effects: each status alone holds the line back.
        cases = (
            ("restored but stayed",
             "stayed by S-1, from 2026-06-01 (entered 2026-06-01); no last day in this column"),
            ("restored but vacated", "vacated by V-2, from 2026-06-10 (entered 2026-06-10)"),
            ("restored with two last days", "UNRESOLVED: two last days typed (E-1, E-2)"),
        )
        for name, line in cases:
            with self.subTest(name):
                self.assert_both(self.at(name, "2026-06-21"), "A-1", [line])

    def test_t13_stayed_replacing_term(self):
        data = FIXTURES["stayed replacing term"]
        self.assert_both(self.at(data, "2026-03-31"), "A-2", [started("2026-02-01", "2026-03-31")])
        line = "UNRESOLVED: replacing term B-1 is stayed by S-1 from 2026-03-15" + unsaid("A-2", "2026-04-01")
        self.assert_both(self.at(data, "2026-04-01"), "A-2", [line])

    def test_t13_unresolved_spreads_along_a_chain_and_a_loop_ends(self):
        found = self.at(chain(), "2026-06-20")
        self.assert_both(found, "B-1", [
            "UNRESOLVED: replacing term C-1 is vacated by V-1 from 2026-06-09" + unsaid("B-1", "2026-06-20")
        ])
        self.assert_both(found, "A-2", ["UNRESOLVED: replacing term B-1 is unresolved on 2026-06-20"])
        found = self.at(loop(), "2026-04-20")
        self.assert_both(found, "A-2", ["replaced by B-1 from 2026-04-01"])
        self.assert_both(found, "B-1", ["replaced by A-2 from 2026-02-01"])

    def test_t13_several_reasons_each_on_its_own_line(self):
        first = "replacing term B-1 is vacated by V-1 from 2026-06-09" + unsaid("A-2", "2026-06-20")
        second = "replacing term C-1 is vacated by V-2 from 2026-06-10" + unsaid("A-2", "2026-06-20")
        found = self.at("several reasons", "2026-06-20")
        self.assert_both(found, "A-2", ["UNRESOLVED: " + first, "also UNRESOLVED: " + second])
        effect = run_json(FIXTURES["several reasons"], "2026-06-20")["rows"][1]["all_entries"]["effect"]
        self.assertEqual(effect, {"status": "unresolved", "earlier_end": None, "detail": [first, second]})

    def test_t13_reasons_follow_the_order_of_the_table_and_stay_before_vacatur(self):
        data = two_orders(
            stays=[stay("S-1", "B", "all", "2026-04-02", "2026-04-10")],
            vacaturs=[vacatur("V-1", "B", "all", "2026-04-03", "2026-04-05")],
            b1={"last_day": "2026-04-30"},
        )
        _, right = self.at(data, "2026-04-20")["A-2"]
        self.assertEqual(
            [r.split(" from ")[0] for r in right.reasons()],
            ["replacing term B-1 is stayed by S-1", "replacing term B-1 is vacated by V-1"],
        )
        data["stays"] = []
        _, right = self.at(data, "2026-05-01")["A-2"]
        self.assertEqual(
            [r[:33] for r in right.reasons()],
            ["replacing term B-1 ended, last da", "replacing term B-1 is vacated by "],
        )

    # -- later ends ------------------------------------------------------

    def test_t23_stay_end_entered_after_the_date(self):
        left, right = self.at("stay with a later end", "2026-05-01")["A-1"]
        head = "stayed by S-1, from 2026-04-10 (entered 2026-04-02)"
        self.assertEqual(texts(left), [head + "; no last day in this column"])
        self.assertEqual(texts(right), [head + "; last day 2026-07-01 (E-1, entered 2026-07-02)"])

    def test_t23_term_end_entered_after_the_date(self):
        left, right = self.at("term with a later end", "2026-05-01")["A-1"]
        self.assertEqual(texts(left), [started("2026-02-01", "2026-05-01")])
        self.assertEqual(texts(right), [
            started("2026-02-01", "2026-05-01", "; last day 2026-07-01 (E-1, entered 2026-07-02)")
        ])

    def test_t24_ending_one_term_changes_no_other(self):
        with_end = self.at("term with a later end", "2026-08-01")
        without = self.at(two_orders(), "2026-08-01")
        self.assertEqual(statuses(with_end["A-1"][1]), ["ended"])
        for term_id in ("A-2", "B-1"):
            self.assertEqual(self.both(with_end, term_id), self.both(without, term_id))

    def test_t24_last_day_on_an_order_is_refused(self):
        data = two_orders()
        data["orders"][0]["last_day"] = "2026-07-01"
        message = "NOT SUPPORTED: order A has a last day; a last day goes on a term"
        self.assertEqual(run_data(data, "2026-04-20"), (2, "", PREFIX + message + "\n"))

    def test_t25_all_is_refused_and_listed_ids_accepted(self):
        data = two_orders(ends=[term_end("E-1", "A", "all", "2026-07-02", "2026-07-01")])
        message = 'later end E-1 uses "all" for a later end; list each term id'
        self.assertEqual(run_data(data, "2026-08-01"), (2, "", PREFIX + message + "\n"))
        data["ends"][0]["term_ids"] = ["A-1", "A-2"]
        found = self.at(data, "2026-08-01")
        self.assertEqual(statuses(found["A-1"][1]), ["ended"])
        self.assertIn("ended", statuses(found["A-2"][1]))

    def test_t26_later_end_before_the_papers_last_day(self):
        name = "later end before the paper's"
        line = "ended; last day 2026-05-01 (E-1, entered 2026-02-03)"
        self.assertEqual(statuses(self.at(name, "2026-05-01")["A-1"][1]), ["started"])
        self.assert_both(self.at(name, "2026-05-02"), "A-1", [line])
        line = "stayed by S-1, from 2026-02-10 (entered 2026-02-02); last day 2026-03-01 (E-2, entered 2026-02-04)"
        self.assert_both(self.at(name, "2026-03-01"), "A-2", [line])
        self.assert_both(self.at(name, "2026-03-02"), "A-2", [started("2026-02-01", "2026-03-02")])

    def test_t27_later_end_after_the_papers_last_day_is_refused(self):
        term_data = two_orders(
            ends=[term_end("E-1", "A", ["A-1"], "2026-02-03", "2026-07-01")], a1={"last_day": "2026-06-30"}
        )
        stay_data = two_orders(
            stays=[stay("S-1", "A", ["A-2"], "2026-02-02", "2026-02-10", "2026-03-20")],
            ends=[stay_end("E-1", "S-1", "2026-02-04", "2026-03-21")],
        )
        for data, ident, same_day in ((term_data, "A-1", "2026-06-30"), (stay_data, "S-1", "2026-03-20")):
            with self.subTest(ident):
                message = "later end E-1 ends %s after its stated last day" % ident
                self.assertEqual(run_data(data, "2026-04-20"), (2, "", PREFIX + message + "\n"))
                data["ends"][0]["last_day"] = same_day
                self.assertEqual(run_data(data, "2026-04-20")[0], 0)

    def test_t28_two_ends_on_a_term(self):
        name = "two ends on a term"
        self.assert_both(self.at(name, "2026-05-10"), "A-1", [started("2026-02-01", "2026-05-10")])
        for as_of in ("2026-05-11", "2026-05-20"):
            self.assert_both(self.at(name, as_of), "A-1", ["UNRESOLVED: two last days typed (E-1, E-2)"])
        self.assert_both(
            self.at(name, "2026-05-21"), "A-1",
            ["ended; two last days typed, 2026-05-10 (E-1) and 2026-05-20 (E-2)"],
        )

    def test_t28_json_carries_the_earlier_end(self):
        rows = run_json(FIXTURES["two ends on a term"], "2026-05-21")["rows"]
        self.assertEqual(rows[0]["all_entries"]["effect"], {
            "status": "ended", "last_day": "2026-05-20", "end_id": "E-2", "end_entered_on": "2026-05-02",
            "earlier_end": {"last_day": "2026-05-10", "end_id": "E-1", "end_entered_on": "2026-05-01"},
        })
        self.assertIsNone(rows[1]["all_entries"]["effect"]["earlier_end"])

    def test_t28_two_ends_on_a_stay(self):
        head = "stayed by S-1, from 2026-04-10 (entered 2026-04-02)"
        name = "two ends on a stay"
        self.assert_both(self.at(name, "2026-05-10"), "A-1", [head + "; no last day in this column"])
        self.assert_both(self.at(name, "2026-05-11"), "A-1", ["UNRESOLVED: two last days typed (E-1, E-2)"])
        self.assert_both(self.at(name, "2026-05-21"), "A-1", [started("2026-02-01", "2026-05-21")])

    def test_t28_two_ends_on_a_replacing_term(self):
        name = "two ends on a replacing term"
        self.assert_both(self.at(name, "2026-05-10"), "A-2", ["replaced by B-1 from 2026-04-01"])
        self.assert_both(
            self.at(name, "2026-05-15"), "A-2",
            ["UNRESOLVED: replacing term B-1 is unresolved on 2026-05-15"],
        )
        self.assert_both(self.at(name, "2026-05-21"), "A-2", [
            "UNRESOLVED: replacing term B-1 ended, two last days typed, 2026-05-10 (E-1) and 2026-05-20 (E-2)"
            + unsaid("A-2", "2026-05-21")
        ])

    def test_t28_same_day_counts_once_and_three_days_stop_the_run(self):
        data = two_ends_term()
        data["ends"] = [
            term_end("E-9", "A", ["A-1"], "2026-05-03", "2026-05-10"),
            term_end("E-1", "A", ["A-1"], "2026-05-01", "2026-05-10"),
        ]
        _, right = self.at(data, "2026-05-11")["A-1"]
        self.assertEqual(texts(right), ["ended; last day 2026-05-10 (E-1, entered 2026-05-01)"])
        data = two_ends_stay()
        data["ends"].append(stay_end("E-3", "S-1", "2026-05-03", "2026-05-25"))
        message = "internal error; the timeline was not produced"
        self.assertEqual(run_data(data, "2026-04-20"), (2, "", PREFIX + message + "\n"))

    def test_t29_restores_on_before_vacated_from(self):
        data = example()
        data["vacaturs"][0]["restores"] = {"term_ids": ["A-2"], "on": "2026-06-08"}
        message = "vacatur V-1 restores a term before vacated_from"
        self.assertEqual(run_data(data, "2026-06-20"), (2, "", PREFIX + message + "\n"))
        data["vacaturs"][0]["restores"]["on"] = "2026-06-09"
        self.assert_both(self.at(data, "2026-06-09"), "A-2", ["restored from 2026-06-09 by V-1"])

    def test_t30_notice_with_no_entry_date(self):
        code, out, _ = run_data(FIXTURES["null notice"], "2026-06-20")
        self.assertEqual(code, 0)
        block = out.split("Order B, term B-1")[1].split("\n")
        notice_at = [i for i, line in enumerate(block) if line.startswith("  Notice")][0]
        left = [line.split("|")[1].strip() for line in block[notice_at:] if line]
        right = [line.split("|")[2].strip() for line in block[notice_at:] if line.count("|") == 2]
        self.assertEqual(" ".join(left), "no notice entry in this column for 2026-06-20")
        self.assertEqual(" ".join(right).strip(), "notice 2026-03-14 (no entry date typed)")
        row = run_json(FIXTURES["null notice"], "2026-06-20")["rows"][2]
        self.assertEqual(row["on_or_before"]["notice"], {"status": "no_notice_entry"})
        self.assertEqual(row["all_entries"]["notice"]["entries"], [
            {"notice_id": "N-B", "notice_on": "2026-03-14", "entered_on": None}
        ])

    def test_t31_entered_on_omitted_or_null(self):
        tail = " has no entered_on; the tool does not fill in a date"
        data = example()
        del data["notices"][1]["entered_on"]
        self.assertEqual(run_data(data, "2026-06-20"), (2, "", PREFIX + "notice N-B" + tail + "\n"))
        for kind, record in (("orders", "order A"), ("stays", "stay S-1"), ("vacaturs", "vacatur V-1"),
                             ("ends", "later end E-1")):
            with self.subTest(kind):
                data = example(ends=[term_end("E-1", "A", ["A-1"], "2026-07-02", "2026-07-01")])
                data[kind][0]["entered_on"] = None
                self.assertEqual(run_data(data, "2026-06-20"), (2, "", PREFIX + record + tail + "\n"))

    # -- starts per term -------------------------------------------------

    def test_t32_a_term_with_its_own_start(self):
        found = self.at("own start", "2026-04-01")
        self.assert_both(found, "B-2", [started("2026-04-01", "2026-04-01")])
        self.assert_both(found, "B-1", ["starts later, on 2026-04-15"])
        self.assert_both(found, "A-2", [started("2026-02-01", "2026-04-01")])
        found = self.at("own start", "2026-04-15")
        self.assert_both(found, "B-1", [started("2026-04-15", "2026-04-15")])
        self.assert_both(found, "A-2", ["replaced by B-1 from 2026-04-15"])

    def test_t33_replacing_term_with_a_last_day(self):
        found = self.at("replacing term ends", "2026-04-20")
        self.assert_both(found, "A-2", ["replaced by B-1 from 2026-04-01"])
        found = self.at("replacing term ends", "2026-04-21")
        self.assert_both(found, "B-1", ["ended; last day 2026-04-20"])
        reason = "UNRESOLVED: replacing term B-1 ended, last day 2026-04-20"
        self.assert_both(found, "A-2", [reason + unsaid("A-2", "2026-04-21")])
        _, out, _ = run_data(FIXTURES["replacing term ends"], "2026-04-21")
        self.assertIn("| UNRESOLVED: same reason\n", out)

    def test_t34_later_end_before_a_start(self):
        cases = (
            ("a term on its order's date", term_end("E-1", "A", ["A-1"], "2026-06-01", "2026-01-31"),
             "A-1", "2026-02-01"),
            ("a term with its own start", term_end("E-1", "B", ["B-1"], "2026-06-01", "2026-04-14"),
             "B-1", "2026-04-15"),
            ("any named term", term_end("E-1", "B", ["B-2", "B-1"], "2026-06-01", "2026-04-14"),
             "B-1", "2026-04-15"),
            ("a stay", stay_end("E-1", "S-1", "2026-06-01", "2026-04-09"), "S-1", "2026-04-10"),
        )
        for name, end, ident, start in cases:
            with self.subTest(name):
                data = matter(
                    orders=[order_a(), order_b(term("B-2"), effective_from="2026-04-15")],
                    stays=[stay("S-1", "A", ["A-1"], "2026-04-02", "2026-04-10")],
                    ends=[end],
                )
                message = "later end E-1 ends %s before it starts" % ident
                self.assertEqual(run_data(data, "2026-04-20"), (2, "", PREFIX + message + "\n"))
                data["ends"][0]["last_day"] = start
                self.assertEqual(run_data(data, "2026-04-20")[0], 0)

    # -- several statuses at once ----------------------------------------

    def test_t13_same_reason_keeps_its_also(self):
        data = two_orders(vacaturs=[vacatur("V-1", "B", "all", "2026-03-13", "2026-04-01")])
        data["orders"][0]["terms"][1]["effective_from"] = "2026-05-01"
        _, out, _ = run_data(data, "2026-04-20")
        block = out.split("Order A, term A-2")[1].split("\n\n")[0]
        self.assertIn("| also UNRESOLVED: same reason", block)

    def test_t13_stay_and_vacatur_are_both_printed(self):
        _, right = self.at("several statuses", "2026-05-01")["A-1"]
        self.assertEqual(statuses(right), ["stayed", "stayed", "vacated", "ended"])
        _, right = self.at("several statuses", "2026-04-20")["A-1"]
        self.assertEqual(statuses(right), ["stayed", "stayed", "vacated"])
        self.assertEqual(
            [t.split(",")[0] for t in texts(right)], ["stayed by S-1", "also stayed by S-2", "also vacated by V-1"]
        )

    def test_t13_further_statuses_under_no_order_entry(self):
        left, _ = self.at("stay entered before its order", "2026-01-10")["A-1"]
        self.assertEqual(statuses(left), ["no_order_recorded", "stayed"])


if __name__ == "__main__":
    unittest.main()
