#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""org_ingest — case/material ingest for the academic-talk-org skill.

Phase 0 of the workflow. Reads /input/case.json (+ /input/task.md), discovers
the paper PDF, any PPTX template / starting deck, extracts per-page text,
probes available tools, pulls the talk constraints (audience / duration /
slide limit / language / goal) and writes:
  <work>/ingest.json            material manifest + route decision + talk
                                constraints + a derived time-budget guide
  <work>/materials/page-NNN.txt per-page extracted text (1-based)
  <result-out>                  skeleton result.json (honest, written early)

Degrades honestly: missing/locked PDF -> status=error + status_reason, never
fabricates content. Stdlib + optional pymupdf / pdftotext.

Usage:
  python3 scripts/org_ingest.py --case /input/case.json --task /input/task.md \
      --work /app/work --result-out /app/output/result.json
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys


def _read_json(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _walk_files(root):
    out = []
    for dirpath, _dirs, files in os.walk(root):
        for f in files:
            out.append(os.path.join(dirpath, f))
    return out


def _probe_tools():
    def which(name):
        return shutil.which(name)

    def pyimport(mod):
        try:
            __import__(mod)
            return True
        except Exception:
            return False

    soffice = which("soffice") or which("libreoffice")
    return {
        "pymupdf": pyimport("pymupdf") or pyimport("fitz"),
        "pptx": pyimport("pptx"),
        "soffice": soffice,
        "pdftotext": which("pdftotext"),
        "pdftoppm": which("pdftoppm"),
        "fc_list": which("fc-list"),
    }


def _extract_pdf_text(pdf_path, work):
    """Extract per-page text. Returns (payload, engine); engine in
    {pymupdf, pdftotext, locked, unavailable}."""
    mdir = os.path.join(work, "materials")
    os.makedirs(mdir, exist_ok=True)
    # 1) pymupdf
    try:
        try:
            import pymupdf
        except ImportError:
            import fitz as pymupdf
        doc = pymupdf.open(pdf_path)
        if doc.needs_pass:
            return None, "locked"
        pages = []
        for i, page in enumerate(doc):
            txt = page.get_text("text") or ""
            pages.append(txt)
            with open(os.path.join(mdir, "page-%03d.txt" % (i + 1)), "w",
                      encoding="utf-8") as fh:
                fh.write(txt)
        meta = {"n_pages": len(pages), "engine": "pymupdf",
                "pdf_metadata": {k: v for k, v in (doc.metadata or {}).items()
                                 if k in ("title", "author", "producer")} }
        return {"pages": pages, "meta": meta}, "pymupdf"
    except Exception:
        pass
    # 2) pdftotext per page
    pdftotext = shutil.which("pdftotext")
    if pdftotext:
        try:
            pages = []
            i = 1
            while True:
                r = subprocess.run([pdftotext, "-f", str(i), "-l", str(i),
                                    pdf_path, "-"], capture_output=True, timeout=120)
                txt = r.stdout.decode("utf-8", "replace")
                if i > 1 and not txt.strip():
                    break
                pages.append(txt)
                with open(os.path.join(mdir, "page-%03d.txt" % i), "w",
                          encoding="utf-8") as fh:
                    fh.write(txt)
                i += 1
                if i > 500:
                    break
            return {"pages": pages, "meta": {"n_pages": len(pages),
                                             "engine": "pdftotext"}}, "pdftotext"
        except Exception:
            pass
    return None, "unavailable"


def _classify_pptx(path, tools):
    """Inspect a pptx: slide size, masters/layouts, placeholders, slide count,
    fonts actually used. Read-only."""
    info = {"path": path, "exists": os.path.exists(path)}
    if not info["exists"]:
        return info
    if not tools.get("pptx"):
        info["inspect_error"] = "python-pptx unavailable"
        return info
    try:
        from pptx import Presentation
        prs = Presentation(path)
        info["slide_count"] = len(prs.slides)
        info["slide_width_emu"] = prs.slide_width
        info["slide_height_emu"] = prs.slide_height
        layouts = []
        for master in prs.slide_masters:
            for lay in master.slide_layouts:
                phs = []
                for ph in lay.placeholders:
                    phs.append({"idx": ph.placeholder_format.idx,
                                "type": str(ph.placeholder_format.type),
                                "name": ph.name})
                layouts.append({"master": master.name, "name": lay.name,
                                "placeholders": phs})
        info["layouts"] = layouts
        # fonts referenced anywhere (theme-level fonts + run-level)
        fonts = set()
        try:
            from pptx.oxml.ns import qn
            theme_part = prs.slide_masters[0].element.getroottree().getroot()
            for el in theme_part.iter(qn('a:latin')):
                t = el.get('typeface')
                if t:
                    fonts.add(t)
        except Exception:
            pass
        for slide in prs.slides:
            for shape in slide.shapes:
                if shape.has_text_frame:
                    for para in shape.text_frame.paragraphs:
                        for run in para.runs:
                            if run.font.name:
                                fonts.add(run.font.name)
        info["fonts_seen"] = sorted(fonts)
        return info
    except Exception as exc:
        info["inspect_error"] = "%s: %s" % (type(exc).__name__, exc)
        return info


def _find_materials(case, input_root):
    """Locate paper PDF / template pptx / starting deck under input root."""
    files = _walk_files(input_root)
    pdfs, pptxs, others = [], [], []
    for f in files:
        low = f.lower()
        if low.endswith(".pdf"):
            pdfs.append(f)
        elif low.endswith((".pptx", ".potx")):
            pptxs.append(f)
        elif not low.endswith((".json", ".md")):
            others.append(f)
    paper, template, starting = None, None, None
    # explicit hints anywhere in the case json (string values)
    hints = {}
    if isinstance(case, dict):
        for key in ("paper", "paper_path", "pdf", "document", "material",
                    "template", "template_path", "starting_deck", "deck",
                    "source_deck", "input_deck"):
            if key in case:
                hints[key] = case[key]

    def _match(val):
        if not isinstance(val, str):
            return None
        for f in pdfs + pptxs + others:
            if val in f or os.path.basename(val) == os.path.basename(f):
                return f
        return None

    for key, val in hints.items():
        m = _match(val)
        if m:
            if key in ("template", "template_path"):
                template = template or m
            elif key in ("starting_deck", "deck", "source_deck", "input_deck"):
                starting = starting or m
            else:
                paper = paper or m

    def find_by(words, pool):
        for f in pool:
            base = os.path.basename(f).lower()
            if any(w in base for w in words):
                return f
        return None

    if not paper:
        paper = find_by(["paper", "article", "manuscript", "main"], pdfs) \
            or (pdfs[0] if pdfs else None)
    if not template:
        template = find_by(["template", "master", "theme"], pptxs)
    if not starting:
        starting = find_by(["starting", "start", "draft", "deck", "base",
                            "original"], pptxs)
    if template and starting and \
            os.path.abspath(template) == os.path.abspath(starting):
        starting = None
    if not template and starting:
        template = starting  # a starting deck doubles as template source
    if not starting and template and pptxs and len(pptxs) > 1:
        for f in pptxs:
            if os.path.abspath(f) != os.path.abspath(template):
                starting = f
                break
    return {"paper_pdf": paper, "template_pptx": template,
            "starting_deck": starting, "all_pdfs": pdfs, "all_pptxs": pptxs,
            "others": others}


EDIT_WORDS = ("编辑", "修改", "改编", "adapt", "edit", "modify", "revise",
              "替换", "填充", "fill", "compress", "压缩", "扩写", "expand",
              "rewrit", "改写", "重组", "reorganiz")


def _routes(task_text, mats):
    t = (task_text or "").lower()
    verbs = [v for v in EDIT_WORDS if v in t]
    route = "build"
    reason = "no starting deck -> build from template"
    if mats.get("starting_deck") and verbs:
        route = "adapt"
        reason = "starting deck present + edit verbs in task"
    elif mats.get("starting_deck"):
        reason = "starting deck present but no edit verb; treat as build"
    return {"route": route, "task_verbs": verbs, "reason": reason}


CONSTRAINT_KEYS = {
    "audience": ("audience", "听众", "occasion", "场合", "venue", "context",
                 "setting"),
    "duration_min": ("duration", "时长", "time_limit", "minutes", "分钟",
                     "time_budget", "talk_length", "length_min"),
    "slide_limit": ("slide_limit", "slides", "页数", "max_slides", "page_limit",
                    "slide_count", "num_slides"),
    "language": ("language", "语言", "lang"),
    "goal": ("goal", "目标", "purpose", "purpose_of_talk", "objective",
             "aim", "aim_of_talk"),
    "qa_expected": ("qa", "问答", "question", "提问", "defense", "答辩",
                    "评审", "review", "panel"),
    "talk_type": ("talk_type", "type", "场景", "report_type", "format"),
}


def _coerce_duration(val):
    """Pull a minute count out of whatever shape the case uses."""
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        return float(val)
    if isinstance(val, str):
        m = re.search(r"(\d+(?:\.\d+)?)\s*(?:min|minute|分钟|分\b|m\b)", val,
                      re.I)
        if m:
            return float(m.group(1))
        m = re.search(r"(\d+(?:\.\d+)?)\s*(?:h|hour|小时)", val, re.I)
        if m:
            return float(m.group(1)) * 60.0
        if val.strip().isdigit():
            return float(val.strip())
    if isinstance(val, dict):
        for k in ("minutes", "min", "total_min", "value"):
            if k in val:
                return _coerce_duration(val[k])
    return None


def _coerce_slides(val):
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        return int(val)
    if isinstance(val, str):
        nums = re.findall(r"\d+", val)
        if len(nums) == 1:
            return int(nums[0])
    return None


def _extract_constraints(case):
    """Walk the whole case JSON; collect the first sensible value per
    constraint kind. Returns {kind: {key, path, value}}."""
    found = {}

    def walk(obj, path):
        if isinstance(obj, dict):
            for k, v in obj.items():
                kl = str(k).lower()
                for kind, keys in CONSTRAINT_KEYS.items():
                    if kind in found:
                        continue
                    if any(kl == key or kl.startswith(key + "_")
                           or (key in kl and len(kl) <= len(key) + 8)
                           for key in keys):
                        if isinstance(v, (str, int, float)) and \
                                str(v).strip():
                            found[kind] = {"key": k, "path": path + "." + k,
                                           "value": v}
                walk(v, path + "." + str(k))
        elif isinstance(obj, list):
            for i, v in enumerate(obj):
                walk(v, "%s[%d]" % (path, i))

    if isinstance(case, dict):
        walk(case, "$")
    out = {}
    if "audience" in found:
        out["audience"] = str(found["audience"]["value"])
    d = _coerce_duration(found["duration_min"]["value"]) \
        if "duration_min" in found else None
    if d and 1 <= d <= 480:
        out["duration_min"] = d
        out["_duration_source"] = found["duration_min"]
    s = _coerce_slides(found["slide_limit"]["value"]) \
        if "slide_limit" in found else None
    if s and 1 <= s <= 200:
        out["slide_limit"] = s
        out["_slides_source"] = found["slide_limit"]
    if "language" in found:
        out["language"] = str(found["language"]["value"])
    if "goal" in found:
        out["goal"] = str(found["goal"]["value"])
    return out


def _time_budget(constraints):
    """Derive a pacing guide from duration (+ slide limit). Guidance only —
    the model still authors the real plan; the gate checks the sum."""
    dur = constraints.get("duration_min")
    limit = constraints.get("slide_limit")
    if not dur:
        return {"available": False,
                "reason": "no duration found in case.json; ask the task "
                          "statement; if truly absent, plan by slide limit "
                          "only and record the assumption"}
    total_s = dur * 60.0
    qa_reserve = max(120.0, min(0.25 * total_s, 420.0))  # 2-7 min Q&A
    talk_s = total_s - qa_reserve
    # speaking pace: 45-90 s per content page is comfortable for slides
    hi = int(talk_s // 45)
    lo = int(talk_s // 90)
    fixed = 2  # title + closing
    suggest = max(3, min(lo, 20))
    if limit:
        suggest = min(suggest, max(3, int(limit) - fixed))
        suggest = min(suggest, hi)
    return {
        "available": True,
        "total_seconds": total_s,
        "qa_reserve_seconds": round(qa_reserve, 1),
        "talk_seconds": round(talk_s, 1),
        "pages_at_45s": hi,
        "pages_at_90s": lo,
        "suggested_content_pages": suggest,
        "slide_limit": limit,
        "rule": "sum(page pacing_seconds) for main (non-backup) pages must "
                "land within 65%-130% of talk_seconds; backup pages are "
                "excluded from the pacing sum and (normally) the slide "
                "limit",
    }


def _result_skeleton(case, case_path, mats, pages_info, engine, tools,
                     ingest_path, constraints, budget):
    contract = {}
    if isinstance(case, dict):
        contract = case.get("output_contract") or {}
    skel = {
        "schema": "academic-talk-org/result/v1",
        "case_id": (case or {}).get("case_id") or (case or {}).get("id"),
        "status": "pending",
        "status_reason": "",
        "input": {"case_json": case_path,
                  "paper_pdf": mats.get("paper_pdf"),
                  "template_pptx": mats.get("template_pptx"),
                  "starting_deck": mats.get("starting_deck")},
        "brief": {"goal": constraints.get("goal"),
                  "objectives": [], "audience": constraints.get("audience"),
                  "duration_min": constraints.get("duration_min"),
                  "time_budget": budget if budget.get("available") else
                  budget.get("reason")},
        "deck": {"route": None, "slide_count": None,
                 "main_slides": None, "backup_slides": None,
                 "template_used": None,
                 "slide_limit": constraints.get("slide_limit")},
        "main_results": [],
        "page_evidence": [],
        "pacing_table": [],
        "qa_pack": [],
        "narrative": None,
        "sources": [],
        "export_checks": {},
        "checks": {},
        "uncertainty": [],
        "anomalies_and_issues": [],
        "changes": [{"step": "ingest",
                     "note": "skeleton written by org_ingest.py",
                     "ingest": os.path.basename(ingest_path)}],
        "runtime": {"tools": tools, "pdf_engine": engine,
                    "n_pdf_pages": (pages_info or {}).get(
                        "meta", {}).get("n_pages")},
        "output_contract_fields": contract if contract
        else "not specified in case.json",
    }
    return skel


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", default="/input/case.json")
    ap.add_argument("--task", default="/input/task.md")
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--result-out", default="/app/output/result.json")
    args = ap.parse_args()

    os.makedirs(args.work, exist_ok=True)
    os.makedirs(os.path.dirname(os.path.abspath(args.result_out)),
                exist_ok=True)

    case = {}
    if os.path.exists(args.case):
        try:
            case = _read_json(args.case)
        except Exception as exc:
            case = {"_parse_error": str(exc)}
    else:
        case = {"_missing": args.case}

    task_text = ""
    if os.path.exists(args.task):
        with open(args.task, "r", encoding="utf-8", errors="replace") as fh:
            task_text = fh.read()

    tools = _probe_tools()
    input_root = os.path.dirname(os.path.abspath(args.case)) or "/input"
    mats = _find_materials(case, input_root)
    constraints = _extract_constraints(case)
    # task.md often states duration/audience that case.json omits
    if "duration_min" not in constraints:
        m = re.search(r"(\d+(?:\.\d+)?)\s*(?:min|minute|分钟|分\b)",
                      task_text or "", re.I)
        if m and 1 <= float(m.group(1)) <= 480:
            constraints["duration_min"] = float(m.group(1))
            constraints["_duration_source"] = {"key": "task.md", "path": None,
                                               "value": m.group(0)}
    if "audience" not in constraints:
        for word, aud in (("组会", "group meeting"), ("答辩", "defense"),
                          ("评审", "review panel"), ("panel", "review panel"),
                          ("group meeting", "group meeting"),
                          ("defense", "defense"), ("review", "review panel")):
            if word.lower() in (task_text or "").lower():
                constraints["audience"] = aud
                break
    budget = _time_budget(constraints)

    pages_info, engine = None, "unavailable"
    status, reason = "pending", ""
    if mats["paper_pdf"] and os.path.exists(mats["paper_pdf"]):
        pages_info, engine = _extract_pdf_text(mats["paper_pdf"], args.work)
        if engine == "locked":
            status = "error"
            reason = ("paper PDF is password-protected; cannot extract text. "
                      "Degrade: report honestly, no fabricated slides.")
        elif pages_info is None:
            status = "error"
            reason = ("no PDF text engine available (pymupdf & pdftotext "
                      "both missing/failed) for %s" % mats["paper_pdf"])
    else:
        status = "error"
        reason = "no paper PDF found under %s" % input_root

    template_info = (_classify_pptx(mats["template_pptx"], tools)
                     if mats["template_pptx"] else None)
    starting_info = (_classify_pptx(mats["starting_deck"], tools)
                     if mats["starting_deck"] else None)
    routes = _routes(task_text, mats)

    ingest = {
        "schema": "academic-talk-org/ingest/v1",
        "case_id": (case or {}).get("case_id") or (case or {}).get("id"),
        "case_json": case,
        "task_md_excerpt": (task_text or "")[:4000],
        "materials": mats,
        "template_info": template_info,
        "starting_deck_info": starting_info,
        "pdf": {"engine": engine,
                "n_pages": (pages_info or {}).get("meta", {}).get("n_pages"),
                "text_files": os.path.join(args.work, "materials")},
        "tools": tools,
        "routes": routes,
        "talk_constraints": constraints,
        "time_budget": budget,
        "status": status,
        "status_reason": reason,
    }
    ingest_path = os.path.join(args.work, "ingest.json")
    with open(ingest_path, "w", encoding="utf-8") as fh:
        json.dump(ingest, fh, ensure_ascii=False, indent=1)

    skel = _result_skeleton(case, args.case, mats, pages_info, engine, tools,
                            ingest_path, constraints, budget)
    if status == "error":
        skel["status"] = "error"
        skel["status_reason"] = reason
    with open(args.result_out, "w", encoding="utf-8") as fh:
        json.dump(skel, fh, ensure_ascii=False, indent=1)

    print(json.dumps({"ingest": ingest_path, "result": args.result_out,
                      "status": status, "engine": engine,
                      "route": routes["route"],
                      "n_pages": ingest["pdf"]["n_pages"],
                      "constraints": {k: constraints.get(k) for k in
                                      ("audience", "duration_min",
                                       "slide_limit", "language", "goal")},
                      "time_budget": budget if budget.get("available")
                      else budget.get("reason"),
                      "paper": mats["paper_pdf"],
                      "template": mats["template_pptx"],
                      "starting": mats["starting_deck"]},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
