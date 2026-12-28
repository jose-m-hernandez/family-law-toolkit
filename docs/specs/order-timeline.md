# Order timeline (as of a date): behaviour spec

Status: DRAFT. Built as `python3 -m family_law_toolkit.timeline`.
Educational; not legal advice.
Date: 2026-12-24.

Written from requirements only: a person with several orders in one matter wants to see, for one date they choose, what the entries they typed say about each term and about notice of it, first using only the entries dated on or before that date and then using every entry in the file. Every name, date and amount in this spec and its examples is invented. The shape follows [compare-drafts.md](compare-drafts.md).

Sections 1 to 12 state no law. They say what the tool does with what the person typed. The tool carries no state's rule, so it does not ask where the person is. Section 13 holds dated notes on California law, checked for California only; other states differ.

## 1. Purpose

For one calendar date the person picks, show each term in the file in two columns. The left column, `Entries dated on or before D`, uses only entries dated on or before that date. The right column, `All entries in this file`, uses every entry. Each column gives two facts per term: its effect status and its notice status. The tool reports what the entries say. It does not say whether an order was followed or broken, whether any notice was adequate or timely, or what the person should do.

## 2. Scope and non-goals

In:
- one JSON input file of orders, terms, notices, stays, vacaturs and later ends (section 3);
- one query, a calendar date (`--as-of YYYY-MM-DD`);
- the two columns for each term, as text or as JSON (section 5);
- refusal, loudly, of any record the tool cannot model (section 6);
- a companion skill, with one source file (section 8).

Out:
- any judgment: whether an order was obeyed, breached, valid, enforceable or binding; whether a notice was adequate; what a court would do or has done;
- reading PDF, Word, scanned or handwritten orders: the person types each entry;
- computing dates from other dates: no deadlines, business-day counts or holiday tables;
- choosing between two orders that overlap: only a term that a later term names is replaced (3.4);
- sending, filing, serving or writing any file other than the output the person asks for.

## 3. Inputs

### 3.1 Command

`python3 -m family_law_toolkit.timeline --orders FILE --as-of YYYY-MM-DD [--format text|json]`. Standard library only, Python 3.9 or later, like the rest of the repository. `-h` and `--help` print the help and exit 0. `--format` defaults to `text`. A usage error exits 2 (section 6).

The help text includes these sentences:

```text
For entered_on, type the date the court's record shows for this entry.
One decision can have a minutes date and a later date for the written order.
This tool does not choose between them.
For a notice, use the date the paper showing it went into the court's record.
For notices only, type null for entered_on if there is no entry date.
This tool cannot see a conflict with a term that no entry names.
```

### 3.2 File

- UTF-8 JSON, at most 200,000 bytes, the same cap as the compare command. Each path is checked before it is opened, and must be a regular file.
- A leading byte-order mark is refused, not removed, so the file read is the file the person typed.
- Duplicate keys in one object are refused.

### 3.3 Shape

```text
{
  "orders": [
    {"order_id": "A", "label": "...", "entered_on": "2026-01-22",
     "effective_from": "2026-02-01",
     "terms": [{"term_id": "A-1", "label": "...", "last_day": null},
               {"term_id": "A-2", "label": "..."}]},
    {"order_id": "B", "label": "...", "entered_on": "2026-03-12",
     "effective_from": "2026-04-01",
     "terms": [{"term_id": "B-1", "label": "...", "replaces": ["A-2"]}]}
  ],
  "notices": [
    {"notice_id": "N-A", "order_id": "A", "term_ids": "all",
     "notice_on": "2026-01-25", "entered_on": "2026-01-26"},
    {"notice_id": "N-B", "order_id": "B", "term_ids": "all",
     "notice_on": "2026-03-14", "entered_on": "2026-05-20"}
  ],
  "stays": [
    {"stay_id": "S-1", "order_id": "A", "term_ids": ["A-1"],
     "entered_on": "2026-05-04", "starts_on": "2026-04-10", "last_day": null}
  ],
  "vacaturs": [
    {"vacatur_id": "V-1", "order_id": "B", "term_ids": "all",
     "entered_on": "2026-06-09", "vacated_from": "2026-06-09"}
  ],
  "ends": []
}
```

The shape above is the data layout, not code. Field rules:

