# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Jose Miguel Hernandez
"""Read the orders file and check every record (spec docs/specs/order-timeline.md,
sections 3 and 6).

load(path) returns a Matter or raises. One refused record refuses the whole run:
a timeline with a stay left out would show a stayed term as started.
"""

import datetime
import errno
import json
import os
import re
import stat
from dataclasses import dataclass
from typing import Optional, Tuple

from family_law_toolkit.compare.differences import MAX_BYTES
from family_law_toolkit.compare.report import escape
from family_law_toolkit.console import CommandError

_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}\Z")
_TOP = ("orders", "notices", "stays", "vacaturs", "ends")


class Refused(CommandError):
    """A row of spec section 6; the text is the message, person text already escaped."""


class OtherError(Exception):
    """The last row of spec section 6, "any other error": a value of the wrong
    kind, a list left out, or a case section 3.8 says is not modelled."""


def shown(text):
    """Person-typed text as the tool prints it (spec 5.4). `space` also escapes
    U+2028 and its like, which would otherwise start a line."""
    return escape(text, quote=True, space=True)


@dataclass(frozen=True)
class Term:
    order_id: str
    term_id: str
    label: str
    entered_on: datetime.date  # the order's: a term is seen when its order is
    start: datetime.date  # the term's own effective_from, else the order's
    last_day: Optional[datetime.date]
    replaces: Tuple[str, ...]


@dataclass(frozen=True)
class Notice:
    notice_id: str
    term_ids: Tuple[str, ...]
    notice_on: datetime.date
    entered_on: Optional[datetime.date]


@dataclass(frozen=True)
class Stay:
    stay_id: str
    term_ids: Tuple[str, ...]
    entered_on: datetime.date
    starts_on: datetime.date
    last_day: Optional[datetime.date]


@dataclass(frozen=True)
class Vacatur:
    vacatur_id: str
    term_ids: Tuple[str, ...]
    entered_on: datetime.date
    vacated_from: datetime.date
    restores: Tuple[str, ...]
    restores_on: Optional[datetime.date]


@dataclass(frozen=True)
class End:
    end_id: str
    term_ids: Tuple[str, ...]  # empty when the end names a stay
    stay_id: Optional[str]
    entered_on: datetime.date
    last_day: datetime.date


@dataclass(frozen=True)
class Matter:
    order_count: int
    terms: Tuple[Term, ...]  # file order: orders, then terms within each
    notices: Tuple[Notice, ...]
    stays: Tuple[Stay, ...]
    vacaturs: Tuple[Vacatur, ...]
    ends: Tuple[End, ...]


def parse_date(value):
    """A real calendar date typed as YYYY-MM-DD, or None."""
    if not isinstance(value, str) or not _DATE.match(value):
        return None
    try:
        return datetime.date(int(value[:4]), int(value[5:7]), int(value[8:]))
    except ValueError:
        return None


class _Object(dict):
    repeated = False


def _pairs(pairs):
    found = _Object(pairs)
    found.repeated = len(found) != len(pairs)
    return found


def _no_constant(name):
    raise ValueError(name)  # NaN and Infinity are not JSON


def _reason(error):
    """The reasons the compare command gives, each with what to do next (spec section 6).
    They are copied, not imported: compare's live in its command module, which no other
    module imports. TODO(messages): move them below both commands if a third needs them."""
    if error.errno in (errno.ENOENT, errno.ENOTDIR):
        return "no such file. Check the spelling; a path is read from the folder the command runs in."
    if error.errno in (errno.EACCES, errno.EPERM):
        return "permission denied. Allow your account to read it, or use a copy you can open."
    return "it could not be read (%s). Copy it to another place and use the copy." % (
        errno.errorcode.get(error.errno, "no error number"))


def _read_json(path):
    name = shown(path)

    def cannot(reason):
        return Refused("cannot read --orders %s: %s" % (name, reason))

    try:
        mode = os.stat(path).st_mode
    except OSError as error:
        raise cannot(_reason(error)) from None
    except ValueError:  # a NUL in the path
        raise cannot("it could not be read") from None
    if stat.S_ISDIR(mode):
        raise cannot("it is a folder. Name one text file inside it.")
    if not stat.S_ISREG(mode):
        raise cannot("it is not a regular file. Save its text to a file first.")
    try:
        with open(path, "rb") as handle:
            data = handle.read(MAX_BYTES + 1)
    except OSError as error:
        raise cannot(_reason(error)) from None
    if len(data) > MAX_BYTES:
        raise Refused("--orders %s is larger than %s bytes" % (name, "{:,}".format(MAX_BYTES)))
    if data.startswith(b"\xef\xbb\xbf"):
        raise Refused("--orders %s starts with a byte-order mark; remove it and run again" % name)
    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=_pairs, parse_constant=_no_constant)
    except (ValueError, RecursionError):
        raise Refused("--orders %s cannot be read as JSON in UTF-8" % name) from None


