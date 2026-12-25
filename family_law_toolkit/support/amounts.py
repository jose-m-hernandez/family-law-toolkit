# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Jose Miguel Hernandez
"""Numbers in, numbers out: reading what a person typed, and printing exact results.

Reading: every amount and percent becomes a fractions.Fraction, exactly, or raises InputError.
Printing: a Fraction is rounded once, for display only, half up, from the exact value (reading R4
in docs/derivations/guideline-step-1.md). No float is used anywhere in the calculator.
"""

import re
from fractions import Fraction

MAX_DECIMALS = 2
MAX_WHOLE_DIGITS = 16  # so that a typing slip cannot ask for an endless calculation

# Digits 0-9 with at most one point. Decimal() alone would also take 9_500, 1e4 and digits from
# other scripts, which the help text does not promise and a person is unlikely to have meant.
_PLAIN_NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)\Z")


class InputError(ValueError):
    """An input that cannot be used. It names parameters, never the value that was given.

    `template` holds each parameter as a {field}. str(error) fills in the Python names (a_ndi), for
    a caller of compute(); worded() fills in other names, such as the flags a person typed.
    """

    def __init__(self, template, *names):
        ValueError.__init__(self, template.format(**{name: name for name in names}))
        self.template = template
        self.names = names

    def worded(self, labels):
        """The message with each parameter called what `labels` calls it."""
        return self.template.format(**{name: labels.get(name, name) for name in self.names})


def _refuse(name, problem):
    """An InputError about one parameter, saying what is wrong with it."""
    return InputError("{%s} %s" % (name, problem), name)


def _parse_plain(name, value):
    """A plain number as an exact Fraction."""
    if not isinstance(value, str):
        raise _refuse(name, "must be a decimal string")
    text = value.strip()
    if not _PLAIN_NUMBER.match(text):
        raise _refuse(name, "is not a decimal number")
    whole, _, decimals = text.lstrip("+-").partition(".")
    if len(decimals) > MAX_DECIMALS:
        raise _refuse(name, "has more than %d decimals" % MAX_DECIMALS)
    if len(whole.lstrip("0")) > MAX_WHOLE_DIGITS:
        raise _refuse(name, "is too large")
    return Fraction(text)


def parse_amount(name, value):
    """Dollars, 0 or more."""
    number = _parse_plain(name, value)
    if number < 0:
        raise _refuse(name, "must not be negative")
    return number


def parse_percent(name, value):
    """A percent from 0 to 100, kept as a percent (15 stays 15, not 0.15)."""
    number = _parse_plain(name, value)
    if number < 0 or number > 100:
        raise _refuse(name, "must be between 0 and 100")
    return number


def parse_wage(name, value):
    """An hourly wage, more than 0: the low-income test divides by it."""
    number = _parse_plain(name, value)
    if number <= 0:
        raise _refuse(name, "must be greater than zero")
    return number


def round_to_cents(value):
    """A non-negative exact Fraction of dollars as whole cents, half up."""
    return (200 * value.numerator + value.denominator) // (2 * value.denominator)


def cents_text(cents):
    """Whole cents as dollars and cents: 186941 is 1869.41."""
    return "%d.%02d" % divmod(cents, 100)


def fixed(value, places):
    """An exact Fraction with a fixed number of decimals, rounded half up.

    Halves round away from zero, so a negative value mirrors its positive twin.
    """
    scale = 10 ** places
    numerator = abs(value.numerator) * scale
    denominator = value.denominator
    rounded = (2 * numerator + denominator) // (2 * denominator)
    sign = "-" if value < 0 and rounded else ""
    whole, part = divmod(rounded, scale)
    return "%s%d.%0*d" % (sign, whole, places, part)


def money(value):
    """An exact Fraction as dollars and cents."""
    return fixed(value, 2)


def plain(value, places):
    """Like fixed, with trailing zeros (and a bare point) removed: 15.00 is 15."""
    text = fixed(value, places)
    return text.rstrip("0").rstrip(".") if "." in text else text