- **Dates** are ISO `YYYY-MM-DD` and must be real calendar dates. There is no time of day and no time zone.
- **`label`** is text the person typed. It is shown as typed, with the escaping of section 5.4. The words in section 9 do not apply to it, because it is the person's text, not the tool's.
- **`term_ids`** lists individual terms. A notice, stay or vacatur may instead use `"all"` for every term of the named order. A later end requires individual ids for terms (3.8).
- **`entered_on`** decides which entries the left column uses. That is a statement about the file, not a rule of law. Every entry needs the key. Only a notice may give `null` (3.7).
- **`effective_from`** is required on an order and optional on each term. A term starts on its own `effective_from` if present, otherwise on the order's. This start also applies to any replacement the term makes (3.4). Either date may precede `entered_on`. The tool never says whether an earlier date was allowed.
- **`last_day`** is the last day the paper covers, so that day is inside the period. It is optional on a term and on a stay. It is refused on an order, so that the end of one term never ends another. A stay with no last day in a view prints `no last day in this column`. The tool never prints `continues`.
- **Notices** use `notice_on` for the date the notice is recorded as given. There is no field for how a notice was delivered. A delivery field is an unknown key and is refused (section 6), so a method is never dropped silently.
- **Stays** require `starts_on`. A stay can get its last day from a later end (3.8).
- **Vacaturs**: `vacated_from` is required, with no default. The tool does not fill in a date the person did not type.
- **Ids** (`order_id`, `term_id`, `notice_id`, `stay_id`, `vacatur_id`, `end_id`) are unique within their kind. Every reference names an id that exists in the file.
- **Unknown keys**, at any level, are refused as not supported.
- **Top level.** All five lists (`orders`, `notices`, `stays`, `vacaturs`, `ends`) are required. An empty one is written `[]`.

### 3.4 Replacement

`replaces` sits on the replacing term. It lists the term ids, of another order, that this term replaces. Every replacing term names each term it replaces; there is no way to replace a whole order in one step. A term that no `replaces` list names keeps its own status. A replacement starts on the replacing term's start date (3.3). A change that reaches back is typed as an earlier `effective_from`. The tool cannot see a conflict with a term nobody named.

### 3.5 Stays

A stay covers the named terms, or `"all"`, from `starts_on` through the last day in that column, if any (3.8). A stay entered on one date may start on an earlier date. The file holds both dates as typed, and the tool shows both. The tool never infers a stay from an appeal or from anything else.

### 3.6 Vacaturs

A vacatur covers the named terms, or `"all"`, from `vacated_from` onward. It is shown with its own entry date.

A vacatur may also carry `restores`, the terms that come back and the date they come back:

```text
"restores": {"term_ids": ["A-2"], "on": "2026-06-09"}
```

It is typed only when the vacating order itself says so. Both keys are required. Each term it names must be one that a term covered by this vacatur replaces.

The tool refuses an `on` date before `vacated_from`, when the replacing term would still be running. If the paper reaches back, the person types the earlier `vacated_from`.

### 3.7 Notices

A notice covers the named terms, or `"all"`, of one order. Two notices may cover one term. Both are listed (section 4.7).

For a notice, `entered_on` is the date the paper showing the notice went into the court's record, such as a filed proof of service or a minutes entry. Some notices never enter that record. With `"entered_on": null`, only the right column uses the notice. Omitting the key is still a refusal.

### 3.8 Later ends

A last day the paper itself gives is typed on the term or the stay. An end that comes on a later day, such as a stay that is lifted or a term that is ended early, is a separate entry in `ends` with its own `entered_on`, so that the left column never shows an end before its entry date.

```text
{"end_id": "E-1", "order_id": "A", "term_ids": ["A-1"],
 "entered_on": "2026-07-02", "last_day": "2026-07-01"}
{"end_id": "E-2", "stay_id": "S-1",
 "entered_on": "2026-07-02", "last_day": "2026-07-01"}
```

A later end names either terms (`order_id` and `term_ids`) or one stay (`stay_id`). It requires both `entered_on` and `last_day`. The person lists each term individually. The tool refuses `"all"` so that ending one term cannot end the others.

Check the later end against each term or stay it names. Refuse a day before the term's start (3.3) or the stay's `starts_on`. If the paper gives a last day, refuse a later end after that day; one on the same day is accepted. The person types an extension as a new order whose term replaces the old one.

In each column, use the later end's `last_day` if the paper gives none or the later end gives an earlier day. If two later ends in that column give different days for the same term or stay, the tool never chooses between them.

- Through the earlier day, treat the term or stay as if neither later end were present.
- After the earlier day through the later day, print `UNRESOLVED: two last days typed (E-1, E-2)` with the two end ids.
- After the later day, the term or stay has ended. A stay no longer covers its terms. A term prints `ended; two last days typed, DATE (E-1) and DATE (E-2)`, each date with its own end's id and the earlier day first. The reason of a replaced term (4.3) reads the same way, with a comma after `ended`: `replacing term B-1 ended, two last days typed, DATE (E-1) and DATE (E-2)`. In JSON, `last_day`, `end_id` and `end_entered_on` carry the later day and its end, and `earlier_end` carries the earlier one (5.2).

Later ends that give the same day count as one: the one shown is the first entered, then the first in the file. Three or more different days for one term or stay in one column are not modelled: the run stops as any other error (section 6).

## 4. The two columns: rules

These are rules of the tool, not statements of law. Where the law gives no single rule, the person types the date from the paper and the tool uses it (section 11; the notes are in section 13).

### 4.1 The two views

- The **left view** for date D uses orders (with their `replaces` lists), notices, stays, vacaturs (with their `restores`) and later ends only when `entered_on` is a date on or before D. It excludes notices with no entry date.
- The **right view** uses every entry in the file, whatever its `entered_on`.

