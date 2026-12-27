#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Jose Miguel Hernandez
"""md-table-pdf: Markdown pipe tables as a landscape US Letter PDF.

    python3 pdf/md-table-pdf/md_table_pdf.py INPUT.md [-o OUT.pdf] [--overwrite] [--title TEXT] [--font-size N]

Every row of the input is in the PDF, or there is no PDF: after rendering, the tool reads the file
back and looks for every cell, in order, before it saves anything. A character it cannot draw, a
malformed table or a word that cannot fit stops the run and names the line. README.md beside this
file gives the rules.

Needs reportlab, pypdf and a TrueType font that is already on the computer. Python 3.9 or later.
Exit status: 0 done; 2 usage or input; 3 malformed input; 4 output; 5 no font or package, a failed
self-check or a fault in the tool.

Reading order: parse() turns text into blocks; check_blocks() refuses what the font cannot draw;
render() lays the blocks out, twice, so that each page can say "page x of y"; verify() reads the
result back; run() joins them. Error messages name lines and characters, never a cell's text.
"""
import argparse
import io
import os
import re
import sys
import tempfile
import unicodedata
from xml.sax.saxutils import escape

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pdf_common import ToolError, console, need_packages, run_tool  # noqa: E402

EXIT_OK, EXIT_USAGE, EXIT_MALFORMED, EXIT_UNWRITABLE, EXIT_UNEXPECTED = 0, 2, 3, 4, 5

