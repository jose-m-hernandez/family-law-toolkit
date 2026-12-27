#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Jose Miguel Hernandez
"""page-render: selected pages of a PDF as PNG images, with a contact sheet and a manifest.

    python3 pdf/page-render/page_render.py INPUT.pdf --pages 1-3,9 -o OUTDIR

It is for reading and citing a scan, so the one thing it must never do is show the wrong page. pypdf
alone picks page N; poppler renders it twice, from a one-page copy and from the whole file; and the
two images must be identical, or nothing is written. README.md beside this file explains the checks.

Needs pypdf and poppler. Python 3.9 or later. Exit status: 0 done; 2 usage, input or poppler; 3 page
spec; 4 output folder; 5 a check failed or a fault in the tool.

Reading order: run() is the whole sequence; read_pdf() and check_page_tree() decide whether the file
can be trusted; extract_single() and check_extracted() isolate one page; render_one() calls poppler.
"""
import argparse
import fnmatch
import glob
import hashlib
import html
import logging
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pdf_common import ToolError as Fail, console, find_poppler, need_packages, run_tool  # noqa: E402

PNG_SIG = b"\x89PNG\r\n\x1a\n"
MANIFEST = "manifest.tsv"
MANIFEST_HEADER = "page\tfile\twidth_px\theight_px\tsha256\ttext_check"
SHEET = "contact_sheet.html"
PAGES_HINT = "Write pages as numbers and ranges, such as 1-3,9, or all."
RESAVE_HINT = "Open it in a PDF viewer, print or export it to a new PDF, and use that."


def parse_pages(spec, total):
    """The pages a spec such as 1-3,9 names, sorted, once each, from 1. Fail(3) on anything bad."""
    spec = spec.strip()
    if spec.lower() == "all":
        return list(range(1, total + 1))
    if not spec:
        raise Fail(3, "--pages is empty. " + PAGES_HINT)
    pages = set()
    for part in spec.split(","):
        part = part.strip()
        bits = part.split("-")
        if len(bits) > 2 or not all(re.match(r"[0-9]+\Z", b.strip()) for b in bits):
            raise Fail(3, "--pages has a part that is not a page or a range: %r. %s" % (part, PAGES_HINT))
        lo = int(bits[0])
        hi = int(bits[1]) if len(bits) == 2 else lo
        if lo < 1 or hi < lo:
            raise Fail(3, "--pages has a range that starts below 1 or runs backwards: %r. %s"
                       % (part, PAGES_HINT))
        if hi > total:
            raise Fail(3, "--pages asks for page %d, and the PDF has %d page(s)" % (hi, total))
        pages.update(range(lo, hi + 1))
    return sorted(pages)