Both views read the same dates. Once a view uses an entry, it uses the dates typed in it, including a start earlier than its `entered_on`. The views differ only where an entry dated after D or a notice with no entry date changes the answer.

### 4.2 When a term prints `started`

A term prints `started` in a view when all of these hold:
- an order in the view holds the term;
- D is on or after the term's start date (3.3);
- D is not after the term's last day, when the view has one;
- no stay in the view covers the term on D;
- no vacatur in the view covers the term on D;
- no replacement in the view covers the term on D;
- no unresolved question about a replacement or two last days applies on D (4.6);
- no `restores` entry in the view applies to the term on D (such a term prints `restored`, 4.5).

The whole line is `started DATE; no entry in this column changes it on D`, where DATE is the term's start date. When the view has a last day for the term, `; last day DATE` follows.

### 4.3 Replacement

From the replacing term's start date, each term it names prints `replaced by <term id> from DATE`, subject to 4.5 and 4.6. Only the named terms are reached. When two or more terms name one term, each prints with its own date, in date order.

After a replacing term's last day in a view, the tool cannot tell whether the older term comes back. If B-1 replaced A-2, then after B-1's last day A-2 prints `UNRESOLVED: replacing term B-1 ended, last day DATE; no entry in this column says what that does to A-2 on D`. If two later ends gave B-1 different days, the reason names both (3.8). If a later paper brings A-2 back, the person types it as a new order.

While a replacing term is itself unresolved on D, the term it replaced is unresolved too. If B-1 is `UNRESOLVED`, A-2 prints `UNRESOLVED: replacing term B-1 is unresolved on D`, never `replaced`.

### 4.4 Stays

In a view that uses a stay, the stay covers its terms from `starts_on` through its last day, and each covered term prints `stayed by <stay id>, from DATE (entered DATE)`, with `starts_on` and then `entered_on`, followed by `; last day DATE` or `; no last day in this column`. A stayed term never prints `started` or `restored`. The word `stayed` is all the tool says: it does not say what a stay does (note 13.4).

### 4.5 Vacaturs and restored terms

In a view that uses a vacatur, it covers its terms from `vacated_from` onward, and each covered term prints `vacated by <vacatur id>, from DATE (entered DATE)`, with `vacated_from` and then `entered_on`.

When a term that replaced another is vacated, the file does not by itself say what happens to the replaced term. That term prints `UNRESOLVED` (4.6), never `started` and never `replaced`. The same holds while the replacing term is stayed. The line reads `UNRESOLVED: replacing term <id> is vacated by <vacatur id> from DATE; no entry in this column says what that does to <replaced term id> on D`, with `stayed by <stay id>` in place of `vacated by <vacatur id>` for a stay.

The one exception is a `restores` entry that names the replaced term. From the `on` date, in a view that uses the vacatur, the replacements by the vacated terms no longer cover it, and it prints `restored from DATE by <vacatur id>` when no status earlier in 4.6 applies. As in 4.2, `; last day DATE` follows when the view has a last day for the term. When an earlier status applies, 4.6 says where the `restored` line goes.

### 4.6 Statuses

The status words are a closed list. The tool prints no other status. In all messages, D prints as the as-of date in `YYYY-MM-DD` form.

Effect, checked in this order; the first that applies is printed, and any others that apply are listed in the row's detail (with `UNRESOLVED`, no `replaced` line is listed). A `restores` entry that applies is listed behind `no order entry in this column`, `starts later`, `replaced` (another term also names the restored one) and `ended`, and never with `stayed`, `vacated` or `UNRESOLVED` (9.2):

| Order | JSON `status` | Text | Applies when |
|---|---|---|---|
| 1 | `no_order_recorded` | `no order entry in this column` | no order with that term is in the view |
| 2 | `starts_later` | `starts later, on DATE` | D is before the term's start date (3.3) |
| 3 | `unresolved` | `UNRESOLVED: <reason>` | two later ends disagree on D for the term or its stay (3.8), or a replacing term has ended (4.3), is itself unresolved (4.3), is stayed or is vacated without an applicable `restores` entry (4.5) |
| 4 | `stayed`, `vacated` | `stayed by ...`, `vacated by ...` | a stay or a vacatur covers the term on D; if both do, both are printed |
| 5 | `replaced` | `replaced by B-1 from DATE` | a replacement covers the term on D |
| 6 | `ended` | `ended; last day DATE` | D is after the term's last day |
| 7 | `restored` | `restored from DATE by V-1` | a `restores` entry applies to the term on D |
| 8 | `started` | `started DATE; no entry in this column changes it on D` | none of the above (4.2) |

A last day for a term or stay that comes from a later end also shows that entry with `(E-1, entered DATE)` after the day. The `ended` line for two different days (3.8) shows each end's id with no entry date.

The order of the checks is a choice of this tool, not a legal rule.

When several `UNRESOLVED` reasons hold at once, each is printed on its own line, in the order row 3 names them, a stay before a vacatur, each further one led by `also `.

