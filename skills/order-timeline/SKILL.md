---
name: order-timeline
description: Run the family-law-toolkit order timeline on the entries a person typed, report only what it printed, and never advise.
---

# Order timeline

Use this when a person has several orders in one matter and wants to see, for
one date they choose, what the entries they typed say about each term and about
notice of it. Use invented names, dates and amounts for any example.

The tool prints dated facts from the file the person made. Its left column uses
only the entries dated on or before that date. Its right column, `All entries in
this file`, is only the entries in that file, not the whole record of the matter.

## What to run

From the repository root:

    python3 -m family_law_toolkit.timeline --orders FILE --as-of YYYY-MM-DD

Add `--format json` for the same rows as one JSON object. Run with `--help` to
see what each flag means and which date to type for an entry.

`--orders` is a UTF-8 JSON file of up to 200,000 bytes with five lists:
`orders`, `notices`, `stays`, `vacaturs` and `ends`. All five are required; an
empty one is written `[]`. `docs/specs/order-timeline.md`, section 3, gives
every field. The person types each entry from their own papers. Never fill in a
date they did not give you: ask for it, or leave the entry out and say so.

Exit status 0 means a timeline was printed; 2 means it was not produced, with
one line on standard error saying why.

The tool can print `internal error; the timeline was not produced` on standard
error. It prints that for a fault in the toolkit, and also for some files it
cannot take, such as a list left out or a value of the wrong kind. So that line
is not proof of a toolkit fault.

To see where it stopped, run the same command again with
`FAMILY_LAW_TOOLKIT_DEBUG=1` set in front of it:

    FAMILY_LAW_TOOLKIT_DEBUG=1 python3 -m family_law_toolkit.timeline --orders FILE --as-of YYYY-MM-DD

Those extra lines name where in the code it stopped. They hold no figures, but
the command line above them holds your file's path, which may name you, so do
not copy it into an issue.

## How to answer

1. Explain what the columns show and what each input means. Quote the status
   words exactly as printed, and add no judgment word of your own: do not say
   whether an order was followed, or whether a notice was enough.
2. Report every `NOT SUPPORTED` and `UNRESOLVED` line word for word. Do not
   build a timeline by hand to fill a gap or to get around a refusal.
3. For any question about what a date, notice, stay or vacatur means for the
   person's case, point them to a lawyer or the court's self-help services.
4. If a run could not happen, say it was not run, and why. Never report it as
   passed. Never call the output "filing-ready", "certified" or "validated".
5. Never file, send, serve or change any record for the person.
6. What the person shares stays theirs: do not copy their documents, names,
   dates or figures into issues, commits or anything public.
7. Keep the line `Educational; not legal advice.` that the tool prints with
   anything you quote or pass on from its output.