SEP_RE = re.compile(r"^\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?$")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)(?:\s+#+)?\s*$")  # closing #s only after a space
STRICT_SEP_CELL = re.compile(r":?-{3,}:?$")
PIPE_RE = re.compile(r"(?<!\\)\|")  # a pipe not written \|
ZWSP = "\u200b"
FONT_FLOOR = 6.0  # smallest size a table is shrunk to so that no word is broken (README: sizes 4-30, default 9)
FONT_STEP = 0.5


# ------------------------------------------------------------------ fonts
# Where a TrueType family is looked for, first match first: (regular, bold, code). A missing bold or
# code file is replaced by the regular one. Arial comes first, so a Mac draws what it always drew;
# Liberation has Arial's widths, so a table takes the same room on Linux.
MAC_FONTS = "/System/Library/Fonts/Supplemental/"
FONT_FAMILIES = (
    (MAC_FONTS + "Arial Unicode.ttf", MAC_FONTS + "Arial Bold.ttf", MAC_FONTS + "Courier New.ttf"),
    (MAC_FONTS + "Arial.ttf", MAC_FONTS + "Arial Bold.ttf", MAC_FONTS + "Courier New.ttf"),
) + tuple(
    (folder + sans + "-Regular.ttf", folder + sans + "-Bold.ttf", (mono or folder) + "LiberationMono-Regular.ttf")
    for folder, sans, mono in (
        ("/usr/share/fonts/truetype/liberation/", "LiberationSans", None),  # Debian, Ubuntu
        ("/usr/share/fonts/truetype/liberation2/", "LiberationSans", None),
        ("/usr/share/fonts/liberation-sans/", "LiberationSans", "/usr/share/fonts/liberation-mono/"),  # Fedora
        ("/usr/share/fonts/liberation/", "LiberationSans", None),  # Arch
    )
)
FONT_VARIABLE = "MD_TABLE_PDF_FONT"  # a .ttf file to use for everything, ahead of the list

_FONTS = {}


def font_files():
    """The (regular, bold, code) files to draw with, or a ToolError saying where to get one."""
    chosen = os.environ.get(FONT_VARIABLE)
    if chosen:
        if os.path.isfile(chosen):
            return chosen, chosen, chosen
        raise ToolError(EXIT_UNEXPECTED, "%s names a file that is not there: %s" % (FONT_VARIABLE, chosen))
    for regular, bold, code in FONT_FAMILIES:
        if os.path.isfile(regular):
            return (regular, bold if os.path.isfile(bold) else regular,
                    code if os.path.isfile(code) else regular)
    raise ToolError(
        EXIT_UNEXPECTED,
        "no font to draw with: looked for Arial (macOS) and Liberation Sans (Linux). Install the "
        "Liberation fonts (on Debian or Ubuntu, the package fonts-liberation), or set %s to a .ttf "
        "file you have" % FONT_VARIABLE)


def load_fonts():
    """Register the fonts with reportlab, once. They are read from this computer, never fetched."""
    if _FONTS:
        return _FONTS
    from reportlab import rl_config
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFError, TTFont

    loaded, by_path = {}, {}
    for key, face, path in zip(("reg", "bold", "code"), ("MTP-Reg", "MTP-Bold", "MTP-Code"), font_files()):
        if path not in by_path:
            try:
                pdfmetrics.registerFont(TTFont(face, path))
            except TTFError as error:
                raise ToolError(EXIT_UNEXPECTED, "%s is not a TrueType font this tool can use. Set %s to "
                                "another .ttf file" % (path, FONT_VARIABLE)) from error
            by_path[path] = {"name": face, "cmap": set(pdfmetrics.getFont(face).face.charToGlyph),
                             "file": os.path.basename(path)}
        loaded[key] = by_path[path]
    pdfmetrics.registerFontFamily("MTP-Reg", normal="MTP-Reg", bold=loaded["bold"]["name"],
                                  italic="MTP-Reg", boldItalic=loaded["bold"]["name"])
    rl_config.canvas_basefontname = "MTP-Reg"  # no built-in Helvetica anywhere in the file
    _FONTS.update(loaded)
    return _FONTS


def covered(text, face):
    """True when a face (reg, bold or code) can draw every character of the text."""
    cm = load_fonts()[face]["cmap"]
    return all(ch == ZWSP or ch.isspace() or ord(ch) in cm for ch in text)


SHAPING_RE = re.compile(r"^(DEVANAGARI|BENGALI|GURMUKHI|GUJARATI|TAMIL|TELUGU|KANNADA|MALAYALAM|"
                        r"THAI|LAO|KHMER|MYANMAR|TIBETAN|SINHALA|ARABIC|HEBREW|SYRIAC)\b")
RTL_SCRIPTS = ("ARABIC", "HEBREW", "SYRIAC")


def check_text(text, where):
    """Exit 3 (file:line, codepoint named) for anything that cannot print faithfully."""
    cm = load_fonts()["reg"]["cmap"]
    for ch in text:
        if ch == ZWSP:
            continue
        sm = SHAPING_RE.match(unicodedata.name(ch, ""))
        if sm:
            why = ("right-to-left text not supported" if sm.group(1) in RTL_SCRIPTS
                   else "needs letter shaping or reordering, not supported")
            raise ToolError(EXIT_MALFORMED, "%s: character U+%04X (%s script): %s; "
                            "refusing to render it wrongly" % (where, ord(ch), sm.group(1), why))
        cat = unicodedata.category(ch)
        if cat in ("Cc", "Cf", "Cs", "Co", "Cn"):
            raise ToolError(EXIT_MALFORMED,
                            "%s: control/invisible character U+%04X is not allowed; "
                            "refusing to drop or guess. Delete it from that line" % (where, ord(ch)))
        if cat == "Zs":
            continue  # a space of some width; the line breaker treats it as whitespace
        if ord(ch) not in cm:
            raise ToolError(EXIT_MALFORMED,
                            "%s: character U+%04X is not in the PDF font (%s); refusing to drop it. "
                            "Use another character, or set %s to a font that has it"
                            % (where, ord(ch), load_fonts()["reg"]["file"], FONT_VARIABLE))


# ---------------------------------------------------------------- parsing
def split_row(line):
    """Split a pipe row into cells. `\\|` is a literal pipe."""
    s = line.strip()
    cells, cur, i = [], [], 0
    if s.startswith("|"):
        s = s[1:]
    while i < len(s):
        ch = s[i]
        if ch == "\\" and i + 1 < len(s) and s[i + 1] == "|":
            cur.append("|")
            i += 2
            continue
        if ch == "|":
            cells.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
        i += 1
    last = "".join(cur).strip()
    # a trailing unescaped pipe leaves an empty final fragment: drop it
    if not (line.strip().endswith("|") and not line.strip().endswith("\\|")
            and last == ""):
        cells.append(last)
    return cells


def aligns_of(sep_cells):
    """Each column's alignment, 0 left, 1 centre, 2 right, from the separator row's colons."""
    out = []
    for c in sep_cells:
        c = c.strip()
        out.append(1 if c.startswith(":") and c.endswith(":") else 2 if c.endswith(":") else 0)
    return out


def inside_sep(line):
    """A real delimiter row met inside a table (every cell >= 3 hyphens; `| - |` is data)."""
    st = line.strip()
    return bool(SEP_RE.match(st)) and all(STRICT_SEP_CELL.match(c) for c in split_row(line))


def mistyped_sep(line):
    """A line meant as a separator row that is not one: a pipe, two hyphens or more, and at least
    half of what is neither a space nor a pipe is `-` or `:`. The thresholds keep a data row with
    a dash or two in it from counting; loosen them if a real typo gets through."""
    st = line.strip()
    marks = [ch for ch in st if ch != "|" and not ch.isspace()]
    return ("|" in st and not SEP_RE.match(st) and st.count("-") >= 2
            and 2 * sum(ch in "-:" for ch in marks) >= len(marks))


def segments(text, markup):
    """[(kind, text)], kind n/b/c. Literal unless markup: then **bold** and `code`
    only under flanking (opener followed by non-space, closer preceded by non-space,
    inner text has a letter or digit; ** runs must be exactly two)."""
    if not markup:
        return [("n", text)]
    out, buf, i, n = [], [], 0, len(text)

    def flush():
        if buf:
            out.append(("n", "".join(buf)))
            del buf[:]

    while i < n:
        ch = text[i]
        if ch == "*":
            j = i
            while j < n and text[j] == "*":
                j += 1
            if j - i == 2 and j < n and not text[j].isspace():
                k = j
                found = None
                while True:
                    k = text.find("**", k)
                    if k < 0:
                        break
                    run_end = k
                    while run_end < n and text[run_end] == "*":
                        run_end += 1
                    if run_end - k == 2 and not text[k - 1].isspace() and k > j \
                            and any(c.isalnum() for c in text[j:k]):
                        found = k
                        break
                    k = run_end
                if found is not None:
                    flush()
                    out.append(("b", text[j:found]))
                    i = found + 2
                    continue
            buf.append(text[i:j])
            i = j
            continue
        if ch == "`" and i + 1 < n and not text[i + 1].isspace() and text[i + 1] != "`":
            k = i + 1
            found = None
            while True:
                k = text.find("`", k)
                if k < 0:
                    break
                if not text[k - 1].isspace() and text[k - 1] != "`" and text[k + 1:k + 2] != "`" \
                        and any(c.isalnum() for c in text[i + 1:k]):
                    found = k
                    break
                k += 1
            if found is not None:
                flush()
                out.append(("c", text[i + 1:found]))
                i = found + 1
                continue
        buf.append(ch)
        i += 1
    flush()
    return out


def plain(text, markup):
    """The text a reader sees: with markup on, without its ** and backtick markers."""
    return "".join(t for _, t in segments(text, markup))


def inline(text, markup=False):
    """Return (reportlab markup, plain text)."""
    fonts = load_fonts()
    parts = []
    for kind, t in segments(text, markup):
        if kind == "b" and covered(t, "bold"):
            parts.append("<b>%s</b>" % escape(t))
        elif kind == "c" and covered(t, "code"):
            parts.append('<font name="%s">%s</font>' % (fonts["code"]["name"], escape(t)))
        else:
            parts.append(escape(t))
    return "".join(parts), plain(text, markup)


def parse(text, path):
    """Return blocks: ('h', level, text, lineno) | ('p', text, lineno) |
    ('t', header, rows, lineno, [row linenos], [alignments]).

    It reads structure only and needs no font, so a malformed table is reported on any computer.
    """
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    blocks, para, para_start, i, n = [], [], 0, 0, len(lines)
    after_table = False  # true from the end of a table to the next line that is not blank

    def flush():
        if para:
            blocks.append(("p", "\n".join(para), para_start))
            del para[:]

    while i < n:
        line = lines[i].replace("\t", " ")
        st = line.strip()
        if not st:
            flush()
            i += 1
            continue
        if "|" in st and i + 1 < n and "|" in lines[i + 1] \
                and SEP_RE.match(lines[i + 1].strip()):
            flush()
            header = split_row(line)
            sep = split_row(lines[i + 1])
            if len(sep) != len(header):
                raise ToolError(EXIT_MALFORMED,
                                "%s:%d: separator row has %d cells, header has %d"
                                % (path, i + 2, len(sep), len(header)))
            rows, nums, j = [], [], i + 2
            while j < n:
                rl = lines[j].replace("\t", " ")
                if not rl.strip() or "|" not in rl:
                    break  # blank line or a line with no pipe ends the table
                if inside_sep(rl):
                    raise ToolError(EXIT_MALFORMED,
                                    "%s:%d: separator row inside a table; "
                                    "add a blank line between tables" % (path, j + 1))
                cells = split_row(rl)
                if len(cells) != len(header):
                    raise ToolError(EXIT_MALFORMED,
                                    "%s:%d: row has %d cells, header has %d"
                                    % (path, j + 1, len(cells), len(header)))
                rows.append(cells)
                nums.append(j + 1)
                j += 1
            blocks.append(("t", header, rows, i + 1, nums, aligns_of(sep)))
            i = j
            after_table = True
            continue
        first_after_table, after_table = after_table, False
        if st.startswith("|"):
            raise ToolError(EXIT_MALFORMED,
                            "%s:%d: line starts with '|' but is not part of a table "
                            "(a table needs a header row, then a separator row, with no blank "
                            "line inside it); not rendered as a paragraph" % (path, i + 1))
        m = HEADING_RE.match(st)
        if m:
            flush()
            blocks.append(("h", len(m.group(1)), m.group(2), i + 1))
        else:
            # A pipe in would-be paragraph text may be a table the reader did not see, and printed
            # as a paragraph its rows run together with exit 0. So the two likely slips stop here.
            # The separator goes first: it names the line that is actually wrong.
            if PIPE_RE.search(st):
                if i + 1 < n and mistyped_sep(lines[i + 1]):
                    raise ToolError(EXIT_MALFORMED,
                                    "%s:%d: looks like a mistyped separator row (a separator looks like "
                                    "|---|---|); not rendered as a paragraph" % (path, i + 2))
                if first_after_table:
                    raise ToolError(EXIT_MALFORMED,
                                    "%s:%d: line holds a '|' after a table and a blank line; not rendered "
                                    "as a paragraph. Remove the blank line if it is a row, or put a heading "
                                    "above it if it is not" % (path, i + 1))
            if not para:
                para_start = i + 1
            para.append(st)
        i += 1
    flush()
    return blocks


def check_blocks(blocks, path, markup=False):
    """Refuse the first character, in reading order, that the font cannot draw faithfully."""
    for block in blocks:
        if block[0] == "h":
            texts = [(block[2], block[3])]
        elif block[0] == "p":
            texts = [(line, block[2] + k) for k, line in enumerate(block[1].split("\n"))]
        else:
            rows = zip([block[1]] + block[2], [block[3]] + block[4])
            texts = [(cell, number) for row, number in rows for cell in row]
        for text, number in texts:
            check_text(plain(text, markup), "%s:%d" % (path, number))


# -------------------------------------------------------------- rendering
def build_pdf(blocks, title, font_size, total_pages, markup=False, path=None):
    """Lay the blocks out once; return (PDF bytes, pages, tables, body rows).

    total_pages is what the footer prints after "of": "?" on the first pass, the count on the second.
    """
    from reportlab.lib.pagesizes import letter, landscape
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib import colors
    from reportlab.lib.units import inch
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, LongTable, TableStyle

    pagesize = landscape(letter)
    margin = 0.6 * inch
    avail = pagesize[0] - 2 * margin
    fonts = load_fonts()
    REG, BOLD = fonts["reg"]["name"], fonts["bold"]["name"]
    body = ParagraphStyle("b", fontName=REG, fontSize=font_size,
                          leading=font_size * 1.25, spaceAfter=font_size * 0.6)
    # splitLongWords=0: a run of characters with no whitespace is never broken. Column widths
    # are sized so each column holds its longest such token (see plan_table).
    cell = ParagraphStyle("c", parent=body, spaceAfter=0, splitLongWords=0)
    from reportlab.pdfbase.pdfmetrics import stringWidth
    from reportlab.platypus.paragraph import split as layout_split
    from reportlab.platypus import CondPageBreak
    from reportlab.platypus.doctemplate import LayoutError

    class KeepBreak(CondPageBreak):
        # zero-size and space-transparent: the paragraph spacing around it is exactly what it
        # would be without it (a plain CondPageBreak would add 5.4 pt before a heading)
        _ZEROSIZE = 1
        _SPACETRANSFER = True

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=pagesize, leftMargin=margin, rightMargin=margin,
                            topMargin=margin, bottomMargin=0.7 * inch,
                            title=title or "", author="", creator="md_table_pdf")
    frame_h = doc.height - 12  # the default frame pads 6 pt top and bottom

    def bold_face(text):
        # bold where the bold face has every glyph, else the regular face (never drop a glyph)
        return BOLD if covered(plain(text, markup), "bold") else REG

    def P(text, style, face=None, align=None):
        kw = {}
        if face:
            kw["fontName"] = face
        if align:
            kw["alignment"] = align
        if kw:
            style = ParagraphStyle("x", parent=style, **kw)
        return Paragraph(inline(text, markup)[0], style)

    def head_style(lvl, keep=1):
        sz = font_size + max(7 - 2 * lvl, 0) + (1 if lvl < 6 else 0)
        return ParagraphStyle("h%d" % lvl, parent=body, fontSize=sz, leading=sz * 1.2,
                              spaceBefore=font_size, keepWithNext=keep)

    def heads_into_table(k):
        """True if block k (a heading) is followed, through further headings only, by a table."""
        while k < len(blocks) and blocks[k][0] == "h":
            k += 1
        return k < len(blocks) and blocks[k][0] == "t"

    ttl = ParagraphStyle("t", parent=body, fontSize=font_size + 7,
                         leading=(font_size + 7) * 1.2, spaceAfter=font_size)

    def token_width(tok, faces, fs):
        return max(stringWidth(tok, f, fs) for f in faces)

    def plan_table(tno, b):
        """Return (font size, column widths) for table `b`.
        Each column's minimum width is its longest unbreakable token (as the line breaker
        splits: whitespace only) plus the 8 pt of cell padding. If the minimums do not fit
        the page width the table's font is reduced in FONT_STEP steps to FONT_FLOOR (never
        below the requested size if that is already smaller); past that, exit 3."""
        header, rows = b[1], b[2]
        nums = [b[3]] + list(b[4])
        ncol = len(header)
        weights = []
        for c in range(ncol):
            col = [header[c]] + [r[c] for r in rows]
            longest = max(len(plain(x, markup)) for x in col)
            word = max(len(w) for x in col for w in (plain(x, markup).split() or [""]))
            weights.append(max(min(longest, 80), min(word, 30), 4))
        tot = float(sum(weights))
        minw = 0.45 * inch
        base = [max(minw, avail * w / tot) for w in weights]
        scale = avail / sum(base)
        base = [w * scale for w in base]

        # tokens per column with the faces they may print in
        body_faces = [REG, BOLD, fonts["code"]["name"]] if markup else [REG]
        toks = [[] for _ in range(ncol)]  # (token, faces, source line)
        for ri, row in enumerate([header] + list(rows)):
            for c, x in enumerate(row):
                faces = ([bold_face(x)] + ([REG, BOLD, fonts["code"]["name"]] if markup else [])
                         ) if ri == 0 else body_faces
                for tk in layout_split(plain(x, markup)):
                    if tk:
                        toks[c].append((tk, faces, nums[ri]))
        fs = font_size
        floor = min(FONT_FLOOR, font_size)
        while True:
            req = [max([token_width(tk, fc, fs) for tk, fc, _ in col] or [0.0]) + 8 + 0.5
                   for col in toks]
            if sum(req) <= avail:
                break
            if fs <= floor + 1e-9:
                big = max(((len(tk), ln, c) for c, col in enumerate(toks) for tk, _, ln in col),
                          key=lambda z: z[0])
                raise ToolError(
                    EXIT_MALFORMED,
                    "%s:%d: table %d: longest unbreakable token is %d characters (column %d); "
                    "the columns' minimum widths total %.0f pt but the page allows %.0f pt, even at "
                    "the minimum table font size of %g pt; refusing to break the token"
                    % (path or "input", big[1], tno, big[0], big[2] + 1, sum(req), avail, floor))
            fs = max(floor, fs - FONT_STEP)
        if all(base[c] >= req[c] for c in range(ncol)):
            return fs, base
        fixed = {}
        while True:
            free = [c for c in range(ncol) if c not in fixed]
            if not free:
                s = sum(fixed.values())
                return fs, [fixed[c] * avail / s for c in range(ncol)]
            rest = avail - sum(fixed.values())
            ftot = float(sum(base[c] for c in free))
            new = {c: rest * base[c] / ftot for c in free}
            bad = [c for c in free if new[c] < req[c]]
            if not bad:
                new.update(fixed)
                return fs, [new[c] for c in range(ncol)]
            for c in bad:
                fixed[c] = req[c]

    story, rows_total, tables = [], 0, 0
    tallest = (0.0, 0)  # the tallest table row with its header, and its line: for the error below
    kinds = []      # parallel to story: "h", "p", "t" or "x" (spacer / title)
    first_rows = {}   # story index of a table -> height of its header row + first body row
    if title:
        story.append(P(title, ttl, bold_face(title)))
        kinds.append("x")
    for bi, b in enumerate(blocks):
        if b[0] == "h":
            story.append(P(b[2], head_style(b[1], 0 if heads_into_table(bi) else 1),
                           bold_face(b[2])))
            kinds.append("h")
        elif b[0] == "p":
            story.append(P(b[1].replace("\n", " "), body))
            kinds.append("p")
        else:
            header, rows = b[1], b[2]
            aligns = b[5] if len(b) > 5 else [0] * len(header)
            tables += 1
            rows_total += len(rows)
            tfs, widths = plan_table(tables, b)
            tcell = cell if tfs == font_size else ParagraphStyle(
                "c%g" % tfs, parent=cell, fontSize=tfs, leading=tfs * 1.25)
            if tfs != font_size and total_pages == "?":  # first of the two passes only
                sys.stderr.write("note: table %d set at %g pt (requested %g pt) so that no "
                                 "word is broken across lines\n" % (tables, tfs, font_size))
            data = [[P(h, tcell, bold_face(h), aligns[k]) for k, h in enumerate(header)]]
            for r in rows:
                data.append([P(x, tcell, None, aligns[k]) for k, x in enumerate(r)])
            t = LongTable(data, colWidths=widths, repeatRows=1)
            t.setStyle(TableStyle([
                ("GRID", (0, 0), (-1, -1), 0.6, colors.black),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E0E0E0")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]))
            t.wrap(avail, 10 ** 6)  # fills t._rowHeights at the real column widths
            rh = t._rowHeights
            first_rows[len(story)] = rh[0] + (rh[1] if len(rh) > 1 else 0)
            for height, number in zip(rh[1:], b[4]):
                tallest = max(tallest, (rh[0] + height, number))
            story.append(t)
            kinds.append("t")
            story.append(Spacer(1, font_size))
            kinds.append("x")

    # Keep-with-next for a heading chain that is followed directly by a table. Reportlab's
    # keepWithNext wraps heading + the WHOLE table in KeepTogether, which pushes the table to
    # the next page whenever it is taller than the space left (the cause of the wasted first
    # page). Instead, break the page only if the chain plus the table's header row and first
    # body row do not fit in the space left; otherwise the table starts where it is and splits
    # row by row (header repeats). A chain is the headings in a row; it is measured once, at
    # its first heading.
    out, i = [], 0
    while i < len(story):
        if kinds[i] == "h" and (i == 0 or kinds[i - 1] != "h"):
            j, need = i, 0.0
            while j < len(story) and kinds[j] == "h":
                st = story[j].style
                # the frame collapses this heading's space-before against the previous
                # flowable's space-after, so only the excess is needed
                prev_sa = getattr(getattr(story[j - 1], "style", None), "spaceAfter", 0) if j else 0
                need += (story[j].wrap(avail, 10 ** 6)[1] + max(st.spaceBefore - prev_sa, 0)
                         + st.spaceAfter)
                j += 1
            if j < len(story) and kinds[j] == "t":
                need += first_rows[j]
                out.append(KeepBreak(min(need, frame_h - 1)))
        out.append(story[i])
        i += 1
    story = out

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont(REG, 8)
        canvas.drawCentredString(pagesize[0] / 2.0, 0.35 * inch,
                                 "page %d of %s" % (doc.page, total_pages))
        canvas.restoreState()

    try:
        doc.build(story, onFirstPage=footer, onLaterPages=footer)
    except LayoutError as error:
        if tallest[0] <= frame_h:
            raise
        raise ToolError(
            EXIT_UNEXPECTED,
            "%s:%d: this table row is taller than a page, and a row cannot be split. Break its longest "
            "cell into two rows, or give a smaller --font-size" % (path or "input", tallest[1])) from error
    return buf.getvalue(), doc.page, tables, rows_total


def render(blocks, title, font_size, markup=False, path=None):
    """Lay out twice: the second pass knows how many pages there are, for "page x of y"."""
    _, pages, _, _ = build_pdf(blocks, title, font_size, "?", markup, path)
    data, pages2, tables, rows = build_pdf(blocks, title, font_size, pages, markup, path)
    if pages2 != pages:
        raise RuntimeError("page count changed between passes")
    return data, pages, tables, rows


def _tokens(text):
    """The words of a text, as the page text can be split into them."""
    return text.replace(ZWSP, "").split()


# How a failed self-check ends: what did not happen, and that the input is not to blame.
_SELF_CHECK_END = (
    ". No PDF was written. This is a fault in the tool, not in your file; you can report it, without "
    "the file, at " + console.ISSUES_URL)


def _match_at(stream, skip, j, toks):
    """Match one cell's tokens as whole tokens starting at stream[j]; return end or None.
    A long word the layout split across lines may span several stream tokens."""
    for t in toks:
        if j >= len(stream) or j in skip:
            return None
        if stream[j] == t:
            j += 1
            continue
        if len(t) >= 4 and t.startswith(stream[j]):
            k, acc = j, ""
            while k < len(stream) and k not in skip and len(acc) < len(t):
                acc += stream[k]
                k += 1
            if acc == t:
                j = k
                continue
        return None
    return j


def verify(pdf_bytes, blocks, pages, title=None, markup=False, path=None):
    """Ordered, token-boundary check. Page text is read back in page order (footers and the
    repeated header rows at the top of continuation pages removed, both known because this
    tool placed them); then title, headings, paragraphs and every table cell are walked in
    document order and each must be found, as whole tokens, after the previous match.
    Fail with status 5, naming the input line, and not its text, that was not found."""
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(pdf_bytes))
    if len(reader.pages) != pages:
        raise ToolError(EXIT_UNEXPECTED, "verification failed: page count mismatch" + _SELF_CHECK_END)
    stream, starts = [], []
    for k, pg in enumerate(reader.pages, 1):
        lines = [ln for ln in (pg.extract_text() or "").split("\n") if ln.strip()]
        foot = "page %d of %d" % (k, pages)
        if lines and lines[0].strip() == foot:
            lines = lines[1:]
        elif lines and lines[-1].strip() == foot:
            lines = lines[:-1]
        else:
            raise ToolError(EXIT_UNEXPECTED,
                            "verification failed: footer missing on page %d" % k + _SELF_CHECK_END)
        starts.append(len(stream))
        for ln in lines:
            stream.extend(_tokens(ln))

    items = []  # (tokens, header tokens of owning table or None for non-body items, input line)
    if title:
        items.append((_tokens(plain(title, markup)), None, None))
    for b in blocks:
        if b[0] == "h":
            items.append((_tokens(plain(b[2], markup)), None, b[3]))
        elif b[0] == "p":
            items.append((_tokens(plain(b[1], markup)), None, b[2]))
        else:
            htoks = [t for c in b[1] for t in _tokens(plain(c, markup))]
            for c in b[1]:
                items.append((_tokens(plain(c, markup)), None, b[3]))
            for r, number in zip(b[2], b[4]):
                for c in r:
                    items.append((_tokens(plain(c, markup)), htoks, number))

    skips = {}

    def skip_for(htoks):
        key = tuple(htoks)
        if key not in skips:
            sk = set()
            for s0 in starts[1:]:
                if htoks and stream[s0:s0 + len(htoks)] == htoks:
                    sk.update(range(s0, s0 + len(htoks)))
            skips[key] = sk
        return skips[key]

    pos = 0
    for toks, htoks, number in items:
        if not toks:
            continue
        sk = skip_for(htoks) if htoks else set()
        end = None
        for j in range(pos, len(stream)):
            end = _match_at(stream, sk, j, toks)
            if end is not None:
                break
        if end is None:
            where = "the title" if number is None else "%s:%d" % (path or "input", number)
            raise ToolError(EXIT_UNEXPECTED, "verification failed: some text of %s is missing from the "
                            "finished PDF" % where + _SELF_CHECK_END)
        pos = end


# -------------------------------------------------------------------- cli
def run(args):
    """Check the options and the input, render, read the result back, and only then save it."""
    if args.out_pos is not None:
        if args.output is not None:
            raise ToolError(EXIT_USAGE, "give the output as a second argument or with -o, not both")
        if not args.out_pos.lower().endswith(".pdf"):
            raise ToolError(EXIT_USAGE, "second argument must be an output path ending in .pdf")
        args.output = args.out_pos
    inp = os.path.abspath(args.input)
    out = os.path.abspath(args.output) if args.output else os.path.splitext(inp)[0] + ".pdf"
    if not 4 <= args.font_size <= 30:
        raise ToolError(EXIT_USAGE, "--font-size must be between 4 and 30, got %g" % args.font_size)
    if args.title:
        need_packages(EXIT_UNEXPECTED, "reportlab", "pypdf")
        try:
            check_text(plain(args.title, args.markup), "--title")
        except ToolError as e:
            raise ToolError(EXIT_USAGE, "--title: " + e.message)
    if out == inp or (os.path.exists(out) and os.path.exists(inp) and os.path.samefile(out, inp)):
        raise ToolError(EXIT_USAGE, "refusing to overwrite the input file. Give -o another name")
    # Without -o the output takes the input's name, so a PDF someone else made is easy to hit by
    # accident: replacing one has to be asked for. lexists also counts a link that leads nowhere,
    # which saving would replace. A folder is left to the "not writable" message below.
    if not args.overwrite and os.path.lexists(out) and not os.path.isdir(out):
        raise ToolError(EXIT_USAGE, "%s already exists. Give --overwrite to replace it, or -o another name" % out)
    try:
        with open(inp, "rb") as f:
            raw = f.read()
        text = raw.decode("utf-8-sig")
    except OSError as e:
        raise ToolError(EXIT_USAGE, "cannot read input %s: %s. Check the path" % (inp, e.strerror)) from e
    except UnicodeDecodeError as e:
        line = raw[:e.start].replace(b"\r\n", b"\n").replace(b"\r", b"\n").count(b"\n") + 1
        raise ToolError(EXIT_USAGE, "cannot read input %s as UTF-8: the first byte that does not fit is on "
                        "line %d. Save the file again as UTF-8 text" % (inp, line)) from e
    blocks = parse(text, inp)
    if not any(b[0] == "t" for b in blocks):
        raise ToolError(EXIT_USAGE, "no markdown table found in %s. A table is a header row, then a row "
                        "such as |---|---|, then its rows, with no blank line between them" % inp)
    need_packages(EXIT_UNEXPECTED, "reportlab", "pypdf")
    check_blocks(blocks, inp, args.markup)
    outdir = os.path.dirname(out)
    if os.path.isdir(out) or not os.path.isdir(outdir) or not os.access(outdir, os.W_OK | os.X_OK):
        raise ToolError(EXIT_UNWRITABLE, "output not writable: %s. Give -o a file in a folder that exists "
                        "and that you can write in" % out)

    data, pages, tables, rows = render(blocks, args.title, args.font_size, args.markup, inp)
    verify(data, blocks, pages, args.title, args.markup, inp)

    tmp = None
    try:
        fd, tmp = tempfile.mkstemp(prefix=".md_table_pdf-", suffix=".tmp", dir=outdir)
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.replace(tmp, out)
        tmp = None
    except OSError as e:
        raise ToolError(EXIT_UNWRITABLE, "output not writable: %s (%s)" % (out, e.strerror)) from e
    finally:
        if tmp and os.path.exists(tmp):
            os.unlink(tmp)
    console.write("stdout", "%s\n%d tables, %d body rows, %d pages\n" % (out, tables, rows, pages))
    return EXIT_OK


def main(argv=None):
    """Read the command line, run the tool, and return its exit status."""
    ap = argparse.ArgumentParser(
        prog="md_table_pdf.py",
        description="Render the pipe tables of a Markdown file to a landscape US Letter PDF.",
        epilog="Exit status: 0 done; 2 usage or input; 3 malformed input; 4 output; 5 no font, a failed "
               "self-check or a fault in the tool. The rules are in pdf/md-table-pdf/README.md.")
    ap.add_argument("input", metavar="INPUT.md", help="a UTF-8 Markdown file with at least one table")
    ap.add_argument("out_pos", nargs="?", metavar="OUT.pdf",
                    help="output path; same as -o OUT.pdf (not allowed together with -o; must end in .pdf)")
    ap.add_argument("-o", "--output", metavar="OUT.pdf",
                    help="output path (default: beside the input, with the same name)")
    ap.add_argument("--overwrite", action="store_true", help="replace an existing output PDF")
    ap.add_argument("--title", metavar="TEXT", help="a title above the first block, and in the PDF's details")
    ap.add_argument("--font-size", type=float, default=9.0, metavar="N",
                    help="4 to 30 points (default %(default)g); a table too wide for the page is set smaller")
    ap.add_argument("--markup", action="store_true",
                    help="render **bold** and `code` (flanked, with a letter or digit inside). "
                         "This removes ** and backticks when they form markers, so literal "
                         "mode is the default for exactly that reason")
    try:
        args = ap.parse_args(argv)  # argparse prints usage errors and exits 2
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else EXIT_USAGE
    return run_tool("md_table_pdf", lambda: run(args), "no PDF was written")


if __name__ == "__main__":
    sys.exit(main())