Notice, a closed list:
- `notice_recorded`: a notice in the view covers the term and its `notice_on` is on or before D. The cell reads `notice DATE (entered DATE)`, with `notice_on` and then `entered_on`. For `"entered_on": null` the right cell reads `notice DATE (no entry date typed)`.
- `no_notice_entry`: otherwise. The cell reads `no notice entry in this column for D`.

### 4.7 Notices

A notice covers a term when it names the term, or gives `"all"` for the term's order. A notice never changes the effect status. Each view lists only notices that meet 4.6. When two qualify, both are listed in `notice_on` order, and the first is marked `earliest date typed`. The tool does not say which one counts.

The mark follows the entry: `notice DATE (entered DATE); earliest date typed`. When two have the same `notice_on`, the first in the file is listed and marked first.

### 4.8 Dates outside the file

Before any entry, a term has `no_order_recorded` in the left view. After the last entry, the right view shows what the entries give on D. The tool never extends an entry past the dates typed.

## 5. Output

### 5.1 Text

- A header: `Order timeline as of D`, the label `Educational; not legal advice.`, the count of records read for every kind, zero included, in the order orders, notices, stays, vacaturs, later ends, and `Refused: none` on a printed run. A count of one takes the singular.
- One block per term, in file order (orders in file order, terms in their order within each order). The block heads `Order A, term A-1:` and the term's label as typed.
- Under each head, two columns: `Entries dated on or before D` and `All entries in this file`. Each has an `Effect` line and a `Notice` line.
- Layout: the row name, padded to 11 characters; `| `; the left cell, padded to 40; ` | `; the right cell. Trailing spaces are removed. No line of a table is longer than 96 characters.
- A longer cell wraps inside its column, at spaces and never at a hyphen; only a word longer than 40 characters is split. A head line longer than 100 characters wraps the same way at 100, and each further line of it starts with 4 spaces, which count toward the 100.
- Each further status or notice in one cell starts on a new line of that cell; a further effect status is led by `also `.
- When both cells of a row are `UNRESOLVED` for the same reason, the right cell reads `UNRESOLVED: same reason`.

### 5.2 JSON

One object, with keys in this fixed order: `label`, `as_of`, `counts`, `rows`, and `refused` (absent on a printed run). Each row carries `order_id`, `term_id`, `on_or_before` and `all_entries`. Each of those carries `effect` and `notice`. Each `effect` carries a `status` from the closed list and the fields its status needs, in this order: `stay_id`, `vacatur_id`, `replaced_by` (a list of term ids), `from`, `last_day`, `entered_on`, `end_id`, `end_entered_on`, `earlier_end` and `detail`. A `stayed` effect with no last day carries `"last_day": null`. Every `effect` carries `earlier_end`. It is `null` except where the fields carry `ended` for two different days (3.8): there it is an object with `last_day`, `end_id` and `end_entered_on`, in that order, of the end that gave the earlier day. Where that `ended` line is in `detail` instead, its text names both days. Each `notice` carries a `status` and, when recorded, `entries`: a list, in `notice_on` order, of `notice_id`, `notice_on` and `entered_on`. Output keys never use the input name `effective_from`.

For a notice with no entry date, the right view keeps `"entered_on": null` in the notice entry. The left view omits that entry.

`counts` has the keys `orders`, `notices`, `stays`, `vacaturs` and `ends`. `detail` is a list of strings: each `UNRESOLVED` reason first, then each further status in its text wording without `also `. It is absent when there is nothing to list. Where more than one status applies, or more than one record gives the same status, the fields carry the first (the order of the 4.6 table, then date, then file order), `replaced_by` lists every replacing term, and the others are in `detail`.

The object is written by `json.dumps` on one line, with the default separators and `ensure_ascii=False`, followed by one LF.

### 5.3 Order and determinism

Rows follow file order. The same file and date give the same bytes. The run reads no clock, and every date printed was typed: the as-of date or a date in the file.

### 5.4 Escaping

Every label, id and path printed is escaped the way the compare command escapes text (its section 5.3): control characters, hidden characters, lone surrogates, `<` and double quotes are written as `<U+XXXX>`. A line can not be started or moved by a label. Where a long label wraps (5.1), no further line of it starts at column 0, and none can read like a row of the table, such as `Effect   |`.

## 6. Refusals and errors

A refusal exits 2 and prints one line to standard error, `family_law_toolkit.timeline: error: <message>`; with `FAMILY_LAW_TOOLKIT_DEBUG=1` in the environment, lines starting `debug: ` follow it. In text mode nothing goes to standard output. In JSON mode, standard output holds one object, `{"status": "refused", "reason": "<message>"}`, so a program reading standard output can not take a refused run for a timeline. Messages that begin `NOT SUPPORTED:` are in capitals, so they can not be missed.

A single refused record refuses the whole run. The tool never prints a partial timeline with a refused stay, vacatur, notice or later end left out, since a missing stay would show a stayed term as `started`.

