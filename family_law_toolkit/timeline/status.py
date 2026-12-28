# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Jose Miguel Hernandez
"""The two columns (spec docs/specs/order-timeline.md, section 4). These are the
tool's own rules, not statements of law.

evaluate(matter, as_of, everything) gives one Cell per term, in file order:
`everything` False is the left column (entries dated on or before as_of), True
the right one (every entry).
"""

from dataclasses import dataclass, field
from typing import Optional, Tuple

from family_law_toolkit.timeline.records import End, OtherError, shown

_UNSAID = "no entry in this column says what that does to"
_LAST_DAY = "; last day "
UNRESOLVED = "UNRESOLVED: "


@dataclass
class Effect:
    status: str  # the JSON name from the closed list of 4.6
    text: str
    fields: dict = field(default_factory=dict)


@dataclass
class Cell:
    effects: list  # the one 4.6 ranks first leads; never empty
    notices: list  # Notice, in notice_on order

    def reasons(self):
        return [e.text[len(UNRESOLVED):] for e in self.effects if e.status == "unresolved"]


@dataclass(frozen=True)
class _Last:
    """The last day of a term or stay in one column (spec 3.8)."""

    day: Optional[object] = None
    end: Optional[End] = None  # the later end the day came from
    disputed: Tuple[str, ...] = ()  # two later ends, between their two days
    both: Tuple[End, ...] = ()  # the same two once both days have passed, earlier day first

    def past(self, as_of):
        return self.day is not None and as_of > self.day

    def stated(self):
        """The day, and the later end it came from."""
        if self.end is None:
            return str(self.day)
        return "%s (%s, entered %s)" % (self.day, shown(self.end.end_id), self.end.entered_on)

    def ended(self, separator):
        """What a term that is past its last day says, here and as a replacing term.
        Two days typed are both printed, so that the later one does not pass for
        the only one."""
        if not self.both:
            return "ended%slast day %s" % (separator, self.stated())
        days = " and ".join("%s (%s)" % (e.last_day, shown(e.end_id)) for e in self.both)
        return "ended%stwo last days typed, %s" % (separator, days)

    def fields(self):
        found = {"last_day": str(self.day)}
        if self.end is not None:
            found["end_id"] = shown(self.end.end_id)
            found["end_entered_on"] = str(self.end.entered_on)
        if self.both:  # the day above is the later one; JSON keeps the earlier too
            earlier = self.both[0]
            found["earlier_end"] = {
                "last_day": str(earlier.last_day),
                "end_id": shown(earlier.end_id),
                "end_entered_on": str(earlier.entered_on),
            }
        return found


def _last_day(own, ends, as_of):
    """`own` is the paper's last day or None; `ends` the column's later ends for it,
    in file order. records.py has already refused an end after `own`."""
    shown_for = {}  # day -> the end named for it: first entered, then first in the file
    for end in sorted(ends, key=lambda e: e.entered_on):
        shown_for.setdefault(end.last_day, end)
    days = sorted(shown_for)
    if not days:
        return _Last(own)
    if len(days) == 1:
        if own is not None and days[0] >= own:
            return _Last(own)
        return _Last(days[0], shown_for[days[0]])
    if len(days) > 2:  # not modelled (3.8)
        raise OtherError()
    if as_of <= days[0]:
        return _Last(own)
    if as_of <= days[1]:
        return _Last(own, disputed=tuple(shown_for[day].end_id for day in days))
    return _Last(days[1], shown_for[days[1]], both=tuple(shown_for[day] for day in days))


def _two_days(last):
    return "two last days typed (%s)" % ", ".join(shown(i) for i in last.disputed)


