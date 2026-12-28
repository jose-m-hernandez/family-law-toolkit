# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Jose Miguel Hernandez
"""Invented fixtures and helpers for the timeline tests. Every record is about
Parent A and Parent B.

FIXTURES holds every file the column tests use, so the guard sweep (T8) and the
never-print sweep (T16) see all of them.
"""

import datetime
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import mock

from family_law_toolkit.timeline import __main__ as cli
from family_law_toolkit.timeline import records, status

ROOT = Path(__file__).resolve().parent.parent
SPEC = ROOT / "docs" / "specs" / "order-timeline.md"
PREFIX = "family_law_toolkit.timeline: error: "


def term(term_id, title=None, **extra):
    """`title` is the label; a `label` in `extra` wins over it."""
    return dict({"term_id": term_id, "label": title or "Invented term " + term_id}, **extra)


def order(order_id, entered_on, effective_from, *terms):
    return {
        "order_id": order_id,
        "label": "Invented order " + order_id,
        "entered_on": entered_on,
        "effective_from": effective_from,
        "terms": list(terms),
    }


def notice(notice_id, order_id, notice_on, entered_on, term_ids="all"):
    return {
        "notice_id": notice_id, "order_id": order_id, "term_ids": term_ids,
        "notice_on": notice_on, "entered_on": entered_on,
    }


def stay(stay_id, order_id, term_ids, entered_on, starts_on, last_day=None):
    return {
        "stay_id": stay_id, "order_id": order_id, "term_ids": term_ids,
        "entered_on": entered_on, "starts_on": starts_on, "last_day": last_day,
    }


def vacatur(vacatur_id, order_id, term_ids, entered_on, vacated_from, **extra):
    return dict(
        {
            "vacatur_id": vacatur_id, "order_id": order_id, "term_ids": term_ids,
            "entered_on": entered_on, "vacated_from": vacated_from,
        },
        **extra,
    )


def term_end(end_id, order_id, term_ids, entered_on, last_day):
    return {
        "end_id": end_id, "order_id": order_id, "term_ids": term_ids,
        "entered_on": entered_on, "last_day": last_day,
    }


def stay_end(end_id, stay_id, entered_on, last_day):
    return {"end_id": end_id, "stay_id": stay_id, "entered_on": entered_on, "last_day": last_day}


def matter(orders=(), notices=(), stays=(), vacaturs=(), ends=()):
    return {
        "orders": list(orders), "notices": list(notices), "stays": list(stays),
        "vacaturs": list(vacaturs), "ends": list(ends),
    }


def order_a(**a1):
    return order(
        "A", "2026-01-22", "2026-02-01",
        term("A-1", "Exchange at 5:00 p.m. on Fridays", **a1),
        term("A-2", "Parent A pays 100.00 per month"),
    )


def order_b(*more, **b1):
    b1.setdefault("replaces", ["A-2"])
    return order("B", "2026-03-12", "2026-04-01", term("B-1", "Parent B pays 120.00 per month", **b1), *more)


def example(**changes):
    """The records of spec section 7; `changes` replaces whole lists."""
    data = matter(
        orders=[order_a(), order_b()],
        notices=[
            notice("N-A", "A", "2026-01-25", "2026-01-26"),
            notice("N-B", "B", "2026-03-14", "2026-05-20"),
        ],
        stays=[stay("S-1", "A", ["A-1"], "2026-05-04", "2026-04-10")],
        vacaturs=[vacatur("V-1", "B", "all", "2026-06-09", "2026-06-09")],
    )
    data.update(changes)
    return data


def two_orders(stays=(), vacaturs=(), ends=(), a1=None, b1=None):
    return matter(
        orders=[order_a(**(a1 or {})), order_b(**(b1 or {}))],
        stays=stays, vacaturs=vacaturs, ends=ends,
    )


def two_ends_stay():
    return two_orders(
        stays=[stay("S-1", "A", ["A-1"], "2026-04-02", "2026-04-10")],
        ends=[
            stay_end("E-1", "S-1", "2026-05-01", "2026-05-10"),
            stay_end("E-2", "S-1", "2026-05-02", "2026-05-20"),
        ],
    )


def two_ends_term(order_id="A", term_id="A-1"):
    return two_orders(
        ends=[
            term_end("E-1", order_id, [term_id], "2026-05-01", "2026-05-10"),
            term_end("E-2", order_id, [term_id], "2026-05-02", "2026-05-20"),
        ]
    )