| Case | Message |
|---|---|
| Usage error (3.1) | the argument parser's message, then `. Run with --help to see what each flag means.` |
| `--orders` missing, not a regular file, or unreadable | `cannot read --orders FILE: <reason>`, reason as the compare command gives it |
| Over 200,000 bytes | `--orders FILE is larger than 200,000 bytes` |
| Byte-order mark, not UTF-8, or not JSON | `--orders FILE cannot be read as JSON in UTF-8` (a byte-order mark: `--orders FILE starts with a byte-order mark; remove it and run again`) |
| Duplicate key in one object | `--orders FILE repeats a key in <record>` |
| `--as-of` not a real date | `--as-of is not a calendar date, YYYY-MM-DD` |
| `last_day` on an order | `NOT SUPPORTED: <record> has a last day; a last day goes on a term` |
| Unknown key at any level | `NOT SUPPORTED: field "<name>" in <record> is not modelled by this tool` |
| A date given as text, such as `until further order`, or any other condition | `NOT SUPPORTED: <record> gives a condition, not a date` |
| A required date absent (`effective_from` on an order, `entered_on` on every entry, `starts_on`, `vacated_from`, `notice_on`, `last_day` on a later end, `on` in `restores`). A missing `entered_on` key always fails. A null `entered_on` fails except on a notice. | `<record> has no <field>; the tool does not fill in a date` |
| A reference to an id not in the file, or an id used twice | `<record> names <id>, which is not in the file` or `<id> is used twice` |
| A term that replaces a term of its own order | `<record> replaces <id>, a term of its own order` |
| `restores` names a term that no term covered by the vacatur replaces | `<record> restores <id>, which no term it vacates replaces` |
| `restores.on` before `vacated_from` | `<record> restores a term before vacated_from` |
| A later end that names both terms and a stay, or neither | `<record> names both terms and a stay, or neither` |
| A later end with `"term_ids": "all"` | `<record> uses "all" for a later end; list each term id` |
| A later end after the named term's or stay's own last day | `<record> ends <id> after its stated last day` |
| A later end before the start of any named term (3.3) or stay (`starts_on`) | `<record> ends <id> before it starts` |
| A term's or stay's own last day before its start (3.3) | `<record> ends before it starts` |
| Standard output closed, or a write fails | `cannot write output: <reason>. What was printed, if anything, is not complete.`, where reason is `standard output is closed`, `the program reading it stopped early`, `the disk is full`, or the system's name for the error |
| Any other error | `internal error; the timeline was not produced` |

`<record>` is a kind word and the id: `order`, `term`, `notice`, `stay`, `vacatur` or `later end`, as in `later end E-1`. For a key at the top level of the file it is `the file`. For a key inside `restores` it is the vacatur. A record whose id key is misspelt has no id, so it is named by its kind word with `a` or `an`: `NOT SUPPORTED: field "id" in an order is not modelled by this tool`. A record with no id and no unknown key is any other error.

An unresolved status (4.6) is not a refusal. The run prints it, with `UNRESOLVED` and its reason, and exits 0.

## 7. Worked example (invented)

Every record below is invented. The dates are chosen to show the two columns; they are not a model
of any real order, and nothing here says what any rule means.

| Record | Kind | Dates |
|---|---|---|
| A | Invented order A: exchange times and a monthly amount | entered 2026-01-22; from 2026-02-01 |
| N-A | Notice of order A, all terms | notice 2026-01-25; entered 2026-01-26 |
| B | Invented order B: B-1 replaces A-2 | entered 2026-03-12; from 2026-04-01 |
| N-B | Notice of order B, all terms | notice 2026-03-14; entered 2026-05-20 |
| S-1 | Stay of A-1, no last day | entered 2026-05-04; starts 2026-04-10 |
| V-1 | Vacatur of order B, all terms | entered 2026-06-09; vacated from 2026-06-09 |

Terms (all invented): A-1 `Exchange at 5:00 p.m. on Fridays`;
A-2 `Parent A pays 100.00 per month`; B-1 `Parent B pays 120.00 per month`.
No term has a last day, V-1 has no `restores`, and the file has no later end.

### 7.1 Query one: `--as-of 2026-04-20`

```text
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
```

Reading it: S-1 was entered on 2026-05-04, after the as-of date, so the left column does not use
it. The right column applies the stay from its start date of 2026-04-10, so it shows A-1 stayed on
the as-of date. N-B was entered after the as-of date, so the left column has no notice entry for
B-1. V-1 vacates from 2026-06-09, after the as-of date, so B-1 is not vacated on 2026-04-20 in
either column.

### 7.2 Query two: `--as-of 2026-06-20`

