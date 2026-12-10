#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""org_build — render a talk-plan.json into an editable PPTX.

Two routes, both master-preserving (never edits slide masters/layouts):

  build : copy the template pptx (or start a blank 16:9 deck when no
          template exists) and add one slide per plan entry, choosing a
          layout from the template, filling ONLY placeholders, inserting
          figures cropped from the source PDF.
  adapt : copy the starting deck, apply per-slide edits in place (replace
          placeholder text / swap figures), add slides only when the plan
          requires pages the deck lacks, delete extras when over the slide
          limit. Every change is logged (old -> new).

Talk-organisation behaviour:
  - MAIN pages are rendered in plan order; BACKUP pages (role=backup or
    backup=true, used for Q&A) are appended after the last main page with a
    visible "[Backup]" title suffix, so the deck itself shows the Q&A plan.
  - the build report carries a pacing summary (sum + per-section) checked
    against the time budget by the gate.

Also writes:
  <work>/build-report.json  overflow warnings, layout choices, figure crops,
                            pacing summary, backup manifest
  <work>/slide-text.json    per-slide text snapshot (for page-level diff)
  <work>/versions/vN/       plan + slide-text snapshot per build (iteration)

Usage:
  python3 scripts/org_build.py --plan /app/work/talk-plan.json \
      --ingest /app/work/ingest.json --out /app/output/deck.pptx \
      --work /app/work [--version-tag v1 --change-note "..."]