def pdfinfo(path, extra, what):
    """Run pdfinfo; return stdout text. Fail(2) if poppler cannot read the file."""
    exe = find_poppler("pdfinfo")
    r = subprocess.run([exe] + extra + [path], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode != 0:
        first = (r.stderr.decode("utf-8", "replace").strip().splitlines() or ["no message"])[0]
        raise Fail(2, "poppler cannot read the PDF (%s): %s. %s" % (what, first.rstrip("."), RESAVE_HINT))
    return r.stdout.decode("utf-8", "replace")


def check_page_tree(reader):
    """Walk /Root /Pages with raw objects. Fail(5) on any malformed node, cycle, or /Count mismatch."""
    def bad(path):
        return Fail(5, "malformed page tree at %s: refusing; repair the PDF first, because the page "
                    "numbers cannot be trusted. %s" % (path, RESAVE_HINT))

    seen = set()

    def walk(ref, path, depth):
        if depth > 64:
            raise bad(path)
        try:
            obj = ref.get_object()
        except Exception:
            raise bad(path)
        key = (getattr(ref, "idnum", None), getattr(ref, "generation", None))
        if key[0] is not None:
            if key in seen:
                raise bad(path)  # cycle or a node reachable twice
            seen.add(key)
        if not hasattr(obj, "get"):
            raise bad(path)
        typ = obj.get("/Type")
        if typ == "/Page":
            return 1
        if typ != "/Pages":
            raise bad(path)
        kids = obj.get("/Kids")
        kids = kids.get_object() if kids is not None and hasattr(kids, "get_object") else kids
        if not isinstance(kids, list):
            raise bad(path)
        n = 0
        for i, kid in enumerate(kids):
            n += walk(kid, "%s/Kids[%d]" % (path, i), depth + 1)
        cnt = obj.get("/Count")
        if cnt is None or int(cnt) != n:
            raise bad(path)
        return n

    root = reader.trailer["/Root"]
    pages = root.get("/Pages") if hasattr(root, "get") else None
    if pages is None:
        raise bad("/Root/Pages")
    walk(pages, "/Root/Pages", 0)


def read_pdf(path):
    """Open the PDF and return (pypdf reader, page count), or refuse it.

    pypdf reports encryption, the page tree and a page count; poppler must agree on the count.
    """
    from pypdf import PdfReader
    if not console.debug_on():  # pypdf logs what it repairs; what matters here is checked below
        logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    try:
        reader = PdfReader(path)
        if reader.is_encrypted:
            raise Fail(2, "PDF is encrypted: %s. Save a copy that opens without a password." % path)
        check_page_tree(reader)
        pypdf_total = len(reader.pages)
    except Fail:
        raise
    except Exception as e:
        raise Fail(2, "pypdf cannot read %s (%s). %s" % (path, type(e).__name__, RESAVE_HINT)) from e
    m = re.search(r"^Pages:\s+(\d+)\s*$", pdfinfo(path, [], "page count"), re.M)
    if not m:
        raise Fail(5, "pdfinfo did not report a page count")
    total = int(m.group(1))
    if pypdf_total != total:
        raise Fail(5, "page count disagreement between pypdf (%d) and poppler (%d): refusing. %s"
                   % (pypdf_total, total, RESAVE_HINT))
    if total < 1:
        raise Fail(2, "the PDF has no pages: %s" % path)
    return reader, total


def page_geometry(path, page):
    """Poppler's view of one page: (x0, y0, x1, y1, rotation), CropBox as reported by pdfinfo."""
    out = pdfinfo(path, ["-f", str(page), "-l", str(page), "-box"], "page %d" % page)
    box = re.search(r"^Page\s+%d\s+CropBox:\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)\s*$" % page, out, re.M)
    rot = re.search(r"^Page\s+%d\s+rot:\s+(-?\d+)\s*$" % page, out, re.M)
    if not box or not rot:
        raise Fail(5, "pdfinfo did not report CropBox/rotation for page %d" % page)
    x0, y0, x1, y1 = [float(v) for v in box.groups()]
    return (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1), int(rot.group(1)) % 360)


def pypdf_geometry(pg):
    """pypdf's view: CropBox (default MediaBox) clipped to MediaBox, as poppler does; effective /Rotate."""
    mb, cb = pg.mediabox, pg.cropbox
    x0, y0 = max(float(cb.left), float(mb.left)), max(float(cb.bottom), float(mb.bottom))
    x1, y1 = min(float(cb.right), float(mb.right)), min(float(cb.top), float(mb.top))
    return (x0, y0, x1, y1, int(pg.rotation or 0) % 360)


def geometry_mismatch(pypdf_g, poppler_g):
    """None if the two agree (box within 0.5 pt, same rotation), else a description. Accepts (w,h,rot) or 5-tuples."""
    if len(pypdf_g) == 3:
        a = (0, 0, pypdf_g[0], pypdf_g[1], pypdf_g[2])
        b = (0, 0, poppler_g[0], poppler_g[1], poppler_g[2])
    else:
        a, b = pypdf_g, poppler_g
    if a[4] != b[4]:
        return "rotation %d (pypdf) vs %d (poppler)" % (a[4], b[4])
    if any(abs(x - y) > 0.5 for x, y in zip(a[:4], b[:4])):
        return "page box %s (pypdf) vs %s (poppler)" % (
            [round(v, 2) for v in a[:4]], [round(v, 2) for v in b[:4]])
    return None