```text
Order timeline as of 2026-06-20
Educational; not legal advice.
Records read: 2 orders, 2 notices, 1 stay, 1 vacatur, 0 later ends. Refused: none.

Order A, term A-1: Exchange at 5:00 p.m. on Fridays
           | Entries dated on or before 2026-06-20    | All entries in this file
  Effect   | stayed by S-1, from 2026-04-10 (entered  | stayed by S-1, from 2026-04-10 (entered
           | 2026-05-04); no last day in this column  | 2026-05-04); no last day in this column
  Notice   | notice 2026-01-25 (entered 2026-01-26)   | notice 2026-01-25 (entered 2026-01-26)

Order A, term A-2: Parent A pays 100.00 per month
           | Entries dated on or before 2026-06-20    | All entries in this file
  Effect   | UNRESOLVED: replacing term B-1 is        | UNRESOLVED: same reason
           | vacated by V-1 from 2026-06-09; no entry |
           | in this column says what that does to    |
           | A-2 on 2026-06-20                        |
  Notice   | notice 2026-01-25 (entered 2026-01-26)   | notice 2026-01-25 (entered 2026-01-26)

Order B, term B-1: Parent B pays 120.00 per month
           | Entries dated on or before 2026-06-20    | All entries in this file
  Effect   | vacated by V-1, from 2026-06-09 (entered | vacated by V-1, from 2026-06-09 (entered
           | 2026-06-09)                              | 2026-06-09)
  Notice   | notice 2026-03-14 (entered 2026-05-20)   | notice 2026-03-14 (entered 2026-05-20)
```

Every entry is dated on or before 2026-06-20, so the columns agree on every row.
Both columns show B-1 vacated. Neither column has an entry saying what that does to A-2 on
2026-06-20, so both show A-2 as `UNRESOLVED`.

### 7.3 JSON for one row of query one

```json
{"order_id": "A", "term_id": "A-1",
 "on_or_before": {"effect": {"status": "started", "from": "2026-02-01", "earlier_end": null},
                  "notice": {"status": "notice_recorded",
                             "entries": [{"notice_id": "N-A", "notice_on": "2026-01-25",
                                          "entered_on": "2026-01-26"}]}},
 "all_entries": {"effect": {"status": "stayed", "stay_id": "S-1", "from": "2026-04-10",
                            "last_day": null, "entered_on": "2026-05-04", "earlier_end": null},
                 "notice": {"status": "notice_recorded",
                            "entries": [{"notice_id": "N-A", "notice_on": "2026-01-25",
                                         "entered_on": "2026-01-26"}]}}}
```

### 7.4 Refusal example

If the file holds a stay S-2 with `"last_day": "until further order"`, the run exits 2. Standard
output is empty in text mode. Standard error holds one line:

```text
family_law_toolkit.timeline: error: NOT SUPPORTED: stay S-2 gives a condition, not a date
```

No timeline is printed, even for the orders that are fine.

## 8. Companion skill

A skill, `skills/order-timeline/SKILL.md`, with one source file and tracked symlinks at `.claude/skills/order-timeline` and `.codex/skills/order-timeline`, wired as the support calculator is (see the CHANGELOG entry for 0.2.0).

The skill:
- says the tool prints dated facts from the file the person made, and that the right column is only the entries in that file, not the whole record;
- quotes the status words exactly as printed, and adds no judgment word;
- reports every `NOT SUPPORTED` and `UNRESOLVED` line verbatim, and does not build a timeline by hand to fill a gap;
- for any question about what a date, notice, stay or vacatur means for the person's case, points to a lawyer or the court's self-help services;
- never files, sends, serves or changes any record for the person.

## 9. What the tool never prints

### 9.1 Words

The tool never prints any of these words, as whole words in any case, in its own text. Person-typed labels, ids and dates are not the tool's text and are shown as typed (5.4).

violated, violation, breach, breached, obeyed, compliant, compliance, noncompliant, enforceable, enforced, unenforceable, binding, valid, invalid, void, should, must, ought, owes, owed, entitled, in effect, in force, operative, active, current, expired, effective, adequate, sufficient, reasonable, proper, improper, timely, late, served, filed, signed, correct, wrong, fault, liable, liability.

### 9.2 Other rules

- It never says a notice was given, delivered, received or read. It says what entry the column holds, with its date. An empty notice cell reads `no notice entry in this column for D`, never `no notice`.
- It never says which of two notices counts.
- It never prints `started` or `restored` for a term whose status in that column is `stayed`, `vacated` or `unresolved`. This is the central guard of the tool. It has mutation proof in the test plan (section 10).
- It never explains `stayed` as `has no effect`.
- It never infers a stay from an appeal or from anything else.
- It never says whether a date earlier than an entry date was allowed.
- It never extends a term, a stay or a vacatur past the dates typed.
- It never suggests what to do about a row.

## 10. Test plan

Invented fixtures only: the section 7 records, and short fixtures about Parent A and Parent B, written inside the tests. No real person, order, case number or place. Each row is a test.