def evaluate(matter, as_of, everything):
    def seen(entry):
        return everything or (entry.entered_on is not None and entry.entered_on <= as_of)

    in_view = {term.term_id for term in matter.terms if seen(term)}
    notices = [n for n in matter.notices if seen(n)]
    # Each sort is stable, so records with the same date stay in file order.
    stays = sorted((s for s in matter.stays if seen(s)), key=lambda s: s.starts_on)
    typed_vacaturs = [v for v in matter.vacaturs if seen(v)]
    vacaturs = sorted(typed_vacaturs, key=lambda v: v.vacated_from)
    term_ends, stay_ends = {}, {}
    for end in matter.ends:
        if not seen(end):
            continue
        for term_id in end.term_ids:
            term_ends.setdefault(term_id, []).append(end)
        if end.stay_id is not None:
            stay_ends.setdefault(end.stay_id, []).append(end)

    ids = [term.term_id for term in matter.terms]
    by_id = {term.term_id: term for term in matter.terms}
    last = {
        t: _last_day(by_id[t].last_day if t in in_view else None, term_ends.get(t, ()), as_of) for t in ids
    }
    stayed = {t: [] for t in ids}  # (stay, its last day) covering the term on as_of
    own_reasons = {t: [_two_days(last[t])] if last[t].disputed else [] for t in ids}
    for stay in stays:
        until = _last_day(stay.last_day, stay_ends.get(stay.stay_id, ()), as_of)
        if as_of < stay.starts_on or until.past(as_of):
            continue
        for t in stay.term_ids:
            if until.disputed:
                own_reasons[t].append(_two_days(until))
            else:
                stayed[t].append((stay, until))
    vacated = {t: [] for t in ids}
    restoring = {t: [] for t in ids}  # vacaturs whose `restores` applies to the term
    for vacatur in vacaturs:
        if as_of >= vacatur.vacated_from:
            for t in vacatur.term_ids:
                vacated[t].append(vacatur)
    for vacatur in sorted((v for v in typed_vacaturs if v.restores), key=lambda v: v.restores_on):
        if as_of >= vacatur.restores_on:
            for t in vacatur.restores:
                restoring[t].append(vacatur)

    # Which replacements cover each term on as_of (4.3, 4.5).
    replacers = {t: [] for t in ids}
    for term in matter.terms:
        if term.term_id in in_view and term.start <= as_of:
            for t in term.replaces:
                if not any(term.term_id in v.term_ids for v in restoring[t]):
                    replacers[t].append(term)
    for found in replacers.values():
        found.sort(key=lambda term: term.start)
    replaced_by_this = {t: [] for t in ids}
    for t in ids:
        for r in replacers[t]:
            replaced_by_this[r.term_id].append(t)

    def troubled(r):
        return last[r].past(as_of) or bool(stayed[r]) or bool(vacated[r])

    # A term is unresolved when something of its own is, or a replacing term is
    # ended, stayed, vacated or unresolved. The last one spreads along chains, so
    # it is worked outwards from the rest; a loop of replacements ends itself.
    unresolved = {t for t in ids if own_reasons[t] or any(troubled(r.term_id) for r in replacers[t])}
    waiting = list(unresolved)
    while waiting:
        for t in replaced_by_this[waiting.pop()]:
            if t not in unresolved:
                unresolved.add(t)
                waiting.append(t)

    def reasons(t):
        """Every UNRESOLVED reason for t, in the order row 3 of 4.6 names them."""
        ended, spread, by_stay, by_vacatur = [], [], [], []
        tail = "; %s %s on %s" % (_UNSAID, shown(t), as_of)
        for r in replacers[t]:
            r_id = r.term_id
            head = "replacing term %s " % shown(r_id)
            if last[r_id].past(as_of):
                ended.append(head + last[r_id].ended(", ") + tail)
            if r_id in unresolved:
                spread.append(head + "is unresolved on %s" % as_of)
            for stay, _ in stayed[r_id]:
                by_stay.append(head + "is stayed by %s from %s" % (shown(stay.stay_id), stay.starts_on) + tail)
            for v in vacated[r_id]:
                by_vacatur.append(
                    head + "is vacated by %s from %s" % (shown(v.vacatur_id), v.vacated_from) + tail
                )
        return list(dict.fromkeys(own_reasons[t] + ended + spread + by_stay + by_vacatur))

    cells = []
    for term in matter.terms:
        t = term.term_id
        effects = _effects(
            term, as_of, t in in_view, reasons(t), stayed[t], vacated[t], replacers[t], restoring[t], last[t]
        )
        found = sorted(
            (n for n in notices if t in n.term_ids and n.notice_on <= as_of), key=lambda n: n.notice_on
        )
        cells.append(Cell(effects, found))
    return cells


def _effects(term, as_of, in_view, reasons, stays, vacaturs, replacers, restoring, last):
    """Every effect status that applies, in the order of the 4.6 table."""
    found = []
    if not in_view:
        found.append(Effect("no_order_recorded", "no order entry in this column"))
    elif as_of < term.start:
        found.append(Effect("starts_later", "starts later, on %s" % term.start, {"from": str(term.start)}))
    found += [Effect("unresolved", UNRESOLVED + reason) for reason in reasons]
    for stay, until in stays:
        text = "stayed by %s, from %s (entered %s)" % (shown(stay.stay_id), stay.starts_on, stay.entered_on)
        fields = {"stay_id": shown(stay.stay_id), "from": str(stay.starts_on), "entered_on": str(stay.entered_on)}
        if until.day is None:
            text += "; no last day in this column"
            fields["last_day"] = None
        else:
            text += _LAST_DAY + until.stated()
            fields.update(until.fields())
        found.append(Effect("stayed", text, fields))
    for v in vacaturs:
        text = "vacated by %s, from %s (entered %s)" % (shown(v.vacatur_id), v.vacated_from, v.entered_on)
        fields = {
            "vacatur_id": shown(v.vacatur_id),
            "from": str(v.vacated_from),
            "entered_on": str(v.entered_on),
        }
        found.append(Effect("vacated", text, fields))
    if not reasons:
        for r in replacers:
            text = "replaced by %s from %s" % (shown(r.term_id), r.start)
            found.append(Effect("replaced", text, {"replaced_by": [shown(r.term_id)], "from": str(r.start)}))
    if last.past(as_of):
        found.append(Effect("ended", last.ended("; "), last.fields()))
    # Returning here means neither `restored` nor `started` ever stands beside
    # these three. `restored` is listed after any other status found.
    if any(effect.status in ("unresolved", "stayed", "vacated") for effect in found):
        return found
    tail, extra = "", {}
    if last.day is not None:
        tail, extra = _LAST_DAY + last.stated(), last.fields()
    for v in restoring:
        text = "restored from %s by %s" % (v.restores_on, shown(v.vacatur_id))
        fields = {"vacatur_id": shown(v.vacatur_id), "from": str(v.restores_on)}
        found.append(Effect("restored", text + tail, dict(fields, **extra)))
    if not found:
        text = "started %s; no entry in this column changes it on %s" % (term.start, as_of)
        found.append(Effect("started", text + tail, dict({"from": str(term.start)}, **extra)))
    return found