def chain():
    """C-1 replaces B-1, which replaces A-2; C is vacated."""
    data = two_orders(vacaturs=[vacatur("V-1", "C", "all", "2026-06-09", "2026-06-09")])
    data["orders"].append(order("C", "2026-05-01", "2026-05-01", term("C-1", replaces=["B-1"])))
    return data


def loop():
    """A-2 and B-1 name each other."""
    return matter(orders=[
        order("A", "2026-01-22", "2026-02-01", term("A-2", replaces=["B-1"])),
        order("B", "2026-03-12", "2026-04-01", term("B-1", replaces=["A-2"])),
    ])


def restored_behind(replaced_again=False, **a1):
    """B-1 replaces A-1 and V-1 vacates B, restoring A-1; with `replaced_again`,
    C-1 replaces A-1 too and stays."""
    data = matter(
        orders=[order_a(**a1), order_b(replaces=["A-1"])],
        vacaturs=[vacatur("V-1", "B", "all", "2026-06-09", "2026-06-09",
                          restores={"term_ids": ["A-1"], "on": "2026-06-21"})],
    )
    if replaced_again:
        data["orders"].append(order("C", "2026-03-20", "2026-05-01", term("C-1", replaces=["A-1"])))
    return data


def restored_but_covered(stays=(), vacaturs=(), ends=()):
    """As restored_behind, with something of its own against A-1."""
    data = restored_behind()
    data["stays"] += stays
    data["vacaturs"] += vacaturs
    data["ends"] += ends
    return data


def restored_before_its_order():
    """As restored_behind, with order A entered after the vacatur."""
    data = restored_behind()
    data["orders"][0]["entered_on"] = "2026-07-01"
    return data


def two_replacers(*vacaturs):
    data = two_orders(vacaturs=vacaturs)
    data["orders"].append(order("C", "2026-03-20", "2026-05-01", term("C-1", replaces=["A-2"])))
    return data


FIXTURES = {
    "example": example(),
    "empty": matter(),
    "every term replaced": matter(orders=[
        order_a(), order_b(term("B-2", replaces=["A-2"]), replaces=["A-1"]),
    ]),
    "last days": two_orders(
        stays=[stay("S-1", "A", ["A-2"], "2026-02-05", "2026-02-10", "2026-02-20")],
        a1={"last_day": "2026-03-15"},
    ),
    "two notices": matter(
        orders=[order_a()],
        notices=[
            notice("N-2", "A", "2026-03-01", "2026-03-02"),
            notice("N-1", "A", "2026-02-02", "2026-02-03"),
            notice("N-3", "A", "2026-03-01", None, ["A-2"]),
        ],
    ),
    "restores": example(vacaturs=[
        vacatur("V-1", "B", "all", "2026-06-09", "2026-06-09",
                restores={"term_ids": ["A-2"], "on": "2026-06-21"}),
    ]),
    "null notice": example(notices=[
        notice("N-A", "A", "2026-01-25", "2026-01-26"),
        notice("N-B", "B", "2026-03-14", None),
    ]),
    "stay with a later end": two_orders(
        stays=[stay("S-1", "A", ["A-1"], "2026-04-02", "2026-04-10")],
        ends=[stay_end("E-1", "S-1", "2026-07-02", "2026-07-01")],
    ),
    "term with a later end": two_orders(ends=[term_end("E-1", "A", ["A-1"], "2026-07-02", "2026-07-01")]),
    "later end before the paper's": two_orders(
        stays=[stay("S-1", "A", ["A-2"], "2026-02-02", "2026-02-10", "2026-03-20")],
        ends=[
            term_end("E-1", "A", ["A-1"], "2026-02-03", "2026-05-01"),
            stay_end("E-2", "S-1", "2026-02-04", "2026-03-01"),
        ],
        a1={"last_day": "2026-06-30"},
    ),
    "two ends on a stay": two_ends_stay(),
    "two ends on a term": two_ends_term(),
    "two ends on a replacing term": two_ends_term("B", "B-1"),
    "own start": matter(orders=[
        order_a(), order_b(term("B-2"), effective_from="2026-04-15"),
    ]),
    "replacing term ends": two_orders(b1={"last_day": "2026-04-20"}),
    "stayed replacing term": two_orders(stays=[stay("S-1", "B", "all", "2026-03-13", "2026-03-15")]),
    "chain": chain(),
    "loop": loop(),
    "several reasons": two_replacers(
        vacatur("V-1", "B", "all", "2026-06-09", "2026-06-09"),
        vacatur("V-2", "C", "all", "2026-06-10", "2026-06-10"),
    ),
    "several statuses": two_orders(
        stays=[
            stay("S-2", "A", ["A-1"], "2026-04-02", "2026-04-12"),
            stay("S-1", "A", ["A-1"], "2026-04-03", "2026-04-10"),
        ],
        vacaturs=[vacatur("V-1", "A", ["A-1"], "2026-04-05", "2026-04-05")],
        a1={"last_day": "2026-04-30"},
    ),
    "two replacers": two_replacers(),
    "restored but replaced again": restored_behind(replaced_again=True),
    "restored but ended": restored_behind(last_day="2026-05-31"),
    "restored but starts later": restored_behind(effective_from="2026-07-01"),
    "restored before its order": restored_before_its_order(),
    "restored but stayed": restored_but_covered(
        stays=[stay("S-1", "A", ["A-1"], "2026-06-01", "2026-06-01")]
    ),
    "restored but vacated": restored_but_covered(
        vacaturs=[vacatur("V-2", "A", ["A-1"], "2026-06-10", "2026-06-10")]
    ),
    "restored with two last days": restored_but_covered(ends=[
        term_end("E-1", "A", ["A-1"], "2026-05-01", "2026-06-15"),
        term_end("E-2", "A", ["A-1"], "2026-05-02", "2026-06-30"),
    ]),
    "stay entered before its order": matter(
        orders=[order_a()], stays=[stay("S-1", "A", ["A-1"], "2026-01-02", "2026-01-05")]
    ),
}