- T1 Worked example: both queries, text and JSON. The text is byte for byte against section 7. The row in 7.3 is compared as a parsed object, with its key order.
- T2 Empty file of orders: a printed run with zero rows and zero records read.
- T3 Before every entry date, every term in the left column prints `no order entry in this column` (`no_order_recorded`). The right column shows what the entries give.
- T4 After every entry date, the two columns agree on every row apart from notices with no entry date.
- T5 Replacement of one term: A-2 prints `replaced by B-1 from 2026-04-01`; A-1 is not affected by B; before that date A-2 is not replaced.
- T6 Every term replaced: the later order's terms name every term of the earlier order, and each prints `replaced by`.
- T7 Stay with a start date before its entry date: left column `started`, right column `stayed` (query one).
- T8 Guard: over every fixture and every date in a sweep, a term covered by a stay or vacatur in a column is never `started` or `restored` in that column. Mutation proof: a build with the stay check removed, and one with the vacatur check removed, each turn T8 red.
- T9 Vacatur from `vacated_from`; a vacatur with no `vacated_from` is refused.
- T10 Last day: the day before and the day of `last_day` are inside the period; the day after is `ended`. Run for a term, and for a stay, where the day after is no longer `stayed`.
- T11 Notices: a notice dated after D is `no_notice_entry` in the left column; a notice entered after D is `no_notice_entry` in the left column.
- T12 Two notices on one term: both listed, in `notice_on` order, the first marked `earliest date typed`.
- T13 When V-1 vacates B-1, A-2 prints `UNRESOLVED` with its reason, never `started` or `replaced`. Add `restores` for A-2 dated 2026-06-21. On 2026-06-20 the reason still ends with `no entry in this column says what that does to A-2 on 2026-06-20`. From 2026-06-21 A-2 prints `restored from 2026-06-21 by V-1`. Where another term that is not vacated also replaces the restored term, it prints `replaced by` and the `restored` line is in the detail; where its last day has passed, it prints `ended` and the same. Where the restored term starts after D, or its order is not in the column, it prints that status and the same.
- T14 Refusals: one fixture per row of section 6. Each exits 2, prints nothing on standard output in text mode, and prints one line on standard error. A refused stay anywhere refuses the whole run, with good orders beside it.
- T15 Positive control for T14: the same fixture with the bad record removed exits 0 and prints the rows.
- T16 Never-print: no section 9.1 word, as a whole word, in any generated line of T1 to T13 or T23 to T34, in any section 6 message or in the help text. The fixtures hold none, asserted first, so a hit can only come from the tool. Positive control: a listed word planted in generated text is caught.
- T17 JSON: validates against section 5.2; keys in their fixed order; statuses from the closed lists; a refused JSON run is one object.
- T18 Determinism: two runs give the same bytes; the output contains no date that was not typed.
- T19 Imports: standard library only; no network module (checked from the source).
- T20 Escaping: a label with a newline and one with ESC print escaped; a label that reads `violated` prints as typed, and no tool line does. A label long enough to wrap has each further line indented.
- T21 Size cap: 200,000 bytes is read; 200,001 bytes is refused.
- T22 Mutation proof for T8 and T14 is required, because a wrong status or date is a wrong fact on the page.
- T23 Before a stay's later end is entered, the left column prints `no last day in this column` and the right column shows the last day from that end. Query a day the stay covers in both columns. Repeat with a term's later end: the left column shows no last day from it and the right column does.
- T24 One term's end leaves the others: ending one term changes no other term of the same order; `last_day` on an order is refused.
- T25 A later end with `"term_ids": "all"` is refused. The same end listing the individual term ids is accepted.
- T26 A later end before the paper's own last day shortens the period through the typed day. Check both a term and a stay.
- T27 A later end after the paper's own last day is refused for a term and for a stay.
- T28 Two later ends E-1 and E-2 in the same column give different days. Through the earlier day neither end changes the status. From the next day through the later day the row prints `UNRESOLVED: two last days typed (E-1, E-2)`. After that, the term prints `ended; two last days typed,` with both days, each with its end's id, and its JSON `earlier_end` holds the earlier one. Repeat for a stay, which then no longer covers its terms. When the two ends are for B-1 and D falls between them, A-2 prints `UNRESOLVED: replacing term B-1 is unresolved on D`, with D as the date, never `replaced by B-1`; after the later day, A-2's reason names both days.
- T29 A `restores.on` before `vacated_from` is refused. The same day is accepted.
- T30 With N-B's `entered_on` set to `null` and D equal to 2026-06-20, the left cell reads `no notice entry in this column for 2026-06-20`. Only the right cell prints `notice 2026-03-14 (no entry date typed)` and keeps the null in JSON.
- T31 Omitting `entered_on` from N-B is refused. A null `entered_on` on an order, stay, vacatur or later end is also refused.
- T32 Give B-1 an `effective_from` of 2026-04-15 and add B-2 with no start of its own. On 2026-04-01 B-2 starts, B-1 prints `starts later, on 2026-04-15` and A-2 still prints `started`. On 2026-04-15 B-1 starts and A-2 prints `replaced by B-1 from 2026-04-15`.
- T33 Give B-1 a last day of 2026-04-20. That day A-2 still prints `replaced by B-1 from 2026-04-01`. On 2026-04-21 B-1 prints `ended` and A-2 prints `UNRESOLVED: replacing term B-1 ended, last day 2026-04-20; no entry in this column says what that does to A-2 on 2026-04-21` (right cell as in 5.1).
- T34 Refuse a later end before a named stay's `starts_on` or before any named term's start. Include a term with its own later start and one that uses its order's date. Accept an end on the start date.

## 11. What this tool does not decide

For each of these there is no single rule, or none was found. The person types the date from the paper, and the tool says only what the entries say.

