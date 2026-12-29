# family-law-toolkit

Command-line tools for people working with California family-law documents: a parent handling their own case, or someone helping one, who can type a command in a terminal. They do arithmetic, compare text, count weeks and show what the entries you typed about your orders say for one date. They do not give advice, and they do not say what a court will order.
Educational; not legal advice; not certified for court filing; consult counsel. This tool is educational and is not a substitute for the advice of an attorney.

California Family Code section 3830(a) bars a court from using computer software to assist in determining child or spousal support unless the software conforms to Judicial Council rules of court. This toolkit is not certified.

The figures in this excerpt are invented. The example is for three children. It is part of the `--format markdown` report of the support calculator, and shows the formula amount only, which a court may set differently. The [full report](#the-report-in-markdown) is further down.

| Line | Value | Section |
|---|---|---|
| Total net disposable income, TN | 13000.00 | FC 4055(b)(1)(E) |
| K | 0.247604 | FC 4055(b)(3) |
| Formula result, CS = K[HN - (H%)(TN)] | 1869.41 | FC 4055(a) |
| Children multiplier | 2 | FC 4055(b)(4) |
| Paying parent | Parent A | FC 4055(b)(5) |
| Support amount | 3738.82 | FC 4055(a), (b)(4) |

Version 0.2.0. There are seven tools:

| To do this | Use | You need |
|---|---|---|
| Work out guideline child support from figures you type | [Child-support calculator](#child-support-calculator) | Python 3.9 or later |
| List the differences between two versions of a text | [Compare two files' text](#comparing-two-files-text) | Python 3.9 or later |
| See what the entries you typed about your orders say for one date | [Order timeline](#order-timeline) | Python 3.9 or later |
| Find the months that have five of a weekday | [Fifth-week counter](#counting-fifth-weeks) | Node.js 22 or later |
| Number the weeks of a month | [Week calendar](#numbering-the-weeks-of-a-month) | Node.js 22 or later |
| Turn PDF pages into images (optional) | [page-render](#pdf-tools-optional) | Python, pypdf and poppler |
| Turn Markdown tables into a PDF (optional) | [md-table-pdf](#pdf-tools-optional) | Python, reportlab, pypdf and a font |

- If a command stops: [When something goes wrong](#when-something-goes-wrong)
- What changes, and when: [CHANGELOG.md](CHANGELOG.md)
- How it is built, for anyone changing it: [docs/architecture.md](docs/architecture.md)

## Running it

Needs Python 3.9 or later, or Node.js 22 or later for the two JavaScript tools, and nothing else to install. Only the optional PDF tools need more, and [their section](#pdf-tools-optional) says what.

Get the files first. With git:

    git clone https://github.com/jose-m-hernandez/family-law-toolkit.git
    cd family-law-toolkit

Without git, open <https://github.com/jose-m-hernandez/family-law-toolkit>, choose **Code**, then **Download ZIP**, unpack it, and open a terminal in the folder it makes. There is nothing to build.

Run every command on this page from the repository root, the folder that contains `family_law_toolkit/`. The Python tools start with `python3`, the JavaScript ones with `node`. Add `--help` to any of them to see what each flag means.

Every name, date and amount on this page is invented.

## Child-support calculator

It works out the guideline formula of California Family Code (FC) section 4055 on the monthly figures you type, and prints each step.

    python3 -m family_law_toolkit.support --a-ndi 9500.00 --b-ndi 3500.00 --a-time-percent 15 --children 3 --minimum-wage-hourly 21.00

| Flag | What to type |
|---|---|
| `--a-ndi`, `--b-ndi` | Each parent's monthly net disposable income. The tool never works out tax or deductions. |
| `--a-time-percent` | Parent A's share of time, from 0 to 100. If it differs from child to child, repeat the flag once per child: `--a-time-percent 30 --a-time-percent 40 --children 2`. |
| `--children` | How many children, from 1 to 10. |
| `--minimum-wage-hourly` | The state minimum wage per hour. The low-income test uses it. |
| `--same-time-sharing-arrangement` | Optional: `yes` or `no`. With `yes` and two or more children, the report also divides the support by child. |
| `--format` | Optional: `text` (the default) or `markdown`. See [below](#the-report-in-markdown). |

"Parent A" and "Parent B" are labels. Use the same one for the same parent in every flag. Write amounts as plain numbers, such as `9500.00`, with no comma or dollar sign.

With the numbers above, the report reads:

    family-law-toolkit v0.2.0 — not certified for court filing; not affiliated with DissoMaster or XSpouse

    Guideline child support (California Family Code section 4055)
    Amounts are monthly dollars, rounded to the nearest cent (halves round up).
    This uses California Family Code sections 4055, 4061 and 4062 as operative September 1, 2024. It does not compute support under earlier or later versions of those sections.

    Inputs as given
      Parent A net disposable income: 9500.00
      Parent B net disposable income: 3500.00
      Parent A's share of time: 15%
      Number of children: 3
      Hourly state minimum wage used (Lab. Code 1182.12): 21.00

    Formula
      Total net disposable income, TN (FC 4055(b)(1)(E)): 13000.00
      High earner (FC 4055(b)(1)(C)): Parent A
      High earner's share of time, H% (FC 4055(b)(1)(D)): 15%
      K table row (FC 4055(b)(3)): 4
      K (FC 4055(b)(3)): 0.247604
      HN, the high earner's net disposable income: 9500.00
      Formula result, CS = K[HN - (H%)(TN)] (FC 4055(a)): 1869.41
      Children multiplier (FC 4055(b)(4)): 2
      CS times multiplier (FC 4055(b)(4)): 3738.82
      Paying parent (FC 4055(b)(5)): Parent A
      Support amount (FC 4055(a), (b)(4)): 3738.82
      This is the formula amount only. The formula amount is presumed correct, but a court may order a different amount for reasons listed in Family Code section 4057(b), such as an agreement between the parents or special circumstances. This report does not consider any of them.

    Low-income adjustment (FC 4055(b)(7); range under FC 4055(c))
      Threshold (FC 4055(b)(7)): 3640.00 = hourly minimum wage x 40 x 52 / 12
      The paying parent's net disposable income is not less than the threshold, so the low-income adjustment does not apply (FC 4055(b)(7)).

    Additional child support (FC 4062)
      No additional child support costs were entered. This report does not say that none apply.

    You enter net disposable income yourself. This version does not work it out from deductions (FC 4059).
    You enter the share of time yourself. The default-proceeding rule (FC 4055(b)(6)) is not applied.
    The per-child allocation (FC 4055(b)(8)) is shown only if you add --same-time-sharing-arrangement yes. It does not apply when the children have different time-sharing arrangements.

    California Family Code section 3830(a) bars a court from using computer software to assist in determining child or spousal support unless the software conforms to Judicial Council rules of court. This toolkit is not certified.

    This report is arithmetic on the figures you entered. It is not legal advice and is not a substitute for the advice of an attorney.

The 21.00 in this example is made up. For a real calculation use the California state minimum wage for the date you are calculating for, from the Department of Industrial Relations (dir.ca.gov). Section 4055(b)(7) uses the state rate set under Labor Code section 1182.12, not a higher city or county rate.

Limits:

- This uses California Family Code sections 4055, 4061 and 4062 as operative September 1, 2024. It does not compute support under earlier or later versions of those sections.
- You enter net disposable income yourself. This version does not work it out from deductions (FC 4059).
- You type the share of time. The default-proceeding rule (FC 4055(b)(6)) is not applied.
- The per-child allocation is shown only with `--same-time-sharing-arrangement yes`, only with two or more children, and only when all the children share one arrangement. Different shares for different children together with that flag is an error, which exits with status 2 and prints nothing on standard output.
- It is arithmetic on the figures you enter. It is not legal advice.

For help working out the figures for your own case, you can ask a lawyer, your court's self-help center, or its family law facilitator.

### The report in Markdown

`--format markdown` prints the same report in Markdown, with the figures in tables. The numbers are invented; for the 21.00 wage, see the note under the first example, near the top of this page.

> $ python3 -m family_law_toolkit.support --a-ndi 9500.00 --b-ndi 3500.00 --a-time-percent 15 --children 3 --minimum-wage-hourly 21.00 --format markdown
>
> family-law-toolkit v0.2.0 — not certified for court filing; not affiliated with DissoMaster or XSpouse
>
> **Guideline child support (California Family Code section 4055)**
>
> Amounts are monthly dollars, rounded to the nearest cent (halves round up).
>
> This uses California Family Code sections 4055, 4061 and 4062 as operative September 1, 2024. It does not compute support under earlier or later versions of those sections.
>
> **Inputs as given**
>
> | Line | Value | Section |
> |---|---|---|
> | Parent A net disposable income | 9500.00 |  |
> | Parent B net disposable income | 3500.00 |  |
> | Parent A's share of time | 15% |  |
> | Number of children | 3 |  |
> | Hourly state minimum wage used | 21.00 | Lab. Code 1182.12 |
>
> **Formula**
>
> | Line | Value | Section |
> |---|---|---|
> | Total net disposable income, TN | 13000.00 | FC 4055(b)(1)(E) |
> | High earner | Parent A | FC 4055(b)(1)(C) |
> | High earner's share of time, H% | 15% | FC 4055(b)(1)(D) |
> | K table row | 4 | FC 4055(b)(3) |
> | K | 0.247604 | FC 4055(b)(3) |
> | HN, the high earner's net disposable income | 9500.00 |  |
> | Formula result, CS = K[HN - (H%)(TN)] | 1869.41 | FC 4055(a) |
> | Children multiplier | 2 | FC 4055(b)(4) |
> | CS times multiplier | 3738.82 | FC 4055(b)(4) |
> | Paying parent | Parent A | FC 4055(b)(5) |
> | Support amount | 3738.82 | FC 4055(a), (b)(4) |
>
> This is the formula amount only. The formula amount is presumed correct, but a court may order a different amount for reasons listed in Family Code section 4057(b), such as an agreement between the parents or special circumstances. This report does not consider any of them.
>
> **Low-income adjustment (FC 4055(b)(7); range under FC 4055(c))**
>
> | Line | Value | Section |
> |---|---|---|
> | Threshold | 3640.00 = hourly minimum wage x 40 x 52 / 12 | FC 4055(b)(7) |
>
> The paying parent's net disposable income is not less than the threshold, so the low-income adjustment does not apply (FC 4055(b)(7)).
>
> **Additional child support (FC 4062)**
>
> No additional child support costs were entered. This report does not say that none apply.
>
> You enter net disposable income yourself. This version does not work it out from deductions (FC 4059).
>
> You enter the share of time yourself. The default-proceeding rule (FC 4055(b)(6)) is not applied.
>
> The per-child allocation (FC 4055(b)(8)) is shown only if you add --same-time-sharing-arrangement yes. It does not apply when the children have different time-sharing arrangements.
>
> California Family Code section 3830(a) bars a court from using computer software to assist in determining child or spousal support unless the software conforms to Judicial Council rules of court. This toolkit is not certified.
>
> This report is arithmetic on the figures you entered. It is not legal advice and is not a substitute for the advice of an attorney.

### Adding costs on top of guideline support

Five more optional flags divide a monthly cost between the parents. Two are the costs that FC 4062(a) names:

- `--childcare-monthly AMOUNT` is the monthly childcare cost (FC 4062(a)(1)).
- `--uninsured-health-monthly AMOUNT` is the monthly uninsured health care cost for the children (FC 4062(a)(2)).

With a cost, say how to divide it, in one of two ways:

- `--a-adjusted-ndi AMOUNT` and `--b-adjusted-ndi AMOUNT`, together: each parent's net disposable income as you worked it out after any spousal-support adjustment, not reduced for child support. The report takes the support it printed from the paying parent's figure (FC 4061(d)) and divides the costs in proportion to the two figures (FC 4061(a), (b)(2)).
- `--a-cost-share-percent PERCENT`: Parent A's share of the costs, if you choose the split yourself.

The numbers are invented (for the 21.00 wage, see the note under the first example, near the top of this page):

    $ python3 -m family_law_toolkit.support --a-ndi 5000.00 --b-ndi 3000.00 --a-time-percent 20 --children 1 --minimum-wage-hourly 21.00 --childcare-monthly 600.00 --uninsured-health-monthly 120.00 --a-adjusted-ndi 5000.00 --b-adjusted-ndi 3000.00

The additional-costs part of the report reads:

    Additional child support (FC 4062), split under FC 4061
      Costs you entered, monthly:
        Childcare costs related to employment or to reasonably necessary education or training for employment skills (FC 4062(a)(1)): 600.00
        The reasonable uninsured health care costs for the children (FC 4062(a)(2)): 120.00
        Total: 720.00
      Net disposable income figures used (you entered them; this report did not adjust them):
        Parent A, as you entered it: 5000.00
        Parent B, as you entered it: 3000.00
      Basic support is taken first (FC 4061(b)(1)); then the paying parent's figure is reduced by it (FC 4061(d)):
        Parent A, the paying parent in this report: 5000.00 - 1020.00 = 3980.00
        Parent B is not increased by support received: 3000.00
      Split in proportion to those figures (FC 4061(a), (b)(2)):
        Parent A: 3980.00 / 6980.00 = 57.02%: 410.54
        Parent B: 3000.00 / 6980.00 = 42.98%: 309.46

The tool never works out income and never says which costs count, whether a cost is actually incurred or reasonable, or what any court will order. For those questions you can ask a lawyer, your court's self-help center, or its family law facilitator.

## Comparing two files' text

It lists the differences between two UTF-8 plain-text or Markdown files, up to 200,000 bytes each, so that you can read each one for yourself. It does not read PDF or Word files.

    python3 -m family_law_toolkit.compare --old docs/examples/letter-a.txt --new docs/examples/letter-b.txt

"Old" and "new" are only labels you choose. The report gives each file's path, size and sha256, then the differences by paragraph and by word. Differences in spacing, line ends, and hidden or look-alike characters are listed on their own.

The exit status is 0 when the two files are identical byte for byte, 1 when they differ, and 2 when the comparison could not run.

For the two example letters, the exit status is 1 and the report is:

    family-law-toolkit v0.2.0 — not certified for court filing

    Comparison of two text files
    Educational; not legal advice; not certified for court filing; consult counsel. This tool is educational and is not a substitute for the advice of an attorney.

    Files
      Old (--old): docs/examples/letter-a.txt
        221 bytes; 9 lines; 5 paragraphs; byte-order mark: no; line ends: LF
        sha256: e4f6d53f8e50e7baa65ea5f721b287dafeec48d533e05fd5004ef2656f85abfa
      New (--new): docs/examples/letter-b.txt
        266 bytes; 11 lines; 6 paragraphs; byte-order mark: no; line ends: LF
        sha256: eef36822750724a401f7b8530690221bbf72dc1d935c1611c01ad6827be41754

    Result: the files differ. Differs 2, only in old 0, only in new 0, spacing 0, hidden or look-alike characters 0, file 0.

    Differences
      1. Differs: old file paragraph 2, file line 3; new file paragraph 2, file line 3
         old: The community hall will be open on Saturday morning for the seed
           swap.
         new: The community hall will be open on Sunday morning for the seed swap.
         - old file line 3, new file line 3: old "Saturday", new "Sunday", after
           "be open on"
      2. Differs: old file paragraph 4, file line 7; new file paragraphs 4-5, file lines 7-9
         old: We will meet again on the first Friday of next month.
         new: We will meet again on the first Monday of next month.
         new: Tea and biscuits will be offered at the door.
         - old file line 7, new file line 7: old "Friday", new "Monday", after "on
           the first"
         - new file line 9: only in new (paragraph break) "Tea and biscuits will
           be offered at the door.", after "of next month."

    Notes
      This report lists differences in the text of the two files. It does not say
      whether any difference matters.
      It reads both files as plain text. Fonts, bold, italics, page layout,
      checked boxes and form fields are not compared, and Markdown markup is read
      as ordinary characters.
      Moves are not tracked: a paragraph that moved, or the paragraphs it moved
      past, may be listed as only in old at one place and only in new at another.
      "Old" and "new" are the labels you gave. This tool does not check which file
      is older, who changed either file, when, or whether either was filed or
      served.
      This report can repeat text from both files and prints their paths as you
      typed them. Keep it as private as the files.
      Paragraph and line numbers in this report count the paragraphs and lines of
      each file as saved (lines end at LF, CR or CRLF). They are not the paper's
      own numbered paragraphs, or the page and line numbers of a printed or filed
      copy.
      Spacing and hidden or look-alike characters are not compared inside a
      Differs entry. Blank lines are not compared at, just before or just after a
      Differs, Only in old or Only in new entry, except at the end of a file. When
      both files use the same kinds of line end and their text differs elsewhere,
      where the line ends sit is not compared.
      If a file was made from a PDF or a form, checked boxes, form fields, stamps
      and signatures may be missing from it. This report covers only the text in
      the two files.

It found two differences: one changed word ("Saturday" and "Sunday"), and one changed day ("the first Friday" and "the first Monday") followed by a paragraph that is only in the new letter.

What it does not do:

- It does not say whether any difference matters. For what one means for your own case, you can ask a lawyer, your court's self-help center, or its family law facilitator.
- It does not compare fonts, bold, italics, layout, checked boxes or form fields. A file made from a PDF or a form may lack them, along with stamps and signatures.
- It does not track moves. A paragraph that moved, or the ones it moved past, may be listed as only in old at one place and only in new at another.
- It does not know which file is older, who wrote either one, or whether either is the copy a court or another person holds.
- Its paragraph and line numbers count each file as saved, not the numbers printed in the document.
- It does not compare spacing or hidden characters inside a "Differs" entry, or blank lines beside an entry, except at the end of a file. When both files use the same kinds of line end and their text differs elsewhere, it does not compare where the line ends sit.
- In a very long entry it may leave out the detail. The entry then has a line that begins "Detail not shown".
- It stops with exit status 2 when more than 250,000 pairs of paragraphs would have to be compared (for example, more than 500 in each file between the first difference and the last). Few of them need to differ. Split both files at the same place and compare the parts.

The report can repeat text from both files and prints their paths as you typed them. Keep it as private as the files.

## Order timeline

This command takes the entries you type about the orders in one matter (orders and their terms, notices, stays, vacaturs and later ends) and one date. For each term it shows two columns: what the entries dated on or before that date say, and what every entry in your file says. Each column gives the term's status on that date and the notice entries for it.

From the repository root, on the invented records in `docs/examples/orders.json`:

    python3 -m family_law_toolkit.timeline --orders docs/examples/orders.json --as-of 2026-04-20

It prints:

    Order timeline as of 2026-04-20
    Educational; not legal advice.
    Records read: 2 orders, 2 notices, 1 stay, 1 vacatur, 0 later ends. Refused: none.

    Order A, term A-1: Exchange at 5:00 p.m. on Fridays
               | Entries dated on or before 2026-04-20    | All entries in this file
      Effect   | started 2026-02-01; no entry in this     | stayed by S-1, from 2026-04-10 (entered
               | column changes it on 2026-04-20          | 2026-05-04); no last day in this column
      Notice   | notice 2026-01-25 (entered 2026-01-26)   | notice 2026-01-25 (entered 2026-01-26)

    Order A, term A-2: Parent A pays 100.00 per month
               | Entries dated on or before 2026-04-20    | All entries in this file
      Effect   | replaced by B-1 from 2026-04-01          | replaced by B-1 from 2026-04-01
      Notice   | notice 2026-01-25 (entered 2026-01-26)   | notice 2026-01-25 (entered 2026-01-26)

    Order B, term B-1: Parent B pays 120.00 per month
               | Entries dated on or before 2026-04-20    | All entries in this file
      Effect   | started 2026-04-01; no entry in this     | started 2026-04-01; no entry in this
               | column changes it on 2026-04-20          | column changes it on 2026-04-20
      Notice   | no notice entry in this column for       | notice 2026-03-14 (entered 2026-05-20)
               | 2026-04-20                               |

Add `--format json` for the same rows as one JSON object, and `--help` to see which date to type for an entry. The file is UTF-8 JSON of up to 200,000 bytes; `docs/examples/orders.json` shows its shape, and [docs/specs/order-timeline.md](docs/specs/order-timeline.md) gives every field. Exit status 0 means a timeline was printed; 2 means it was not produced, with one line on standard error saying why. One record the command cannot take refuses the whole run.

What it does not do:

- It does not say whether an order was followed, whether a notice was enough, or what you should do.
- It does not read PDF, Word, scanned or handwritten orders. You type each entry.
- It does not work out one date from another: no deadlines, business days or holidays.
- It carries no state's rule. It says what your entries say, with the dates you typed, and cannot check them against any court record.
- It does not choose between two orders that overlap. Only a term that a later term names is shown as replaced.
- It does not say whether an order is in force or can be enforced. An order or event you did not type is not in it.

Your file and the output hold what you typed. Keep them as private as your papers.

For help with what a date or a status means for your own case, you can ask a lawyer, your court's self-help center, or its family law facilitator.

## Counting fifth weeks

Every month has at least four of each weekday, and some have a fifth. That matters when something is arranged by the week of the month, such as a class on the fifth Tuesday, because the fifth exists only in some months, and which ones changes every year.

This command lists them. Choose a weekday and a range of years, and it prints every date that is the fifth of that weekday in its month, a count for each year, and a summary. It counts calendar dates only. It does not read an order, build a schedule, or say who has which weekend.

    node js/nth-week.js --anchor Tuesday --start 2031 --end 2031

On standard output (the first line is empty):

    5th week counter (weeks numbered from the first week that contains the anchor weekday)
    Range: 2031–2031
    Definition: Week 1 is the first week that contains a Tuesday. A month has a "5th week" if it contains 5 Tuesdays.
    Showing dates and per-year summary.
    2031-04-29
    2031-07-29
    2031-09-30
    2031-12-30
    Year 2031: 4 months
    Tuesday (2) → Months with a 5th week (first week contains Tuesday): 4 (between 2031 and 2031).
    Summary for Tuesday: total months=4, years=1, avg/year=4.00, median/year=4, min/year=4, max/year=4

| Flag | What to type |
|---|---|
| `--anchor` | A weekday name, such as `Tuesday` or `Tue`, or several with commas between them. Give this or `--weekday`. |
| `--weekday` | The same as a number: 0 is Sunday, 1 is Monday, up to 6 for Saturday. `--weekday 2` is the same as `--anchor Tuesday`. |
| `--start` | The first year. Without it, this year. |
| `--end` | The last year. Without it, 18 years after the first. |
| `--list`, `--per-year` | Accepted, and change nothing: the dates and the yearly counts are always printed. |

- With more than one weekday, each is counted on its own, with its own dates and summary. One given twice is counted once.
- Years are whole numbers from 1583 to 9999, at most 1000 of them in a run. Every date follows today's Gregorian calendar, also for years before a country adopted it.
- A date prints the same on a computer in any time zone.

## Numbering the weeks of a month

A schedule or an order might say that something happens in "the second week" of the month, or in weeks 1 and 3. Which dates those are depends on which week counts as week 1, and an order may or may not say.

This command numbers the weeks from the weekday you choose. Weeks run Sunday to Saturday, and week 1 is the one that contains the month's first Thursday, if you chose `Thursday`. A month has 4 or 5 numbered weeks, and it has a week 5 exactly when the counter above finds a fifth one of that weekday. It does not read an order, decide which weekday an order counts from, or say who has which day.

    node js/week-calendar.js <year> <month> --anchor <weekday> [--day <weekdays>] [--grid]

For example:

    node js/week-calendar.js 2031 4 --anchor Thursday --grid

It prints:

    Weeks of April 2031, numbered from the first week that contains a Thursday
    Each week runs Sunday to Saturday.

    Week 1: Sun Mar 30 2031 - Sat Apr 05 2031
    Week 2: Sun Apr 06 2031 - Sat Apr 12 2031
    Week 3: Sun Apr 13 2031 - Sat Apr 19 2031
    Week 4: Sun Apr 20 2031 - Sat Apr 26 2031

    April 2031 has 4 Thursdays, so it has 4 numbered weeks.
    Days of April 2031 before week 1: none.
    Days of April 2031 after week 4: Sun Apr 27 2031 - Wed Apr 30 2031.

    April 2031
           Sun Mon Tue Wed Thu Fri Sat
    Week 1           1   2   3   4   5
    Week 2   6   7   8   9  10  11  12
    Week 3  13  14  15  16  17  18  19
    Week 4  20  21  22  23  24  25  26
            27  28  29  30

Week 1 can start in the month before, as it does here.

| Argument | What to type |
|---|---|
| year, month | A whole year from 1583 to 9999, then a month from 1 (January) to 12 (December). |
| `--anchor` | Required: the weekday that week 1 must contain, such as `Thursday` or `Thu`. |
| `--day` | Weekday names with commas between them, such as `Monday,Saturday`. Prints each one's date in every week, Sunday first. A Saturday and the Sunday after it are in different weeks. |
| `--grid` | Adds the month as a grid. Days outside the numbered weeks sit on rows with no number. |
| `--help` | Shows all of this. It names the file `week-calendar.js`; from the repository root the path is `js/week-calendar.js`. |

A date prints the same on a computer in any time zone. Like the counter above, the command writes one line to standard error before anything else, on every run: `Educational; not legal advice; not certified for court filing; consult counsel. This tool is educational and is not a substitute for the advice of an attorney.`

## PDF tools (optional)

page-render draws chosen pages of a PDF, such as a scan, as PNG images, so they can be read and cited. md-table-pdf turns the tables of a Markdown file into a landscape US Letter PDF. Neither says what a page or a table means for your case.

Both run on macOS and Linux. They need more than Python:

- **Two Python packages,** pypdf and reportlab, at the versions in `pdf/requirements.txt`. Install them in a virtual environment outside the repository, as shown just below, and run both tools with that environment's `python`.
- **Poppler,** for page-render and for the tests of both. On a Mac with Homebrew: `brew install poppler`. On Debian or Ubuntu: `sudo apt install poppler-utils`.
- **A font,** for md-table-pdf: Arial, which macOS has, or Liberation Sans. On Debian or Ubuntu: `sudo apt install fonts-liberation`.

Make the virtual environment. The commands on this page reuse the folder name `OUT`:

    OUT=$(mktemp -d)
    python3 -m venv "$OUT/venv"
    "$OUT/venv/bin/python" -m pip install -r pdf/requirements.txt

Then turn a Markdown file into a PDF. This one is kept in the repository and holds a heading, a paragraph and a small table:

    "$OUT/venv/bin/python" pdf/md-table-pdf/md_table_pdf.py docs/examples/table.md -o "$OUT/table.pdf"

It prints the full path of the PDF, and then:

    1 tables, 3 body rows, 1 pages

It does not replace a PDF that is already there unless you give `--overwrite`.

And draw page 1 of that PDF as an image:

    "$OUT/venv/bin/python" pdf/page-render/page_render.py "$OUT/table.pdf" --pages 1 -o "$OUT/pages"

It writes `table-p0001.png`, `manifest.tsv` and `contact_sheet.html` into the folder, and prints where they are. It also prints one warning, which does not change the exit status:

    page_render: warning: page 1: text differ between pypdf and poppler

The two programs only space the words differently. The images themselves were drawn twice and are identical. This is the manifest, with tabs between the columns; the sha256 can differ on your computer, because it depends on the version of poppler and on the font:

    page	file	width_px	height_px	sha256	text_check
    1	table-p0001.png	2200	1700	8196e537de52e008561022e45e4bedcd9e789433cef355ead9d01656ab719f5b	differ

Give page-render a new folder each time: it stops with exit status 4 rather than mix two results.

page-render looks for the poppler programs where Homebrew installs them (`/opt/homebrew/bin`, then `/usr/local/bin`) and then on your PATH. The environment variables `PAGE_RENDER_PDFTOPPM`, `PAGE_RENDER_PDFINFO` and `PAGE_RENDER_PDFTOTEXT` can name other copies.

Each tool has a README with its options, checks and exit statuses: [page-render](pdf/page-render/README.md) and [md-table-pdf](pdf/md-table-pdf/README.md).

## When something goes wrong

A command that cannot go ahead prints what is wrong, in most cases with what to do next, on standard error, prints no result, and exits with a status other than 0. For example:

    $ python3 -m family_law_toolkit.support --a-ndi 9,500.00 --b-ndi 3500.00 --a-time-percent 15 --children 3 --minimum-wage-hourly 21.00
    python3 -m family_law_toolkit.support: error: --a-ndi is not a decimal number. It has a comma. Write it without one, such as 9500.00. Run with --help to see what each flag means.

| Exit status | Calculator | Compare | Order timeline | The two JavaScript tools | PDF tools |
|---|---|---|---|---|---|
| 0 | The report was printed | The files are identical | The timeline was printed | The result was printed | The files were written |
| 1 | | The files differ | | It could not run | |
| 2 | It could not run | It could not run | It could not run | | It could not run: see each tool's README for 2 to 5 |

- **The calculator never shows an income or a cost in a message,** with one exception: when a cost cannot be divided, it prints the two figures it reached. The other tools do repeat what you typed when they cannot use it, such as a path, a page number or a weekday. No message of the compare command or md-table-pdf repeats the text of a file. The order timeline names a record it refuses by the id in your file, and a field it does not know by its name.
- **"internal error"** means a fault in the toolkit, not in what you typed. The order timeline is the exception: it prints `internal error; the timeline was not produced` for a fault and also for some files it cannot take, such as one with a list left out or a value of the wrong kind. To see where it stopped, run the command again with a variable set in front of it:

      FAMILY_LAW_TOOLKIT_DEBUG=1 python3 -m family_law_toolkit.compare --old draft-1.txt --new draft-2.txt

  The extra lines start with `debug:`. They name places in the toolkit's code and leave out what you typed. To report a fault, open an [issue](https://github.com/jose-m-hernandez/family-law-toolkit/issues) with those lines and without your own figures or files.
- **The two JavaScript tools** always write one line, "Educational; not legal advice; ...", to standard error. On its own it is not an error.
- **"cannot write output"** means that the disk was full or the program you piped the report into stopped early. Part of the report may be missing.

## What the tools touch

- The calculator, the fifth-week counter and the week calendar read no file of yours, and write only to the terminal.
- The compare command reads the two files you name, and writes only to the terminal.
- The order timeline reads the one file you name with `--orders`, and writes to the terminal only.
- page-render reads the PDF you name and writes into the folder you give with `-o`. It runs poppler's `pdftoppm`, `pdfinfo` and `pdftotext`.
- md-table-pdf reads the Markdown file you name and a font already on the computer. It writes one PDF: the one you name with `-o`, or one beside the input. It does not replace an existing PDF unless `--overwrite` is given.
- None of the seven uses the network.

## Licence

Copyright (c) 2026 Jose Miguel Hernandez. Licensed under the GNU Affero General Public License v3.0 or later (see [LICENSE](LICENSE)). Any copying, modification or distribution beyond what that licence permits requires the copyright holder's prior written permission.

A commercial licence is available from the copyright holder.

California Family Code section 3830(a) bars a court from using computer software to assist in determining child or spousal support unless the software conforms to Judicial Council rules of court. This toolkit is not certified.

## Development

[docs/architecture.md](docs/architecture.md) explains how the code is arranged, and [CONTRIBUTING.md](CONTRIBUTING.md) how a change is made. Every test uses invented data.

The Python core:

    python3 -m unittest discover -s tests -t . -v

The two JavaScript tools (the quotes matter: Node reads the pattern itself, so it finds every test file under `js/`):

    node --test --test-reporter=tap "js/**/*.test.js"

The PDF tools, with the environment from their section above:

    "$OUT/venv/bin/python" pdf/run_tests.py

CI runs the core on Python 3.9 and the latest 3.x, the JavaScript on Node 22, 24 and 26, and the PDF tools on macOS and Linux. A test of a character that the computer's font does not have is skipped, and says so.

The owner runs a private-string scan on each open pull request from their own machine, with a scanner and list that are not part of this repository; CI does not run it and never holds the list.
