# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Jose Miguel Hernandez
"""The timeline as text or JSON (spec docs/specs/order-timeline.md, section 5).

Both take the date, the checked Matter and the two columns from status.evaluate,
and return the whole output with its final LF.
"""

import json
import textwrap

from family_law_toolkit.timeline.records import shown

EDUCATIONAL_LINE = "Educational; not legal advice."
_NAME_WIDTH = 11
_CELL_WIDTH = 40
_HEAD_WIDTH = 100
# A wrapped head is person text. Rows of the table start with no space, 2 or 11
# (the row name column), so a further line indented by 4 cannot pass for one.
_HEAD_INDENT = " " * 4
# 5.2: the order of an effect's fields after `status`; `detail` is added last.
_FIELDS = ("stay_id", "vacatur_id", "replaced_by", "from", "last_day", "entered_on", "end_id", "end_entered_on")


def _wrap(text, width, indent=""):
    """At spaces and never at a hyphen; only a word too long for a line is split.
    `indent` starts every line after the first and counts toward `width`."""
    return textwrap.wrap(text, width=width, subsequent_indent=indent, break_on_hyphens=False)


def _counts(matter):
    return {
        "orders": matter.order_count,
        "notices": len(matter.notices),
        "stays": len(matter.stays),
        "vacaturs": len(matter.vacaturs),
        "ends": len(matter.ends),
    }


def _count_words(matter):
    words = ("order", "notice", "stay", "vacatur", "later end")
    return ", ".join(
        "{:,} {}{}".format(number, word, "" if number == 1 else "s")
        for word, number in zip(words, _counts(matter).values())
    )


def _effect_lines(cell, same_reason):
    lines = []
    for number, effect in enumerate(cell.effects):
        text = effect.text
        if same_reason and effect.status == "unresolved":
            text = "UNRESOLVED: same reason"
        lines += _wrap(text if number == 0 else "also " + text, _CELL_WIDTH)
    return lines


def _notice_text(notice):
    if notice.entered_on is None:
        return "notice %s (no entry date typed)" % notice.notice_on
    return "notice %s (entered %s)" % (notice.notice_on, notice.entered_on)


def _notice_lines(cell, as_of):
    texts = [_notice_text(notice) for notice in cell.notices]
    if len(texts) > 1:
        texts[0] += "; earliest date typed"
    if not texts:
        texts = ["no notice entry in this column for %s" % as_of]
    return [line for text in texts for line in _wrap(text, _CELL_WIDTH)]


def _row(name, left, right):
    return ("%s| %s | %s" % (name.ljust(_NAME_WIDTH), left.ljust(_CELL_WIDTH), right)).rstrip()


def _rows(name, left, right):
    """The table lines for one row: the two columns side by side."""
    height = max(len(left), len(right))
    left = left + [""] * (height - len(left))
    right = right + [""] * (height - len(right))
    return [_row(name if i == 0 else "", left[i], right[i]) for i in range(height)]


def render_text(as_of, matter, left, right):
    lines = [
        "Order timeline as of %s" % as_of,
        EDUCATIONAL_LINE,
        "Records read: %s. Refused: none." % _count_words(matter),
    ]
    for term, before, after in zip(matter.terms, left, right):
        head = "Order %s, term %s: %s" % (shown(term.order_id), shown(term.term_id), shown(term.label))
        lines.append("")
        lines += _wrap(head.rstrip(), _HEAD_WIDTH, _HEAD_INDENT)
        lines.append(_row("", "Entries dated on or before %s" % as_of, "All entries in this file"))
        # 5.1 speaks of one reason, so cells with several print all of them.
        same = len(before.reasons()) == 1 and before.reasons() == after.reasons()
        lines += _rows("  Effect", _effect_lines(before, False), _effect_lines(after, same))
        lines += _rows("  Notice", _notice_lines(before, as_of), _notice_lines(after, as_of))
    return "\n".join(lines) + "\n"


def _effect_json(cell):
    """The fields carry the first status; `detail` holds every UNRESOLVED reason,
    then each further status."""
    first = cell.effects[0]
    fields = dict(first.fields)
    if first.status == "replaced":
        fields["replaced_by"] = [i for e in cell.effects if e.status == "replaced" for i in e.fields["replaced_by"]]
    out = {"status": first.status}
    out.update((key, fields[key]) for key in _FIELDS if key in fields)
    # On every effect, so a reader can ask for the key without testing for it.
    out["earlier_end"] = fields.get("earlier_end")
    detail = cell.reasons() + [e.text for e in cell.effects[1:] if e.status != "unresolved"]
    if detail:
        out["detail"] = detail
    return out


def _notice_json(cell):
    if not cell.notices:
        return {"status": "no_notice_entry"}
    entries = [
        {
            "notice_id": shown(notice.notice_id),
            "notice_on": str(notice.notice_on),
            "entered_on": None if notice.entered_on is None else str(notice.entered_on),
        }
        for notice in cell.notices
    ]
    return {"status": "notice_recorded", "entries": entries}


def dumps(value):
    return json.dumps(value, ensure_ascii=False) + "\n"


def render_json(as_of, matter, left, right):
    rows = [
        {
            "order_id": shown(term.order_id),
            "term_id": shown(term.term_id),
            "on_or_before": {"effect": _effect_json(before), "notice": _notice_json(before)},
            "all_entries": {"effect": _effect_json(after), "notice": _notice_json(after)},
        }
        for term, before, after in zip(matter.terms, left, right)
    ]
    return dumps({"label": EDUCATIONAL_LINE, "as_of": str(as_of), "counts": _counts(matter), "rows": rows})
