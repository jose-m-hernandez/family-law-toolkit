# Every tool explains a failure the same way

Date: 2026-12-25

## The rule

> **A run that fails says so on standard error, exits with a non-zero status,
> and never prints a traceback. The message names the flag, file or line, says
> what is wrong with it, and says what to do next. It never repeats an income, a
> cost or a file's text. With `FAMILY_LAW_TOOLKIT_DEBUG=1` in the environment, a
> failure also prints where in the code it happened, and never what the person
> typed.**

## Why

Before this, each of the six tools reported trouble in its own way. On a full
disk or a closed pipe the calculator printed a Python traceback and the week
calendar a Node stack trace, while the fifth-week counter exited 0 with its
output lost. A number typed with a comma was refused without a word about the
comma. A fault inside a PDF tool printed only an exception's type.

A person reading an error here is usually not a programmer, so the message has
to hold the next step. The figures are private, and an error is the text most
likely to be pasted into an issue, so a message says what kind of mistake was
made and does not show the amount.

## How it works

- **One place each.** `family_law_toolkit/console.py` holds the rules for the
  Python tools, and `js/utils/cli.js` for the JavaScript ones.
  `pdf/pdf_common.py` adds the PDF tools' own exit statuses to the first.
- **A fault in the toolkit** is one line that says it is a fault in the toolkit,
  names the file and line, and gives the address to report it.
- **Debug lines** start `debug: `. They give the Python or Node version, the
  type of each error, the system's name for it (such as `ENOSPC`), and one line
  per call. An error's own message is withheld, because Python and Node often put
  the value in it. A path outside the toolkit is cut to its file name, because
  the folders above it can hold a person's name.
- **Ctrl-C** ends a Python tool with one line and status 130, the shell's own
  convention.

The exit statuses each tool already documented are unchanged.

## Four exceptions

- The calculator does print two figures when, after the FC 4061(d) reduction, a
  cost cannot be divided. `docs/specs/add-ons.md` (3.3, row 7) asks for them,
  because the person cannot check that refusal without them.
- The commands that read files print each path as it was typed. A person has to
  see which file is meant. They also repeat an argument they cannot use, such as
  a page number, a font size or a word that belongs to no flag. None of their
  flags takes an income or a cost.
- The fifth-week counter and the week calendar quote what was typed. They take
  only weekdays, years and months.
- The order timeline prints entry ids and unknown field names from the person's
  own file, so that the entry can be found.

## What was rejected

A `--debug` flag on each tool. It would change six sets of help text and two
signed specs, and it could not cover a failure that happens before the flags are
read. An environment variable covers both and is easy to describe once.