"""
import argparse
import copy
import hashlib
import json
import os
import re
import shutil
import sys

try:
    from pptx import Presentation
    from pptx.util import Emu, Pt
    from pptx.dml.color import RGBColor
except ImportError:
    print(json.dumps({"status": "error",
                      "reason": "python-pptx unavailable"}))
    sys.exit(3)

# role -> preferred layout name substrings (first match wins)
ROLE_LAYOUTS = {
    "title":       ["title", "封面", "标题"],
    "section":     ["section", "节标题", "过渡"],
    "content":     ["title and content", "内容", "one column", "1 column"],
    "two_content": ["two content", "comparison", "两栏", "比较"],
    "figure":      ["picture", "image", "图片", "title only", "空白"],
    "closing":     ["closing", "thank", "致谢", "结束"],
    "backup":      ["title and content", "内容", "blank", "空白"],
}
DEFAULT_ROLE = "content"


def _match_layout(layouts, hints):
    """Pick a layout by hint substrings; return (layout, how)."""
    for h in hints:
        for lay in layouts:
            if h.lower() in (lay.name or "").lower():
                return lay, "hint:%s" % h
    return None, None


def _pick_layout(prs, spec, template_info):
    hints = []
    if spec.get("layout_hint"):
        hints.append(spec["layout_hint"])
    hints += ROLE_LAYOUTS.get(spec.get("role", DEFAULT_ROLE), [])
    hints += ROLE_LAYOUTS[DEFAULT_ROLE]
    layouts = [l for m in prs.slide_masters for l in m.slide_layouts]
    lay, how = _match_layout(layouts, hints)
    if lay is None and layouts:
        lay = layouts[min(1, len(layouts) - 1)]
        how = "fallback:second"
    return lay, how


def _ph_map(slide):
    out = {}
    for ph in slide.placeholders:
        out[(ph.placeholder_format.idx, str(ph.placeholder_format.type))] = ph
    return out


def _find_ph(slide, kinds):
    """kinds: list of substring matches on placeholder type/name."""
    for ph in slide.placeholders:
        t = str(ph.placeholder_format.type).lower()
        n = (ph.name or "").lower()
        if any(k in t or k in n for k in kinds):
            return ph
    return None


def _set_body(ph, bullets):
    """Write bullets into a body placeholder, preserving its paragraph
    formatting by editing only the text of existing paragraphs where
    possible."""
    tf = ph.text_frame
    tf.word_wrap = True
    lines = []
    for b in bullets:
        lines.append(b.get("text") if isinstance(b, dict) else str(b))
    # reuse existing paragraphs to keep their style
    paras = tf.paragraphs
    for i, line in enumerate(lines):
        if i < len(paras):
            p = paras[i]
            # keep first run's formatting: set text on first run, drop others
            runs = p.runs
            if runs:
                runs[0].text = line
                for r in runs[1:]:
                    r._r.getparent().remove(r._r)
            else:
                p.text = line
        else:
            p = tf.add_paragraph()
            if paras and paras[0].runs and paras[0].runs[0].font.size:
                try:
                    p.style = paras[0].style
                except Exception:
                    pass
            p.text = line
    # remove surplus paragraphs
    if len(lines) < len(tf.paragraphs):
        for p in tf.paragraphs[len(lines):]:
            p._p.getparent().remove(p._p)


def _overflow_warnings(slide, spec):
    """Heuristic: estimate whether text fits its placeholder box."""
    warns = []
    for ph in slide.placeholders:
        if not ph.has_text_frame:
            continue
        txt = ph.text_frame.text or ""
        if not txt.strip():
            continue
        try:
            w_in = Emu(ph.width).inches if ph.width else 8.0
            h_in = Emu(ph.height).inches if ph.height else 4.0
        except Exception:
            w_in, h_in = 8.0, 4.0
        sizes = [r.font.size.pt for p in ph.text_frame.paragraphs
                 for r in p.runs if r.font.size]
        fs = (min(sizes) if sizes else 18.0)
        cpl = max(8.0, w_in * 96.0 / (fs * 0.62))
        import math
        lines = sum(max(1, math.ceil(len(ln) / cpl))
                    for ln in txt.split("\n"))
        max_lines = max(1.0, h_in * 72.0 / (fs * 1.22))
        if lines > max_lines:
            warns.append({"slide": spec.get("no"), "placeholder": ph.name,
                          "est_lines": lines, "max_lines": round(max_lines, 1),
                          "font_pt": fs,
                          "fix": "shorten text, split page, or shrink font "
                                 "one step (>= 14pt)"})
    return warns


def _is_backup(spec):
    return bool(spec.get("backup")) or \
        str(spec.get("role", "")).lower() == "backup"


# ---------------- figure cropping from source PDF ----------------

def _crop_figures(plan, pdf_path, work):
    """Crop figure regions from the paper PDF to PNG files.
    Strategy per figure: raster image blocks -> vector drawing clusters ->
    caption-anchored region above the caption. Returns {source_label: path}."""
    outdir = os.path.join(work, "figs")
    os.makedirs(outdir, exist_ok=True)
    if not pdf_path or not os.path.exists(pdf_path):
        return {}, ["paper PDF unavailable for figure cropping"]
    try:
        import pymupdf
    except ImportError:
        try:
            import fitz as pymupdf
        except ImportError:
            return {}, ["pymupdf unavailable for figure cropping"]
    doc = pymupdf.open(pdf_path)
    crops, notes = {}, []
    for sl in plan.get("slides", []):
        for fig in sl.get("figures") or []:
            if fig.get("action") != "crop_from_pdf":
                continue
            pno = fig.get("pdf_page")
            if not pno or not (1 <= pno <= len(doc)):
                notes.append("figure %s: no valid pdf_page; skipped crop"
                             % fig.get("source"))
                continue
            page = doc[pno - 1]
            rect = None
            method = None
            imgs = page.get_image_info()
            label = fig.get("source", "figure")
            # anchor: caption text position for this label
            anchor = None
            norm = re.sub(r"\s+", "", label).lower()
            for b in page.get_text("blocks"):
                bt = re.sub(r"\s+", "", b[4] or "").lower()
                if norm and norm in bt:
                    anchor = b
                    break
            cands = []
            for im in imgs:
                bb = im["bbox"]
                if bb[3] - bb[1] < 40 or bb[2] - bb[0] < 40:
                    continue  # tiny artifacts / inline icons
                if anchor and bb[3] > anchor[1]:  # below caption start
                    continue
                cands.append(bb)
            if cands:
                # merge candidate boxes (multi-panel figure)
                x0 = min(c[0] for c in cands); y0 = min(c[1] for c in cands)
                x1 = max(c[2] for c in cands); y1 = max(c[3] for c in cands)
                rect, method = (x0, y0, x1, y1), "raster_blocks"
            else:
                try:
                    drawings = page.get_drawings()
                except Exception:
                    drawings = []
                dblocks = [d["rect"] for d in drawings
                           if d["rect"].width > 60 and d["rect"].height > 40]
                if anchor and dblocks:
                    top = anchor[1]
                    dblocks = [r for r in dblocks if r.y1 <= top + 8]
                if dblocks:
                    x0 = min(r.x0 for r in dblocks)
                    y0 = min(r.y0 for r in dblocks)
                    x1 = max(r.x1 for r in dblocks)
                    y1 = max(r.y1 for r in dblocks)
                    if anchor:
                        y1 = min(y1, anchor[1] - 2)
                    rect, method = (x0, y0, x1, y1), "vector_cluster"
                elif anchor:
                    # caption-anchored: region above caption
                    x0 = 54; x1 = page.rect.width - 54
                    y1 = anchor[1] - 2
                    y0 = max(36, y1 - (page.rect.height * 0.42))
                    rect, method = (x0, y0, x1, y1), "caption_anchor"
            if not rect:
                notes.append("figure %s: region not located on page %s; "
                             "fall back to reference_only" % (label, pno))
                continue
            clip = pymupdf.Rect(*rect) & page.rect
            pix = page.get_pixmap(clip=clip, dpi=180)
            fname = os.path.join(
                outdir, "p%02d-%s.png" % (pno,
                                          re.sub(r"\W+", "-", label)[:30]))
            pix.save(fname)
            crops["%s@%s" % (sl.get("no"), label)] = fname
            notes.append("figure %s cropped from page %s via %s"
                         % (label, pno, method))
    return crops, notes


def _place_figure(slide, fig, crop_path, slide_w, slide_h, report):
    """Insert a cropped figure into the slide: picture placeholder first,
    else a safe content area picture (right side), never over the title.
    When the safe-area picture would overlap a text placeholder, the text
    placeholder is narrowed (a page-level edit, never a master edit) and
    the adjustment is recorded."""
    from pptx.util import Inches
    label = fig.get("source", "figure")
    if not crop_path or not os.path.exists(crop_path):
        report["skipped_figures"].append(
            {"figure": label, "reason": "no crop; kept as reference_only"})
        return
    ph = _find_ph(slide, ["picture", "image", "图片"])
    try:
        if ph is not None and "picture" in str(
                ph.placeholder_format.type).lower():
            ph.insert_picture(crop_path)
            report["placed_figures"].append(
                {"figure": label, "into": "picture placeholder"})
            return
    except Exception:
        pass
    # safe area: right 42% below title band
    from PIL import Image
    with Image.open(crop_path) as im:
        iw, ih = im.size
    max_w = slide_w * 0.42
    max_h = slide_h * 0.62
    w, h = max_w, max_w * ih / iw
    if h > max_h:
        h, w = max_h, max_h * iw / ih
    gap = Emu(int(slide_w * 0.03))
    left = slide_w - w - Emu(int(slide_w * 0.05))
    top = Emu(int(slide_h * 0.28))
    # avoid overlap with text placeholders: narrow them instead of covering
    adjustments = []
    for tph in slide.placeholders:
        if not tph.has_text_frame or not (tph.text_frame.text or "").strip():
            continue
        try:
            pl, pt = int(tph.left), int(tph.top)
            pw, phh = int(tph.width), int(tph.height)
        except Exception:
            continue
        if pl + pw <= left:      # fully left of the figure
            continue
        if pt >= top + h:        # fully below the figure
            continue
        if pt + phh <= top:      # fully above the figure (e.g. title band)
            continue
        new_w = int(left) - int(gap) - pl
        if new_w > int(slide_w * 0.3):   # keep it usable
            # writing any geometry attr creates a slide-level xfrm; write
            # ALL inherited values explicitly so nothing collapses to 0
            tph.left, tph.top, tph.height = pl, pt, phh
            tph.width = new_w
            adjustments.append({"placeholder": tph.name,
                                "old_width_emu": pw,
                                "new_width_emu": new_w})
    try:
        slide.shapes.add_picture(crop_path, int(left), int(top),
                                 width=int(w), height=int(h))
        entry = {"figure": label, "into": "safe area (right 42%)"}
        if adjustments:
            entry["placeholder_narrowed"] = adjustments
        report["placed_figures"].append(entry)
    except Exception as exc:
        report["skipped_figures"].append(
            {"figure": label, "reason": "add_picture failed: %s" % exc})


def _apply_spec(slide, spec, crops, prs, report, title_suffix=""):
    """Fill one created slide from its plan spec (build route + appended
    pages)."""
    tph = _find_ph(slide, ["title", "标题"])
    title = spec.get("title") or ""
    if title_suffix:
        title = "%s%s" % (title, title_suffix)
    if tph is not None and title:
        # keep first-run formatting
        tf = tph.text_frame
        runs = tf.paragraphs[0].runs if tf.paragraphs else []
        if runs:
            runs[0].text = title
            for r in runs[1:]:
                r._r.getparent().remove(r._r)
        else:
            tf.text = title
    bph = _find_ph(slide, ["body", "content", "object", "文本", "内容"])
    if bph is not None:
        _set_body(bph, spec.get("bullets") or [])
    elif spec.get("bullets"):
        report["warnings"] += [{
            "slide": spec.get("no"),
            "fix": "layout '%s' has no body placeholder; bullets kept in "
                   "notes only" % slide.slide_layout.name}]
    # subtitle / claim line under title if a subtitle ph exists
    sph = _find_ph(slide, ["subtitle", "副标题"])
    if sph is not None and spec.get("claim"):
        sph.text_frame.text = spec["claim"]
    for fig in spec.get("figures") or []:
        key = "%s@%s" % (spec.get("no"), fig.get("source", "figure"))
        _place_figure(slide, fig, crops.get(key), prs.slide_width,
                      prs.slide_height, report)
    if spec.get("notes"):
        try:
            slide.notes_slide.notes_text_frame.text = spec["notes"]
        except Exception as exc:
            report["warnings"].append(
                {"slide": spec.get("no"),
                 "fix": "notes could not be written: %s" % exc})


# ---------------- route: build ----------------

def route_build(plan, prs, crops, report, template_info):
    specs = plan.get("slides", [])
    mains = [s for s in specs if not _is_backup(s)]
    backups = [s for s in specs if _is_backup(s)]
    added = 0
    for spec in mains:
        lay, how = _pick_layout(prs, spec, template_info)
        if lay is None:
            report["errors"].append({"slide": spec.get("no"),
                                     "reason": "no layout available"})
            continue
        slide = prs.slides.add_slide(lay)
        report["layout_choices"].append({"slide": spec.get("no"),
                                         "layout": lay.name, "via": how})
        _apply_spec(slide, spec, crops, prs, report)
        added += 1
    # backup pages go AFTER the closing main page, visibly marked
    for spec in backups:
        lay, how = _pick_layout(prs, spec, template_info)
        if lay is None:
            report["errors"].append({"slide": spec.get("no"),
                                     "reason": "no layout available"})
            continue
        slide = prs.slides.add_slide(lay)
        report["layout_choices"].append({"slide": spec.get("no"),
                                         "layout": lay.name, "via": how,
                                         "backup": True})
        notes = spec.get("notes") or ""
        spec_b = dict(spec)
        if notes and not notes.lower().startswith("backup"):
            spec_b["notes"] = "BACKUP — show only if asked in Q&A.\n" + notes
        _apply_spec(slide, spec_b, crops, prs, report,
                    title_suffix=" [Backup]")
        added += 1
    return added


# ---------------- route: adapt ----------------

def _delete_slide(prs, slide):
    xml_slides = prs.slides._sldIdLst
    slides = list(xml_slides)
    for sldid in slides:
        if sldid.get("{http://schemas.openxmlformats.org/officeDocument/"
                     "2006/relationships}id") == \
                prs.part.relate_to(slide.part,
                                   "http://schemas.openxmlformats.org/"
                                   "officeDocument/2006/relationships/slide"):
            xml_slides.remove(sldid)
            break


def route_adapt(plan, prs, crops, report, template_info):
    edits = []
    slides = list(prs.slides)
    used = set()
    specs = plan.get("slides", [])
    mains = [s for s in specs if not _is_backup(s)]
    backups = [s for s in specs if _is_backup(s)]
    for spec in mains:
        no = spec.get("target_slide") or spec.get("no")
        slide = None
        appended = False
        if no and 1 <= no <= len(slides) and no not in used:
            slide = slides[no - 1]
            used.add(no)
        elif slides:  # append new page from template layout
            lay, how = _pick_layout(prs, spec, template_info)
            if lay is None:
                report["errors"].append({"slide": spec.get("no"),
                                         "reason": "no layout available"})
                continue
            slide = prs.slides.add_slide(lay)
            appended = True
            report["layout_choices"].append(
                {"slide": spec.get("no"), "layout": lay.name if lay else None,
                 "via": how or "added", "action": "appended"})
        if slide is None:
            continue
        if spec.get("action") == "delete":
            _delete_slide(prs, slide)
            edits.append({"slide": no, "action": "deleted"})
            continue
        if appended:
            # a newly appended page builds like the build route (title,
            # body, claim, figures, notes), then is logged as appended
            _apply_spec(slide, spec, crops, prs, report)
            edits.append({"slide": spec.get("no"), "action": "appended",
                          "title": spec.get("title")})
            continue
        if spec.get("title") is not None:
            tph = _find_ph(slide, ["title", "标题"])
            if tph is not None:
                old = tph.text_frame.text
                if old != spec["title"]:
                    tf = tph.text_frame
                    runs = tf.paragraphs[0].runs if tf.paragraphs else []
                    if runs:
                        edits.append({"slide": no, "placeholder": "title",
                                      "old": old, "new": spec["title"]})
                        runs[0].text = spec["title"]
                        for r in runs[1:]:
                            r._r.getparent().remove(r._r)
                    else:
                        tf.text = spec["title"]
                        edits.append({"slide": no, "placeholder": "title",
                                      "old": old, "new": spec["title"]})
        if spec.get("bullets") is not None:
            bph = _find_ph(slide, ["body", "content", "object", "文本",
                                   "内容"])
            if bph is not None:
                old = bph.text_frame.text
                _set_body(bph, spec["bullets"])
                new = bph.text_frame.text
                if old != new:
                    edits.append({"slide": no, "placeholder": "body",
                                  "old": old[:200], "new": new[:200]})
        if spec.get("action") in ("replace_figure",) and spec.get("figures"):
            fig = spec["figures"][0]
            key = "%s@%s" % (spec.get("no"), fig.get("source", "figure"))
            crop = crops.get(key)
            if crop:
                # replace first picture on the slide if any
                pics = [sh for sh in slide.shapes if sh.shape_type == 13]
                if pics:
                    left, top, width, height = (pics[0].left, pics[0].top,
                                                pics[0].width, pics[0].height)
                    sp = pics[0]._element
                    sp.getparent().remove(sp)
                    slide.shapes.add_picture(crop, left, top, width=width,
                                             height=height)
                    edits.append({"slide": no, "action": "figure_replaced",
                                  "figure": fig.get("source")})
                else:
                    _place_figure(slide, fig, crop, prs.slide_width,
                                  prs.slide_height, report)
        if spec.get("notes"):
            try:
                slide.notes_slide.notes_text_frame.text = spec["notes"]
                edits.append({"slide": no, "action": "notes_updated"})
            except Exception:
                pass
    # append backup pages (marked) after the reorganised main flow
    for spec in backups:
        lay, how = _pick_layout(prs, spec, template_info)
        if lay is None:
            continue
        slide = prs.slides.add_slide(lay)
        report["layout_choices"].append({"slide": spec.get("no"),
                                         "layout": lay.name, "via": how,
                                         "backup": True, "action": "appended"})
        notes = spec.get("notes") or ""
        spec_b = dict(spec)
        if notes and not notes.lower().startswith("backup"):
            spec_b["notes"] = "BACKUP — show only if asked in Q&A.\n" + notes
        _apply_spec(slide, spec_b, crops, prs, report,
                    title_suffix=" [Backup]")
        edits.append({"slide": spec.get("no"), "action": "backup_appended"})
    # trim over-limit slides from the end (never touch masters); backup
    # pages count toward the deck length but not the MAIN page budget —
    # trim only when even mains exceed the limit
    limit = (plan.get("meta") or {}).get("slide_limit")
    n_mains = len(mains)
    if limit and len(prs.slides) > int(limit) + len(backups):
        # keep the last len(backups) pages (backups), trim main overflow
        keep = int(limit) + len(backups)
        for slide in list(prs.slides)[keep:]:
            _delete_slide(prs, slide)
        report["trimmed_slides"] = len(prs.slides) - keep \
            if len(prs.slides) < keep else 0
        report["trim_note"] = ("main pages exceeded the limit; trimmed %d "
                               "pages from the end of the main flow"
                               % (len(mains) - int(limit)))
    report["edits"] = edits
    return len(edits)


def _pacing_summary(plan):
    meta = plan.get("meta", {}) or {}
    rows = []
    for s in plan.get("slides", []):
        if _is_backup(s):
            continue
        rows.append({"no": s.get("no"), "section": s.get("section"),
                     "pacing_seconds": s.get("pacing_seconds"),
                     "title": (s.get("title") or "")[:60]})
    total = sum(r["pacing_seconds"] for r in rows
                if isinstance(r.get("pacing_seconds"), (int, float)))
    by_sec = {}
    for r in rows:
        if isinstance(r.get("pacing_seconds"), (int, float)):
            k = r.get("section") or "(none)"
            by_sec[k] = by_sec.get(k, 0) + r["pacing_seconds"]
    dur = meta.get("duration_min")
    return {"main_pages": len(rows),
            "backup_pages": sum(1 for s in plan.get("slides", [])
                                if _is_backup(s)),
            "sum_pacing_seconds": total,
            "by_section_seconds": by_sec,
            "duration_min": dur,
            "qa_reserve_guideline": ("2-7 min held back from the duration; "
                                     "backups serve it")}


def snapshot_texts(prs):
    out = []
    for i, slide in enumerate(prs.slides, 1):
        tph = _find_ph(slide, ["title", "标题"])
        bph = _find_ph(slide, ["body", "content", "object", "文本", "内容"])
        notes = ""
        try:
            if slide.has_notes_slide:
                notes = slide.notes_slide.notes_text_frame.text
        except Exception:
            pass
        out.append({"no": i,
                    "title": tph.text_frame.text if tph is not None else None,
                    "body": bph.text_frame.text if bph is not None else None,
                    "notes": notes})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True)
    ap.add_argument("--ingest", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--version-tag", default=None)
    ap.add_argument("--change-note", default="")
    args = ap.parse_args()

    with open(args.plan, "r", encoding="utf-8") as fh:
        plan = json.load(fh)
    with open(args.ingest, "r", encoding="utf-8") as fh:
        ingest = json.load(fh)

    mats = ingest.get("materials", {})
    route = (plan.get("meta") or {}).get("route") or \
        ingest.get("routes", {}).get("route", "build")
    src_pptx = mats.get("starting_deck") if route == "adapt" else \
        mats.get("template_pptx")

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    report = {"schema": "academic-talk-org/build/v1", "route": route,
              "source_pptx": src_pptx, "layout_choices": [],
              "placed_figures": [], "skipped_figures": [],
              "warnings": [], "errors": [], "edits": []}

    if src_pptx and os.path.exists(src_pptx):
        shutil.copy2(src_pptx, args.out)  # work on a copy; master untouched
        prs = Presentation(args.out)
    else:
        prs = Presentation()  # blank 4:3 -> set 16:9
        prs.slide_width = 12192000
        prs.slide_height = 6858000
        report["source_pptx"] = None
        report["warnings"].append(
            {"fix": "no template provided; built on a plain 16:9 blank "
                    "(recorded as template deviation)"})
        prs.save(args.out)

    crops, crop_notes = _crop_figures(
        plan, mats.get("paper_pdf"), args.work)
    report["figure_crop_notes"] = crop_notes

    if route == "adapt":
        n = route_adapt(plan, prs, crops, report,
                        ingest.get("starting_deck_info") or {})
    else:
        n = route_build(plan, prs, crops, report,
                        ingest.get("template_info") or {})

    report["pacing_summary"] = _pacing_summary(plan)

    # overflow heuristic on the final deck, mapped by slide order
    texts = snapshot_texts(prs)
    final_slides = list(prs.slides)
    for idx, slide in enumerate(final_slides, 1):
        report["warnings"] += _overflow_warnings(slide, {"no": idx})

    prs.save(args.out)

    with open(args.out, "rb") as fh:
        deck_hash = hashlib.sha256(fh.read()).hexdigest()[:16]
    slide_text_path = os.path.join(args.work, "slide-text.json")
    with open(slide_text_path, "w", encoding="utf-8") as fh:
        json.dump({"schema": "academic-talk-org/slidetext/v1",
                   "deck_sha256_16": deck_hash, "slides": texts},
                  fh, ensure_ascii=False, indent=1)

    # version snapshot for iteration / rollback
    vtag = args.version_tag or ("v%d" % (len(os.listdir(
        os.path.join(args.work, "versions"))) + 1
        if os.path.isdir(os.path.join(args.work, "versions")) else 1))
    vdir = os.path.join(args.work, "versions", vtag)
    os.makedirs(vdir, exist_ok=True)
    shutil.copy2(args.plan, os.path.join(vdir, "talk-plan.json"))
    shutil.copy2(slide_text_path, os.path.join(vdir, "slide-text.json"))
    shutil.copy2(args.out, os.path.join(vdir, "deck.pptx"))
    with open(os.path.join(vdir, "change.json"), "w", encoding="utf-8") as fh:
        json.dump({"tag": vtag, "change_note": args.change_note,
                   "deck_sha256_16": deck_hash,
                   "n_slides": len(final_slides), "route": route},
                  fh, ensure_ascii=False, indent=1)

    report.update({"status": "ok", "out": args.out, "n_slides":
                   len(final_slides), "deck_sha256_16": deck_hash,
                   "version_tag": vtag})
    rp = os.path.join(args.work, "build-report.json")
    with open(rp, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=1)
    print(json.dumps({k: report.get(k) for k in
                      ("status", "route", "out", "n_slides", "version_tag",
                       "pacing_summary")},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
