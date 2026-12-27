# md-table-pdf

Turns the pipe tables of a Markdown file, with its headings and paragraphs, into a landscape US Letter PDF.

It is built around one risk: a row that quietly goes missing. After drawing the PDF, the tool reads it back and looks for every cell in order. If one is not there, no PDF is written.

## Run it

From the repository root, with the `python` of the environment that holds the packages (the main [README](../../README.md#pdf-tools-optional) shows how to make one):

    "$OUT/venv/bin/python" pdf/md-table-pdf/md_table_pdf.py INPUT.md -o OUTPUT.pdf

| Option | What it takes |
|---|---|
| `-o`, `--output` | The PDF to write. It can also be the second argument, if it ends in `.pdf`; give it one way, not both. Without it, the PDF goes beside the input, with the same name. |
| `--overwrite` | Replace an existing output PDF. Without it, a file that is already there is left as it is, whether you named it with `-o` or it has the input's name. |
| `--title` | A title above the first block, and in the PDF's details. |
| `--font-size` | 4 to 30 points. The default is 9. |
| `--markup` | Draw `**bold**` and `` `code` `` as bold and as typewriter text. Without it, everything prints as it was typed. |

It prints the full path of the PDF, then a line such as `1 tables, 3 body rows, 1 pages`. Every page ends with "page x of y". It uses no network.

## What it needs

- Python 3.9 or later, reportlab and pypdf, at the versions in `pdf/requirements.txt`. Poppler is needed only by the tests.
- A TrueType font that is already on the computer. It looks for Arial Unicode, then Arial, where macOS keeps them, then for Liberation Sans where Debian, Ubuntu, Fedora and Arch keep it. On Debian or Ubuntu, the package is `fonts-liberation`. To use another font, set `MD_TABLE_PDF_FONT` to the full path of a `.ttf` file.

The font decides which characters can be printed. Arial Unicode has the most. Plain Arial and Liberation Sans lack a few, such as the non-breaking hyphen (U+2011) and Chinese, Japanese and Korean characters.

## When it stops

| Exit status | What happened |
|---|---|
| 0 | The PDF was written. |
| 2 | The command line, an input that is missing or not UTF-8, an input with no table, an output that is the input itself, or an output that already exists (without `--overwrite`). |
| 3 | The input cannot be drawn as it stands. The message starts with the file and line. |
| 4 | The output cannot be written. |
| 5 | No font or package, a table row taller than a page, the read-back failed, or there is a fault in the tool. |
| 130 | You pressed Ctrl-C. |

One line on standard error says what was wrong and what to do. It never repeats a cell's text. No failure leaves a PDF or a temporary file behind. To see where in the code a run stopped, set `FAMILY_LAW_TOOLKIT_DEBUG=1`.

Exit status 3 covers these:

- a row, or the separator row, with a different number of cells from the header;
- a second separator row inside a table (put a blank line between two tables);
- a line that starts with `|` and belongs to no table, for example after a blank line inside one;
- a line with a `|`, outside any table, above what looks like a mistyped separator row, such as `--|x-`;
- the first line that is not blank after a table, when it has a `|` and is not a heading: remove the blank line if it is a row, or put a heading above it if it is not;
- a character the font does not have, a control character or a soft hyphen, named by its code point;
- a script this tool cannot lay out: right-to-left (Arabic, Hebrew, Syriac) or one that needs shaping (Devanagari, Bengali, Gurmukhi, Gujarati, Tamil, Telugu, Kannada, Malayalam, Thai, Lao, Khmer, Myanmar, Tibetan, Sinhala);
- a word too long for the page even at 6 points, with its table, column and length.

## How a file is read

- **A table** is a header row, a separator row, then its rows. A blank line, or a line with no `|`, ends it. The outer pipes are optional. Inside a table, any line with a `|` is a row, even one that starts with `#`.
- **A `|` in ordinary text** prints, except in the first line after a table, or in the line above a mistyped separator row. Both stop the run, because a table row or a whole table would otherwise print as a paragraph.
- **A table quoted with `>`** is not read as a table. With a separator row such as `> |---|---|`, the run stops with exit status 3 rather than print it as a paragraph. A quoted separator with a single `-`, such as `> |-|`, is not recognised, and that table prints as a paragraph.
- **Alignment** comes from the separator row: `:---` left, `:---:` centre, `---:` right.
- **A row of only `---` cells** is a separator. `| - | - |` is data.
- **`\|`** in a cell is a plain `|`.
- **A heading** loses its closing `#` marks only when a space comes before them, so `# Item C#` keeps `C#`.
- **Other Markdown** (links, lists, italics, `<br>`) prints as typed.

With `--markup`, a marker counts only when it hugs its text: no space just inside it, a letter or digit in between, and exactly two asterisks for bold. So `*****1234` and `p < .05**` stay as they are, but `2**10 and 3**2` turns bold, because it fits the rule. That is why plain text is the default.

## How a page is laid out

- The header row repeats on each page.
- Text wraps at spaces. A run of characters with no space in it (a date, an account number) is never broken. A zero-width space (U+200B) is a place where it may break.
- A table too wide for the page is set smaller, in steps of half a point, down to 6 points or to a smaller `--font-size`. A `note:` line on standard error says so.
- A heading just above a table moves to the next page only when it, the header row and the first row do not fit together in the space left.

## Limits

- One table row cannot be split across pages.
- More than about 15 columns get narrow, and may end in exit status 3.
- The read-back proves that the text is there and in order. It does not prove that the page looks right.
- A heading above a paragraph stays with that paragraph. The table after it can start on another page.

## Tests

`"$OUT/venv/bin/python" pdf/run_tests.py pdf/md-table-pdf`, from the repository root. `make_fixtures.py` writes the invented inputs. A test of a character that the computer's font lacks is skipped, and says so.
