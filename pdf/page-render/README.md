# page-render

Draws chosen pages of a PDF as PNG images, so that a scan can be read and cited page by page.

It is built around one risk: showing the wrong page. Every page is drawn in two independent ways, and if the two images differ in one pixel, nothing is written.

## Run it

From the repository root, with the `python` of the environment that holds the packages (the main [README](../../README.md#pdf-tools-optional) shows how to make one):

    "$OUT/venv/bin/python" pdf/page-render/page_render.py INPUT.pdf --pages 1-3,9 -o OUTDIR

| Option | What it takes |
|---|---|
| `--pages` | Pages from 1: numbers and ranges such as `1-3,9`, or `all`. A page given twice is drawn once; the output is in page order. |
| `-o`, `--output` | The folder to write in. It is made if it does not exist. |
| `--dpi` | 72 to 600. The default is 200. |
| `--overwrite` | Replace the files of an earlier run for the same PDF and pages. |

It writes three kinds of file, all of them or none:

- `<name>-p0001.png`, one image per page, numbered by the page of the PDF it came from.
- `manifest.tsv`, one line per page: `page file width_px height_px sha256 text_check`.
- `contact_sheet.html`, a page of small pictures linked to the images. Keep it beside them.

## What it needs

- Python 3.9 or later and pypdf, at the version in `pdf/requirements.txt`.
- Three poppler programs: `pdftoppm`, `pdfinfo` and `pdftotext`. Each is looked for in this order: the environment variable `PAGE_RENDER_PDFTOPPM`, `PAGE_RENDER_PDFINFO` or `PAGE_RENDER_PDFTOTEXT`; Homebrew's folders `/opt/homebrew/bin` and `/usr/local/bin`; your PATH.

Poppler's version decides the exact pixels, so the sha256 of an image can differ between computers.

## When it stops

| Exit status | What happened |
|---|---|
| 0 | Every page asked for was written. |
| 2 | The command line, the PDF (missing, unreadable or encrypted), `--dpi`, pypdf or poppler. |
| 3 | The page numbers, or a page that sets its own scale (`/UserUnit` other than 1). |
| 4 | The output folder cannot be written, or holds files this run would not cleanly replace. |
| 5 | A check failed, or there is a fault in the tool. |
| 130 | You pressed Ctrl-C. |

One line on standard error says what was wrong and what to do. Many PDFs that are refused can be repaired by opening them in a PDF reader and saving or printing a new copy. To see where in the code a run stopped, set `FAMILY_LAW_TOOLKIT_DEBUG=1`.

**The output folder.** Without `--overwrite`, a folder that already holds a `manifest.tsv`, a `contact_sheet.html` or images of the same PDF is refused. With it, a folder is still refused if it holds an image of this PDF that the run would not replace, or the manifest of another PDF. Files are never deleted. The simplest habit is a new folder for each run.

## The checks

These run every time. A failure is exit status 5 and leaves no files.

1. **The page tree is sound.** Every node from `/Root/Pages` down must say what it is, appear once and count its pages correctly. A damaged tree is what makes two programs number pages differently.
2. **Two programs agree on the page count:** pypdf and poppler's `pdfinfo`.
3. **pypdf alone picks page N.** It copies the document, removes every other page and saves a file of one page. Poppler draws that file.
4. **The same page, drawn from the whole file, is identical.** The pixels are compared, not the file bytes.
5. **The page box and rotation agree** between pypdf and poppler, to half a point, and the image has the size they give, to 2 pixels.
6. **The text agrees between the copy and the whole file,** both read by poppler. If a `pdftotext` run fails, the check has not been made: the run stops with exit status 2, not 5, and leaves no files.
7. **Poppler said nothing.** Any message from `pdftoppm` stops the run, because the page may not be drawn as it should be.

One more comparison is only a warning: the text pypdf reads against the text poppler reads. The two space words differently on real-world PDFs. The result is in the manifest's `text_check` column: `agree`, `differ`, `one-empty`, or `skipped-annots` for a page with form fields or notes, which pypdf leaves out.

## Limits

- An encrypted PDF is refused, not decrypted. A damaged one is refused, not repaired.
- A page is drawn to its CropBox, clipped to its MediaBox.
- A well-formed PDF whose pages are simply in the wrong order cannot be detected.
- pypdf copies a page with the objects it uses. A damaged object that several pages share could still be drawn wrongly in both ways.
- A high `--dpi` on a large page makes a large file. There is no limit on memory.

## Tests

`"$OUT/venv/bin/python" pdf/run_tests.py pdf/page-render`, from the repository root. The test PDFs are built in a temporary folder by `tests/fixtures.py`, and `tests/stubs/` holds two stand-ins for `pdftoppm` that draw the wrong thing on purpose.