def day(text, offset=0):
    return datetime.date(*map(int, text.split("-"))) + datetime.timedelta(days=offset)


def sweep_dates(data):
    """Every date typed in the file, with the day before and the day after."""
    typed = set(re.findall(r'"([0-9]{4}-[0-9]{2}-[0-9]{2})"', json.dumps(data)))
    return sorted({str(day(d, n)) for d in typed for n in (-1, 0, 1)}) or ["2026-01-01"]


class Workdir:
    """A temporary folder holding the orders files of one test."""

    def __init__(self):
        self.path = tempfile.mkdtemp(prefix="timeline-")
        self.number = 0

    def write(self, data, name=None):
        """data: a dict written as JSON, or the exact bytes. Returns the path."""
        if name is None:
            self.number += 1
            name = "orders-%d.json" % self.number
        path = os.path.join(self.path, name)
        with open(path, "wb") as handle:
            handle.write(data if isinstance(data, bytes) else json.dumps(data).encode("utf-8"))
        return path

    def cleanup(self):
        shutil.rmtree(self.path, ignore_errors=True)


def load(data):
    work = Workdir()
    try:
        return records.load(work.write(data))
    finally:
        work.cleanup()


def columns(loaded, as_of):
    """{term_id: (left cell, right cell)} for a loaded matter."""
    left = status.evaluate(loaded, day(as_of), everything=False)
    right = status.evaluate(loaded, day(as_of), everything=True)
    return {t.term_id: (a, b) for t, a, b in zip(loaded.terms, left, right)}


def texts(cell):
    """The effect lines of one cell, before wrapping."""
    return [cell.effects[0].text] + ["also " + effect.text for effect in cell.effects[1:]]


def statuses(cell):
    return [effect.status for effect in cell.effects]


class _Stream:
    def __init__(self):
        self.buffer = io.BytesIO()


def run(*argv):
    """The command, in this process: (exit status, standard output, standard error)."""
    out, err = _Stream(), _Stream()
    with mock.patch.object(sys, "stdout", out), mock.patch.object(sys, "stderr", err):
        code = cli.main(list(argv))
    return code, out.buffer.getvalue().decode("utf-8"), err.buffer.getvalue().decode("utf-8")


def run_data(data, as_of, *extra):
    work = Workdir()
    try:
        return run("--orders", work.write(data), "--as-of", as_of, *extra)
    finally:
        work.cleanup()


def run_json(data, as_of):
    code, out, err = run_data(data, as_of, "--format", "json")
    if code != 0:
        raise AssertionError(err)
    return json.loads(out)


def run_process(*argv, cwd=ROOT):
    return subprocess.run(
        [sys.executable, "-m", "family_law_toolkit.timeline", *argv],
        cwd=str(cwd), env=dict({"PYTHONPATH": str(ROOT)}, PATH=os.defpath),
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60,
    )


def spec_blocks(language):
    """The fenced blocks of one language in the spec, each with its final LF."""
    return re.findall(r"^```%s\n(.*?)^```$" % language, SPEC.read_text(encoding="utf-8"), re.M | re.S)