def expected_points(g):
    """The width and height, in points, that a page of geometry g draws at."""
    w, h = g[2] - g[0], g[3] - g[1]
    return (h, w) if g[4] % 180 == 90 else (w, h)


def texts_agree(a, b):
    """False only when both texts are non-empty and differ after whitespace normalisation."""
    ta, tb = a.split(), b.split()
    if not ta or not tb:
        return True  # image-only (or one engine saw nothing): the one-sided rule handles the latter
    return ta == tb


def empty_side(poppler_txt, pypdf_txt):
    """(engine_with_nothing, engine_with_text) when exactly one side is empty, else None."""
    pe, ye = not poppler_txt.strip(), not pypdf_txt.strip()
    if pe and not ye:
        return ("poppler", "pypdf")
    if ye and not pe:
        return ("pypdf", "poppler")
    return None


def poppler_text(path, page):
    """The text pdftotext finds on one page, which may be none. Fail(2) if pdftotext fails.

    A failed run must not read as a page with no text: two failures would give two empty texts, and
    the hard text check would pass without having compared anything.
    """
    exe = find_poppler("pdftotext")
    r = subprocess.run([exe, "-f", str(page), "-l", str(page), path, "-"],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode != 0:
        first = (r.stderr.decode("utf-8", "replace").strip().splitlines() or ["no message"])[0]
        raise Fail(2, "poppler cannot read the PDF (%s): %s. %s" % ("text", first.rstrip("."), RESAVE_HINT))
    return r.stdout.decode("utf-8", "replace")


def check_userunit(reader, pages):
    """Refuse requested pages whose /UserUnit is not 1, before anything is written."""
    for p in pages:
        uu = reader.pages[p - 1].get("/UserUnit")
        try:
            uu = 1.0 if uu is None else float(uu)
        except (TypeError, ValueError):
            raise Fail(3, "page %d has an unreadable /UserUnit; refusing to render at an unknown scale. %s"
                       % (p, RESAVE_HINT))
        if uu != 1.0:
            raise Fail(3, "page %d has /UserUnit %g (not 1); refusing to render at a wrong scale. %s"
                       % (p, uu, RESAVE_HINT))


def extract_single(reader, page, tmp):
    """pypdf alone selects page N: clone the whole document (catalog, /OCProperties, /AcroForm, /Names
    survive), drop every other page, write a one-page PDF. Poppler never chooses the page."""
    from pypdf import PdfReader, PdfWriter
    w = PdfWriter(clone_from=reader)
    for i in range(len(w.pages) - 1, -1, -1):
        if i != page - 1:
            w.remove_page(i)
    path = os.path.join(tmp, "one-%04d.pdf" % page)
    with open(path, "wb") as f:
        w.write(f)
    chk = PdfReader(path)
    if len(chk.pages) != 1:
        raise Fail(5, "extracted file for page %d has %d pages, expected 1" % (page, len(chk.pages)))

    def content(pg):
        c = pg.get_contents()
        return c.get_data() if c is not None else b""

    if content(chk.pages[0]) != content(reader.pages[page - 1]):
        raise Fail(5, "extracted page %d content differs from the source page, refusing" % page)
    return path


def png_pixels(path):
    """(IHDR bytes, decompressed IDAT pixel data): compares what is drawn, not file bytes."""
    import zlib
    with open(path, "rb") as f:
        d = f.read()
    if d[:8] != PNG_SIG:
        raise ValueError("not a PNG: %s" % path)
    i, ihdr, idat = 8, b"", b""
    while i + 8 <= len(d):
        n = struct.unpack(">I", d[i:i + 4])[0]
        t, body = d[i + 4:i + 8], d[i + 8:i + 8 + n]
        if t == b"IHDR":
            ihdr = body
        elif t == b"IDAT":
            idat += body
        i += 12 + n
    return ihdr, zlib.decompress(idat)


def check_extracted(reader, page, one, full_pdf):
    """Verify the one-page file really is page N; return poppler's geometry for it."""
    from pypdf import PdfReader
    m = re.search(r"^Pages:\s+(\d+)\s*$", pdfinfo(one, [], "extracted page %d" % page), re.M)
    if not m or int(m.group(1)) != 1:
        raise Fail(5, "extracted file for page %d does not have exactly one page" % page)
    g = page_geometry(one, 1)
    bad = geometry_mismatch(pypdf_geometry(reader.pages[page - 1]), g)
    if bad:
        raise Fail(5, "page %d: extracted page differs from the source page (%s), refusing" % (page, bad))
    try:
        ptxt = PdfReader(one).pages[0].extract_text() or ""
    except Exception:
        ptxt = ""
    ptxt_poppler = poppler_text(one, 1)
    if not texts_agree(ptxt_poppler, poppler_text(full_pdf, page)):  # hard: poppler vs poppler
        raise Fail(5, "page %d: the one-page copy and the full document give different text, refusing" % page)
    status = text_status(ptxt_poppler, ptxt, bool(reader.pages[page - 1].get("/Annots")))
    if status in ("differ", "one-empty"):  # advisory only: pixel identity and the tree check decide page identity
        print("page_render: warning: page %d: text %s between pypdf and poppler" % (page, status), file=sys.stderr)
    return g, status


def text_status(poppler_txt, pypdf_txt, has_annots):
    """agree / differ / one-empty / skipped-annots (pypdf omits form-field text poppler draws)."""
    if has_annots:
        return "skipped-annots"
    if empty_side(poppler_txt, pypdf_txt):
        return "one-empty"
    return "agree" if texts_agree(poppler_txt, pypdf_txt) else "differ"


def png_dims(path):
    """The width and height in an image's own header."""
    with open(path, "rb") as f:
        head = f.read(24)
    if len(head) < 24 or head[:8] != PNG_SIG or head[12:16] != b"IHDR":
        raise ValueError("not a valid PNG: %s" % path)
    return struct.unpack(">II", head[16:24])


def sha256(path):
    """The file's sha256, as hex digits."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def manifest_of_another_pdf(outdir, stem):
    """True when OUTDIR's manifest lists images that this PDF's name does not explain."""
    try:
        with open(os.path.join(outdir, MANIFEST), encoding="utf-8") as f:
            rows = f.read().split("\n")[1:]
    except (OSError, UnicodeDecodeError):
        return False
    own = re.compile(re.escape(stem) + r"-p[0-9]{4,}\.png\Z")
    return any(not own.match((row.split("\t") + [""])[1]) for row in rows if row)


def prepare_outdir(outdir, stem, names, overwrite):
    """Make OUTDIR and check it before anything is rendered. Fail(4) when this run cannot leave it
    holding exactly its own files. Nothing in it is ever deleted."""
    try:
        os.makedirs(outdir, exist_ok=True)
        if not os.access(outdir, os.W_OK | os.X_OK):
            raise OSError("not writable")
        probe = tempfile.mkstemp(dir=outdir, prefix=".probe-")
        os.close(probe[0])
        os.unlink(probe[1])
    except OSError as e:
        raise Fail(4, "OUTDIR not writable: %s (%s). Give -o a folder you can write in."
                   % (outdir, e.strerror or e)) from e
    pattern = glob.escape(stem) + "-p*.png"
    existing = [n for n in os.listdir(outdir)
                if fnmatch.fnmatchcase(n, pattern) or n in (MANIFEST, SHEET)]
    wanted = set(names)
    if overwrite:
        # files this run overwrites are fine; any other <stem>-p*.png would sit stale beside the new ones
        bad = [n for n in existing if n not in wanted and n not in (MANIFEST, SHEET)]
    else:
        bad = existing
    if overwrite and not bad and manifest_of_another_pdf(outdir, stem):
        raise Fail(4, "OUTDIR holds the %s of another PDF, and --overwrite would replace it; nothing "
                   "was written. Choose an empty OUTDIR" % MANIFEST)
    if bad:
        raise Fail(4, "OUTDIR already holds %d file(s) this run would not cleanly replace, e.g. %s; "
                   "nothing was deleted. Choose an empty OUTDIR%s"
                   % (len(bad), sorted(bad)[0], "" if overwrite else " (or --overwrite for an exact re-run)"))


def render_one(pdftoppm, pdf, page, dpi, tmp):
    """Render a single page; -singlefile gives a predictable name, which we verify."""
    for old in os.listdir(tmp):
        if old.startswith("pg"):
            os.unlink(os.path.join(tmp, old))
    cmd = [pdftoppm, "-png", "-r", str(dpi), "-f", str(page), "-l", str(page),
           "-cropbox", "-singlefile", pdf, os.path.join(tmp, "pg")]
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    err = r.stderr.decode("utf-8", "replace").strip()
    if r.returncode != 0 or err:
        first = (err.splitlines() or ["exit %d" % r.returncode])[0]
        raise Fail(5, "pdftoppm reported a problem on page %d: %s. No image was written, because the page may "
                   "not be drawn as it should be. %s" % (page, first.rstrip("."), RESAVE_HINT))
    produced = sorted(n for n in os.listdir(tmp) if n.startswith("pg"))
    if produced != ["pg.png"]:
        raise Fail(5, "pdftoppm produced unexpected files for page %d: %r" % (page, produced))
    return os.path.join(tmp, "pg.png")


def write_sheet(path, stem, rows):
    """The contact sheet: a small picture of every page, each a link to the image beside it."""
    parts = ["<!doctype html><meta charset='utf-8'><title>%s contact sheet</title>" % html.escape(stem),
             "<style>body{font-family:sans-serif}figure{display:inline-block;margin:8px;text-align:center}"
             "img{width:220px;border:1px solid #888}</style>",
             "<h1>%s: %d page(s)</h1>" % (html.escape(stem), len(rows))]
    for page, fname, w, h in rows:
        ref = html.escape(urllib.parse.quote(fname), True)
        parts.append("<figure><a href='%s'><img src='%s' alt='page %d'></a>"
                     "<figcaption>Page %d<br><small>%dx%d px</small></figcaption></figure>"
                     % (ref, ref, page, page, w, h))
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(parts) + "\n")


def write_manifest(path, rows, folder):
    """One line per page; the images are in `folder`, so that each sha256 is the finished file's."""
    with open(path, "w", encoding="utf-8") as f:
        f.write(MANIFEST_HEADER + "\n")
        for page, fname, w, h, text_check in rows:
            f.write("%d\t%s\t%d\t%d\t%s\t%s\n"
                    % (page, fname, w, h, sha256(os.path.join(folder, fname)), text_check))


def rendered_page(reader, pdf, page, dpi, tmp, pdftoppm):
    """Render one page two ways and check they agree; return (image path, width, height, text check).

    Fail(5) on any disagreement: between the two images, or between the image and the page's size.
    """
    one = extract_single(reader, page, tmp)
    g, text_check = check_extracted(reader, page, one, pdf)
    # The page tree is validated, so poppler's page N of the whole file is pypdf's page N: a second,
    # independent path to the same picture.
    full = os.path.join(tmp, "full-%04d.png" % page)
    os.replace(render_one(pdftoppm, pdf, page, dpi, tmp), full)
    src = render_one(pdftoppm, one, 1, dpi, tmp)
    try:
        same = png_pixels(src) == png_pixels(full)
    except Exception:
        same = False
    os.unlink(full)
    if not same:
        raise Fail(5, "render mismatch on page %d: the one-page copy and the full document render "
                   "differently, refusing. %s" % (page, RESAVE_HINT))
    w, h = png_dims(src)
    points = expected_points(g)
    ew, eh = points[0] * dpi / 72.0, points[1] * dpi / 72.0
    if abs(w - ew) > 2 or abs(h - eh) > 2:
        raise Fail(5, "page %d is %dx%d px, expected about %.0fx%.0f; refusing. %s"
                   % (page, w, h, ew, eh, RESAVE_HINT))
    return src, w, h, text_check


def run(args):
    """Check everything that can be checked, render every page into a staging folder, then move the
    images, the manifest and the contact sheet into OUTDIR together."""
    if not 72 <= args.dpi <= 600:
        raise Fail(2, "--dpi must be 72-600, got %d" % args.dpi)
    pdf = os.path.abspath(args.input)
    if not os.path.isfile(pdf):  # before poppler is looked for, so that a typing slip is what is reported
        raise Fail(2, "input not found: %s. Check the path" % pdf)
    need_packages(2, "pypdf")
    pdftoppm = find_poppler("pdftoppm")
    reader, total = read_pdf(pdf)
    pages = parse_pages(args.pages, total)
    check_userunit(reader, pages)
    stem = os.path.splitext(os.path.basename(pdf))[0]
    if re.search(r"[\t\r\n]", stem):
        raise Fail(2, "the PDF's name holds a tab or a line break, which the manifest cannot list. "
                   "Rename the file")
    names = ["%s-p%04d.png" % (stem, p) for p in pages]
    outdir = os.path.abspath(args.output)
    prepare_outdir(outdir, stem, names + [MANIFEST, SHEET], args.overwrite)

    tmp = tempfile.mkdtemp(dir=outdir, prefix=".render-")
    done = os.path.join(tmp, "done")  # apart from the working files, whose names could clash
    try:
        os.mkdir(done)
        rows = []
        for page, name in zip(pages, names):
            src, w, h, text_check = rendered_page(reader, pdf, page, args.dpi, tmp, pdftoppm)
            os.replace(src, os.path.join(done, name))
            rows.append((page, name, w, h, text_check))
        write_manifest(os.path.join(done, MANIFEST), rows, done)
        write_sheet(os.path.join(done, SHEET), stem, [row[:4] for row in rows])
        for name in names + [MANIFEST, SHEET]:  # only after every page passed and both lists exist
            os.replace(os.path.join(done, name), os.path.join(outdir, name))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # Before success is printed: exactly the requested images are there.
    present = [n for n in os.listdir(outdir) if n in set(names)]
    if len(present) != len(pages):
        raise Fail(5, "count mismatch: requested %d, rendered %d" % (len(pages), len(present)))
    console.write("stdout", (
        "OK: rendered %d of %d page(s) at %d dpi -> %s\npages: %s\nmanifest: %s\ncontact sheet: %s\n"
        % (len(rows), total, args.dpi, outdir, ",".join(str(p) for p in pages),
           os.path.join(outdir, MANIFEST), os.path.join(outdir, SHEET))))
    return 0


def main(argv=None):
    """Read the command line, run the tool, and return its exit status."""
    ap = argparse.ArgumentParser(
        prog="page_render.py",
        description="Render chosen pages of a PDF to PNG images, with a contact sheet and a manifest.",
        epilog="Exit status: 0 done; 2 usage, input or poppler; 3 page spec; 4 output folder; 5 a check "
               "failed or a fault in the tool. The checks are explained in pdf/page-render/README.md.")
    ap.add_argument("input", metavar="INPUT.pdf", help="the PDF to read; it is never changed")
    ap.add_argument("--pages", required=True, help="pages to render, from 1: numbers and ranges such as "
                    "1-3,9, or all")
    ap.add_argument("--dpi", type=int, default=200, help="72 to 600 (default %(default)s)")
    ap.add_argument("-o", "--output", required=True, metavar="OUTDIR",
                    help="the folder to write in; it is made if it does not exist")
    ap.add_argument("--overwrite", action="store_true",
                    help="replace the files of an earlier run for the same PDF and pages")
    args = ap.parse_args(argv)  # argparse prints usage errors and exits 2
    return run_tool("page_render", lambda: run(args), "the run did not finish")


if __name__ == "__main__":
    sys.exit(main())