- Which date on a paper to type as `entered_on`, when the court's record shows more than one.
- Whether a start date earlier than the entry date was allowed.
- Which day is the last day a paper covers, or at what hour. The tool holds no hours.
- What a stay does, whether sums keep adding up while it lasts, and whether an appeal stays anything.
- From what date a vacatur changes anything, and whether a replaced term comes back, unless the vacating order says so and the person typed it.
- Whether a later order conflicts with a term it does not name.
- Which notice counts, and whether any notice was enough.
- Any state's rule.

## 12. Known limits

- The tool shows the dates the person typed. It cannot check them against any court record.
- It reads entries as typed. A typing error is shown as typed, and the tool cannot detect it.
- A term is whatever label the person gives it. Two labels can describe one term, and the tool does not know.
- An end that depends on an event, with no date, is not modelled. Once the person has a date for it, it is typed as a later end.
- The tool cannot see a conflict with a term that no entry names.
- It does not show what an order means, what a term requires, or whether an entry was made properly.

## 13. Notes on California law (dated 2026-12-24)

Checked for California only. Other states differ. These notes say why the tool asks for typed dates and applies no state's rule. The tool does not print them or run them.

Sources: public law only. The California statutes were read in the Legislature's official bulk download of 2026-11-02, and California Rules of Court, rule 8.104, on the courts' own site on 2026-11-28. Not done: no case law was researched, no other state was checked, and the federal statute that Family Code 3653 cites was not read. "No rule found" means in the sections named here.

### 13.1 Entry date

- No single rule. For appeal deadlines only, California fixes entry like this: an order entered in the minutes is entered on the date it goes into the permanent minutes. If the minute order directs that a written order be prepared, or the order is not in the minutes, it is the date the signed order is filed (Cal. Rules of Court, rule 8.104(c)(2), (3)).
- A judgment has no effect "for any purpose until entered" (Code Civ. Proc. 664; from 2027-01-01 the same words sit in subdivision (c)).
- A domestic violence order carries the statement "This order is effective when made" (Fam. Code 6224).

### 13.2 A start before the entry date

- Child support, original order: back to the filing of the first pleading, but no earlier than service in one case (Fam. Code 4009). Changed support: back to the filing of the motion or a later date, with special rules for unemployment and military service (Fam. Code 3653). Spousal support can go back to the filing of the motion or a later date (Fam. Code 4333). Support already accrued before that filing cannot be changed, apart from the exceptions in subdivisions (b) and (c)(2) (Fam. Code 3651(c)(1)).
- No rule found for custody or visitation terms.

### 13.3 Ends and last days

- Custody, visitation and support orders made with a protective order survive when the protective order ends (Fam. Code 6340(a)(1)). The law on each subject sets how long those orders last (Fam. Code 6345(b)). This is why the tool puts a last day on each term and refuses one on an order.
- An order can end by an event with no date: child support ends when the stated event happens (Fam. Code 4007(a)).
- No single rule found for whether a stated end day is inside the period. The general counting rule excludes the first day and includes the last (Code Civ. Proc. 12), but it is about time to do an act, not when an order stops. An order may also print an hour.

### 13.4 Stays

- A stay stops proceedings on the order, including its enforcement (Code Civ. Proc. 916(a), 918(a)). The statutes do not say the order is erased, or whether sums keep adding up.
- A stay can be partial: the law speaks of "those provisions" of an order (Code Civ. Proc. 917.7).
- A stay can start before it is entered: an appeal stays many orders by operation of law when it is perfected, whenever someone records it. No section was found letting a judge back-date a stay made by order.
- A stay is not automatic for everything: an appeal does not stay custody or visitation provisions, though the court may (Code Civ. Proc. 917.7). Other exceptions are in Code Civ. Proc. 917.1 to 917.10.

### 13.5 Vacaturs

- No single rule. Routes include relief for mistake and setting aside a void order (Code Civ. Proc. 473(b), (d)), vacating a judgment for legal error (Code Civ. Proc. 663), and reconsideration, which may "modify, amend, or revoke" (Code Civ. Proc. 1008(a)).
- When a family judgment is set aside, normally only the affected provisions go, though the court may set aside all of it (Fam. Code 2125).
- None of these says from what date, or whether a replaced term comes back. That turns on the ground and on the vacating order's own words, and on case law that was not researched.

### 13.6 Replacement in part

- No statute was found that ends a term the later order does not name. The later order's own words decide.

### 13.7 Notice

- No single rule, and notice and effect are separate facts.
- Usually the winning party gives written notice of a decision, unless notice is waived in open court and the minutes say so (Code Civ. Proc. 1010, 1019.5). Service by mail is complete on deposit, but some reply periods are extended (Code Civ. Proc. 1013(a)).
- For domestic violence orders after a hearing, hearing the terms in court in person is enough, with no further proof of service (Fam. Code 6384(a)). An officer's spoken notice counts as service (Fam. Code 6383(e)). Officers are told to enforce even without proof of service (Fam. Code 6224).
- Some orders start on service: the restraining order in a divorce summons does (Fam. Code 233(a)).
