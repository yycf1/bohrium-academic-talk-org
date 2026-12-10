#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""org_export — export the deck, verify the render, and publish previews.

Steps:
  1. PPTX -> PDF via soffice/libreoffice (headless). Probes common binary
     names; records honest degradation when no converter exists. An already
     converted PDF can be passed with --pdf (e.g. from a platform
     office-renderer).
  2. PDF -> PNG per page (pymupdf) into <work>/renders/.
  3. Checks:
       page_count_match : PDF pages == PPTX slides
       text_survival   : each slide's title text appears in the PDF page
       fonts_embedded  : fonts used by the PDF, vs fonts the template wanted
       non_blank       : rendered PNGs are not blank (pixel variance)
  4. Publishes inspection copies next to the deck (default: same directory
     as --deck, i.e. /app/output): <dir>/<deck>.pdf + <dir>/renders/*.png
     so the editable deck always ships with real rendered previews.
  5. Optional page-level diff between two slide-text.json versions
     (--diff-a/--diff-b) writing an auditable change list.

Writes <work>/export-report.json. Never fabricates a passing check.

Usage:
  python3 scripts/org_export.py --deck /app/output/deck.pptx --work /app/work \
      [--pdf already.pdf] [--diff-a va/slide-text.json --diff-b vb/...]
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys


def _find_converter():
    for name in ("soffice", "libreoffice", "soffice.bin"):
        p = shutil.which(name)
        if p:
            return p
    for cand in ("/usr/bin/soffice", "/opt/libreoffice/program/soffice",
                 "C:/Program Files/LibreOffice/program/soffice.exe"):
        if os.path.exists(cand):
            return cand
    return None


def convert_pdf(deck, outdir, timeout=300):
    conv = _find_converter()
    if not conv:
        return None, "no converter (soffice/libreoffice) found"
    try:
        r = subprocess.run(
            [conv, "--headless", "--norestore", "--convert-to", "pdf",
             "--outdir", outdir, deck],
            capture_output=True, timeout=timeout)
        base = os.path.splitext(os.path.basename(deck))[0] + ".pdf"
        pdf = os.path.join(outdir, base)
        if r.returncode == 0 and os.path.exists(pdf) and \
                os.path.getsize(pdf) > 0:
            return pdf, "soffice"
        return None, "converter ran but produced no PDF: %s" % (
            r.stderr.decode("utf-8", "replace")[:300])
    except Exception as exc:
        return None, "converter failed: %s" % exc


def _norm(s):
    return re.sub(r"\s+", " ", (s or "")).strip().lower()


def pdf_checks(pdf, slide_texts):
    import pymupdf
    doc = pymupdf.open(pdf)
    checks = {"pdf_pages": len(doc), "pptx_slides": len(slide_texts)}
    checks["page_count_match"] = (len(doc) == len(slide_texts))
    # text survival: slide title should appear on the matching PDF page
    missing = []
    for i, st in enumerate(slide_texts):
        if i >= len(doc):
            break
        title = _norm(st.get("title") or "")
        ptxt = _norm(doc[i].get_text("text"))
        if title and len(title) > 3 and title not in ptxt:
            # tolerate wrapped titles: try first 24 chars
            if title[:24] not in ptxt:
                missing.append({"slide": i + 1, "title": st.get("title")})
    checks["title_text_missing"] = missing
    checks["text_survival_ok"] = not missing
    fonts = set()
    for i in range(len(doc)):
        try:
            for f in doc.get_page_fonts(i):
                fonts.add(f[3])
        except Exception:
            pass
    checks["fonts_in_pdf"] = sorted(fonts)[:40]
    return checks, doc


def render_pngs(pdf, outdir, dpi=110):
    import pymupdf
    doc = pymupdf.open(pdf)
    pngs = []
    for i, page in enumerate(doc):
        pix = page.get_pixmap(dpi=dpi)
        p = os.path.join(outdir, "slide-%02d.png" % (i + 1))
        pix.save(p)
        pngs.append(p)
    return pngs


def blank_check(pngs):
    try:
        from PIL import Image
        import statistics
    except ImportError:
        return {"non_blank_check": "skipped", "reason": "PIL unavailable"}
    blanks = []
    for p in pngs:
        with Image.open(p) as im:
            g = im.convert("L").resize((64, 36))
            px = list(g.getdata())
            if statistics.pstdev(px) < 2.0:
                blanks.append(os.path.basename(p))
    return {"blank_pages": blanks, "non_blank_ok": not blanks}


def diff_slide_texts(a, b):
    """Page-level text diff for iteration auditing."""
    out = []
    la = {s.get("no"): s for s in a.get("slides", [])}
    lb = {s.get("no"): s for s in b.get("slides", [])}
    for no in sorted(set(la) | set(lb)):
        sa, sb = la.get(no), lb.get(no)
        if sa is None:
            out.append({"page": no, "change": "added"})
            continue
        if sb is None:
            out.append({"page": no, "change": "removed"})
            continue
        ch = {}
        for field in ("title", "body", "notes"):
            if _norm(sa.get(field)) != _norm(sb.get(field)):
                ch[field] = {"before": (sa.get(field) or "")[:160],
                             "after": (sb.get(field) or "")[:160]}
        if ch:
            out.append({"page": no, "change": "edited", "fields": ch})
    return out


def publish_previews(pdf, deck, renders, publish_dir, report):
    """Copy the exported PDF + rendered PNGs next to the deck so the
    deliverable ships with real previews (runtime contract requirement)."""
    import glob as _glob
    published = {"pdf": None, "renders_dir": None, "n_renders": 0}
    try:
        os.makedirs(publish_dir, exist_ok=True)
        if pdf and os.path.exists(pdf):
            dst = os.path.join(publish_dir,
                               os.path.splitext(os.path.basename(deck))[0]
                               + ".pdf")
            shutil.copy2(pdf, dst)
            published["pdf"] = dst
        rdir = os.path.join(publish_dir, "renders")
        if renders and os.path.isdir(renders):
            os.makedirs(rdir, exist_ok=True)
            n = 0
            for f in sorted(_glob.glob(os.path.join(renders,
                                                    "slide-*.png"))):
                shutil.copy2(f, os.path.join(rdir, os.path.basename(f)))
                n += 1
            published["renders_dir"] = rdir
            published["n_renders"] = n
    except Exception as exc:
        published["error"] = "%s: %s" % (type(exc).__name__, exc)
    report["published_previews"] = published
    return published


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--deck", required=True)
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--slide-text", default=None)
    ap.add_argument("--pdf", default=None,
                    help="use an already-converted PDF (e.g. produced via "
                         "the platform office-renderer) instead of calling "
                         "soffice here")
    ap.add_argument("--publish-dir", default=None,
                    help="where to copy deck.pdf + renders/ for inspection "
                         "(default: the deck's own directory, e.g. "
                         "/app/output)")
    ap.add_argument("--diff-a", default=None)
    ap.add_argument("--diff-b", default=None)
    args = ap.parse_args()

    report = {"schema": "academic-talk-org/export/v1", "deck": args.deck}
    slide_texts = []
    st_path = args.slide_text or os.path.join(args.work, "slide-text.json")
    if os.path.exists(st_path):
        with open(st_path, "r", encoding="utf-8") as fh:
            slide_texts = json.load(fh).get("slides", [])

    outdir = os.path.join(args.work, "exports")
    os.makedirs(outdir, exist_ok=True)
    if args.pdf and os.path.exists(args.pdf):
        pdf, how = args.pdf, "external"
    else:
        pdf, how = convert_pdf(args.deck, outdir)
    report["pdf"] = pdf
    report["pdf_engine"] = how
    if pdf:
        try:
            checks, doc = pdf_checks(pdf, slide_texts)
            report.update(checks)
            rdir = os.path.join(args.work, "renders")
            os.makedirs(rdir, exist_ok=True)
            pngs = render_pngs(pdf, rdir)
            report["renders"] = pngs
            report.update(blank_check(pngs))
        except Exception as exc:
            report["render_check_error"] = "%s: %s" % (
                type(exc).__name__, exc)
    else:
        report["degradation"] = (
            "PDF export unavailable: %s. Deliverable stays the editable "
            ".pptx; re-run export when a converter exists. Do NOT claim "
            "render checks passed." % how)

    publish_dir = args.publish_dir or os.path.dirname(
        os.path.abspath(args.deck))
    publish_previews(pdf, args.deck,
                     os.path.join(args.work, "renders"), publish_dir, report)

    if args.diff_a and args.diff_b:
        with open(args.diff_a, "r", encoding="utf-8") as fh:
            a = json.load(fh)
        with open(args.diff_b, "r", encoding="utf-8") as fh:
            b = json.load(fh)
        report["page_diff"] = {
            "a": args.diff_a, "b": args.diff_b,
            "changes": diff_slide_texts(a, b)}
        report["page_diff"]["n_changed_pages"] = len(
            report["page_diff"]["changes"])

    out = os.path.join(args.work, "export-report.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=1)
    summary = {k: report.get(k) for k in
               ("pdf", "pdf_engine", "page_count_match", "text_survival_ok",
                "non_blank_ok", "blank_pages", "degradation",
                "published_previews", "page_diff")}
    if "page_diff" in report:
        summary["n_changed_pages"] = report["page_diff"]["n_changed_pages"]
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
