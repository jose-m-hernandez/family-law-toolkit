# The numbers from the law live in one file, checked against the filed text

Date: 2026-12-25

## The rule

> **Every figure the calculator takes from the law is in
> `family_law_toolkit/support/statute.py` and nowhere else in the code.
> `tests/test_statute.py` reads the filed text in `docs/sources/` and fails if the
> two disagree. Each layer of the package imports only the layers below it, and
> `tests/test_console.py` holds the list.**

## Why

The K table, the multipliers for the number of children and the 40 hours by 52
weeks of the low-income threshold sat in the same file as the arithmetic. Only
the worked cases tied them to the statute, and those reach the multipliers for
one to five children. When the section changes, a person should be able to
replace the filed text, see a test fail, and change one short file.

Reading an amount and rounding one for display are in `amounts.py` for the same
reason: the rule "exact until displayed" is easier to check when only one file
rounds.

The minimum wage is not in the file. The person types it, because it changes
every year and the statute does not state it.

## What it does not settle

Where the text is silent, a figure alone does not decide the result. Those
readings (R1 to R13) are in `docs/derivations/`, and this record changes none of
them.
