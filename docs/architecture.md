# How the toolkit is built

For a person or an agent about to change the code. What each tool does for its user is in the [README](../README.md); why a rule exists is in [`docs/decisions/`](decisions/).

## The parts

Seven command-line tools. None calls another, none keeps state between runs, and none uses the network.

| Tool | Entry point | Its rules are written in |
|---|---|---|
| Child-support calculator | `family_law_toolkit/support/__main__.py` | `docs/sources/`, `docs/derivations/`, `docs/specs/add-ons.md` |
| Compare two files' text | `family_law_toolkit/compare/__main__.py` | `docs/specs/compare-drafts.md` |
| Order timeline | `family_law_toolkit/timeline/__main__.py` | `docs/specs/order-timeline.md` |
| Fifth-week counter | `js/nth-week.js` | its header and the README |
| Week calendar | `js/week-calendar.js` | its header and the README |
| page-render | `pdf/page-render/page_render.py` | `pdf/page-render/README.md` |
| md-table-pdf | `pdf/md-table-pdf/md_table_pdf.py` | `pdf/md-table-pdf/README.md` |

The first five are the core and need only Python or Node. Anything that needs another package lives under `pdf/`, with its own requirements, tests and CI job.

## The Python package

A module imports only from the lines below its own. `tests/test_console.py` holds the full list of who may import whom, and fails on any other import.

```text
timeline/__main__.py   flags to columns, errors to sentences
timeline/report.py     columns to text or JSON
timeline/status.py     what the entries give for one date
timeline/records.py    reading and checking the file; it uses compare's escaping and size cap

support/__main__.py    flags to inputs, errors to sentences      compare/__main__.py   files to bytes, errors to sentences
support/report.py      results to report lines                   compare/report.py     entries to report lines
support/additional.py  splitting costs (FC 4061, 4062)           compare/differences.py  what counts as a difference
support/guideline.py   the formula and allocation (FC 4055)
support/amounts.py     text to exact numbers, numbers to text
support/statute.py     the figures printed in the law

console.py             writing output, reporting a failure       pages.py              60-line pages with an identity line
```

Three habits hold it together:

- **Arithmetic never prints, and printing never calculates.** `guideline.compute()` and `additional.compute_additional()` return frozen results. `report.render_report()` (text) and `report.render_markdown()` (`--format markdown`) are the only ways to make a report; they print one list of lines, and neither has an option that drops the label or the notes.
- **Numbers are exact until they are shown.** Every amount is a `fractions.Fraction`. Rounding is done once, for display, half up. No float is used in the calculator.
- **The arithmetic does not know about flags.** `compute()` raises `InputError`, which names its own parameters. `__main__.py` puts the flag names in.

## The JavaScript tools

`js/utils/cli.js` runs both: the label on standard error, the flags, the output, and what is said when something fails. Each tool gives it four things: a name, `help()`, `parse(args)` and `report(settings)`. `js/utils/date.js` does the calendar arithmetic in UTC, so a date is the same in every time zone.

The two tools must agree on what a numbered week is. Week 5 exists in `js/week-calendar.js` exactly when `js/nth-week.js` finds a fifth weekday, and a test compares them.

## The PDF tools

Each is one script. `pdf/pdf_common.py` finds poppler, checks for the Python packages and turns a failure into an exit status.

Both are built to refuse rather than to guess. page-render draws each page in two ways and compares the images. md-table-pdf reads its own PDF back and looks for every cell. Both write to a temporary place first, so a failed run leaves none of its own files behind.

Unlike the core, they depend on the computer:

- **poppler:** the version decides the exact pixels, so an image's sha256 can differ between computers.
- **The font:** Arial on macOS, Liberation Sans on Linux. A character that only one of them has is a character that only one computer can print.

CI runs their tests on Linux only, so run them yourself on macOS after a change to either tool.

## When a run fails

The rule for all seven is in [`2026-12-25-every-tool-explains-a-failure-the-same-way.md`](decisions/2026-12-25-every-tool-explains-a-failure-the-same-way.md). In the code:

| You want to | Do this |
|---|---|
| Refuse an input to `compute()` | raise `InputError` from `support/amounts.py`, with a `hint` that says what to do |
| Refuse a command line | raise `console.UsageError`; it adds the pointer to `--help` |
| Stop for another reason | raise `console.CommandError`, in whole sentences |
| Stop a PDF tool | raise `ToolError(status, message)` from `pdf/pdf_common.py` |
| Refuse a JavaScript command line | return `{ error: 'sentence' }` from `parse` |
| Print a result | `console.write("stdout", text)`, never `print()`, so that lost output is seen |

Let anything unexpected rise. `run_command`, `run_tool` and `runCli` catch it once, at the top, and report it with its place in the code. Do not put an amount or a file's text in a message.

| Exit status | Calculator | Compare | Order timeline | JavaScript tools | page-render | md-table-pdf |
|---|---|---|---|---|---|---|
| 0 | report printed | files identical | timeline printed | result printed | images written | PDF written |
| 1 | not used | files differ | not used | could not run | not used | not used |
| 2 | could not run | could not run | could not run | not used | usage, input, pypdf or poppler | usage or input |
| 3 | not used | not used | not used | not used | page numbers | malformed table |
| 4 | not used | not used | not used | not used | output folder | output file |
| 5 | not used | not used | not used | not used | a check failed, or a fault | no font or package, a check failed, or a fault |

Ctrl-C gives 130 in the Python tools. In the JavaScript tools, Node ends the run itself.

To see where a run stopped, set `FAMILY_LAW_TOOLKIT_DEBUG=1`:

    FAMILY_LAW_TOOLKIT_DEBUG=1 python3 -m family_law_toolkit.compare --old none.txt --new none.txt

## When the law changes

1. File the new text in `docs/sources/` and update its hashes, as `docs/sources/README.md` describes. `tests/test_sources.py` checks them.
2. Run `tests/test_statute.py`. It fails on each figure that no longer matches. Change `support/statute.py` until it passes.
3. If the wording around a figure changed, the arithmetic may have to change too. No test can tell you that, so read the section against the readings in `docs/derivations/`. A question about what the text means is for a lawyer.
4. Work the cases again by hand in `docs/derivations/`, then put the new results in `tests/golden/`. Never copy a result out of the calculator.

## How the tests are built

- **Golden cases** in `tests/golden/` come from the hand derivations, not from the code. `tests/test_derivations.py` runs the printed working again, without the toolkit.
- **Specs are read by the tests.** `tests/test_compare_report.py` takes the fixed lines from the compare spec, and `tests/test_readme_examples.py` runs the README's examples, so neither can drift from the program.
- **Every example is invented.** Use Parent A, Parent B and made-up amounts.
- **A bug fix starts with a test that fails without it.**

Run the suites separately, or in parallel:

    python3 -m unittest discover -s tests -t . -v
    node --test --test-reporter=tap "js/**/*.test.js"

The PDF suites need the optional packages; the README's Development section says how to run them. A test that cannot run on a computer is skipped and says why.