def _need(condition):
    if not condition:
        raise OtherError()


class _Loader:
    def __init__(self, path):
        self.path = path
        self.used = {}  # kind -> ids seen
        self.terms = {}  # term_id -> Term, in file order
        self.order_terms = {}  # order_id -> term ids

    # -- one record ---------------------------------------------------------

    def open_record(self, obj, kind, id_key, allowed):
        """Check the object's keys; return (its id, the name messages give it)."""
        _need(isinstance(obj, dict))
        if id_key not in obj:
            # A misspelt id key is an unknown field and is refused as one. There
            # is no id to name the record by, so its kind stands alone.
            self.check_keys(obj, "%s %s" % ("an" if kind == "order" else "a", kind), allowed)
        _need(isinstance(obj.get(id_key), str))
        ident = obj[id_key]
        record = "%s %s" % (kind, shown(ident))
        self.check_keys(obj, record, allowed)
        seen = self.used.setdefault(kind, set())
        if ident in seen:
            raise Refused("%s is used twice" % shown(ident))
        seen.add(ident)
        return ident, record

    def check_keys(self, obj, record, allowed):
        if obj.repeated:
            raise Refused("--orders %s repeats a key in %s" % (shown(self.path), record))
        for key in obj:
            if key not in allowed:
                raise Refused('NOT SUPPORTED: field "%s" in %s is not modelled by this tool' % (shown(key), record))

    def date(self, obj, key, record, required=True):
        value = obj.get(key)
        if value is None:
            if required:
                raise Refused("%s has no %s; the tool does not fill in a date" % (record, key))
            return None
        found = parse_date(value)
        if found is None:
            raise Refused("NOT SUPPORTED: %s gives a condition, not a date" % record)
        return found

    def missing(self, record, ident):
        return Refused("%s names %s, which is not in the file" % (record, shown(ident)))

    def names(self, value, record):
        """A list of term ids, each in the file."""
        _need(isinstance(value, list) and all(isinstance(item, str) for item in value))
        for item in value:
            if item not in self.terms:
                raise self.missing(record, item)
        return tuple(dict.fromkeys(value))

    def covered(self, obj, record):
        """The terms a notice, stay, vacatur or later end names, all of one order."""
        order_id = obj.get("order_id")
        _need(isinstance(order_id, str))
        if order_id not in self.order_terms:
            raise self.missing(record, order_id)
        value = obj.get("term_ids")
        if value == "all":
            return tuple(self.order_terms[order_id])
        _need(isinstance(value, list) and value)
        found = self.names(value, record)
        # TODO(messages): section 6 has no row for a term of another order, so
        # the person is told only that the run failed; worth its own row.
        _need(all(self.terms[item].order_id == order_id for item in found))
        return found

    # -- the kinds ----------------------------------------------------------

    def order(self, obj):
        allowed = ("order_id", "label", "entered_on", "effective_from", "terms", "last_day")
        order_id, record = self.open_record(obj, "order", "order_id", allowed)
        if "last_day" in obj:
            raise Refused("NOT SUPPORTED: %s has a last day; a last day goes on a term" % record)
        _need(isinstance(obj.get("label"), str) and isinstance(obj.get("terms"), list))
        entered_on = self.date(obj, "entered_on", record)
        effective_from = self.date(obj, "effective_from", record)
        self.order_terms[order_id] = []
        for term in obj["terms"]:
            self.term(term, order_id, entered_on, effective_from)

    def term(self, obj, order_id, entered_on, order_start):
        allowed = ("term_id", "label", "effective_from", "last_day", "replaces")
        term_id, record = self.open_record(obj, "term", "term_id", allowed)
        _need(isinstance(obj.get("label"), str))
        replaces = obj.get("replaces", [])
        _need(isinstance(replaces, list) and all(isinstance(item, str) for item in replaces))
        self.terms[term_id] = Term(
            order_id=order_id,
            term_id=term_id,
            label=obj["label"],
            entered_on=entered_on,
            start=self.date(obj, "effective_from", record, required=False) or order_start,
            last_day=self.date(obj, "last_day", record, required=False),
            replaces=tuple(dict.fromkeys(replaces)),
        )
        self.order_terms[order_id].append(term_id)

    def check_terms(self):
        """After every order is read, since `replaces` may name a later order's term."""
        for term in self.terms.values():
            record = "term %s" % shown(term.term_id)
            for item in self.names(list(term.replaces), record):
                if self.terms[item].order_id == term.order_id:
                    raise Refused("%s replaces %s, a term of its own order" % (record, shown(item)))
            if term.last_day is not None and term.last_day < term.start:
                raise Refused("%s ends before it starts" % record)

    def notice(self, obj):
        allowed = ("notice_id", "order_id", "term_ids", "notice_on", "entered_on")
        notice_id, record = self.open_record(obj, "notice", "notice_id", allowed)
        term_ids = self.covered(obj, record)
        notice_on = self.date(obj, "notice_on", record)
        # null is allowed here and nowhere else; a missing key is not.
        entered_on = self.date(obj, "entered_on", record, required="entered_on" not in obj)
        return Notice(notice_id, term_ids, notice_on, entered_on)

    def stay(self, obj):
        allowed = ("stay_id", "order_id", "term_ids", "entered_on", "starts_on", "last_day")
        stay_id, record = self.open_record(obj, "stay", "stay_id", allowed)
        stay = Stay(
            stay_id,
            self.covered(obj, record),
            self.date(obj, "entered_on", record),
            self.date(obj, "starts_on", record),
            self.date(obj, "last_day", record, required=False),
        )
        if stay.last_day is not None and stay.last_day < stay.starts_on:
            raise Refused("%s ends before it starts" % record)
        return stay

    def vacatur(self, obj):
        allowed = ("vacatur_id", "order_id", "term_ids", "entered_on", "vacated_from", "restores")
        vacatur_id, record = self.open_record(obj, "vacatur", "vacatur_id", allowed)
        term_ids = self.covered(obj, record)
        entered_on = self.date(obj, "entered_on", record)
        vacated_from = self.date(obj, "vacated_from", record)
        restores, restores_on = (), None
        block = obj.get("restores")
        if block is not None:
            _need(isinstance(block, dict))
            self.check_keys(block, record, ("term_ids", "on"))
            restores_on = self.date(block, "on", record)
            _need(block.get("term_ids"))
            restores = self.names(block["term_ids"], record)
            replaced = {item for term_id in term_ids for item in self.terms[term_id].replaces}
            for item in restores:
                if item not in replaced:
                    raise Refused("%s restores %s, which no term it vacates replaces" % (record, shown(item)))
            if restores_on < vacated_from:
                raise Refused("%s restores a term before vacated_from" % record)
        return Vacatur(vacatur_id, term_ids, entered_on, vacated_from, restores, restores_on)

    def end(self, obj, stays):
        allowed = ("end_id", "order_id", "term_ids", "stay_id", "entered_on", "last_day")
        end_id, record = self.open_record(obj, "later end", "end_id", allowed)
        names_terms = "order_id" in obj or "term_ids" in obj
        if names_terms == ("stay_id" in obj):
            raise Refused("%s names both terms and a stay, or neither" % record)
        term_ids, stay_id, targets = (), None, []
        if names_terms:
            if obj.get("term_ids") == "all":
                raise Refused('%s uses "all" for a later end; list each term id' % record)
            term_ids = self.covered(obj, record)
            for item in term_ids:
                targets.append((item, self.terms[item].start, self.terms[item].last_day))
        else:
            stay_id = obj["stay_id"]
            _need(isinstance(stay_id, str))
            if stay_id not in stays:
                raise self.missing(record, stay_id)
            targets.append((stay_id, stays[stay_id].starts_on, stays[stay_id].last_day))
        entered_on = self.date(obj, "entered_on", record)
        last_day = self.date(obj, "last_day", record)
        for ident, start, own in targets:
            if own is not None and last_day > own:
                raise Refused("%s ends %s after its stated last day" % (record, shown(ident)))
            if last_day < start:
                raise Refused("%s ends %s before it starts" % (record, shown(ident)))
        return End(end_id, term_ids, stay_id, entered_on, last_day)

    # -- the file -----------------------------------------------------------

    def matter(self, data):
        _need(isinstance(data, dict))
        self.check_keys(data, "the file", _TOP)
        _need(all(isinstance(data.get(key), list) for key in _TOP))  # all five (3.3)
        for obj in data["orders"]:
            self.order(obj)
        self.check_terms()
        notices = tuple(self.notice(obj) for obj in data["notices"])
        stays = tuple(self.stay(obj) for obj in data["stays"])
        vacaturs = tuple(self.vacatur(obj) for obj in data["vacaturs"])
        by_id = {stay.stay_id: stay for stay in stays}
        ends = tuple(self.end(obj, by_id) for obj in data["ends"])
        return Matter(len(data["orders"]), tuple(self.terms.values()), notices, stays, vacaturs, ends)


def load(path):
    """The checked contents of the orders file, or Refused or OtherError."""
    return _Loader(path).matter(_read_json(path))
