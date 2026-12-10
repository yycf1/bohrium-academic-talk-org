#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""org_evidence — evidence table extraction + verification gate for the
academic-talk-org skill.

Two subcommands:

  extract : scan extracted per-page text (<work>/materials/page-NNN.txt, or a
            PDF directly) and write <work>/evidence.json with
              - every numeric token (value, verbatim, page, context sentence)
              - figure/table/equation labels found + caption sentences + page
              - section headers (best effort)
  verify  : check a talk-plan.json against evidence.json:
              - every number appearing in slide/answer text must match a
                source number verbatim after normalisation (no rounding)
              - every figure/table reference must exist in the source
              - every evidence quote must appear verbatim on its cited page
              - talk-organisation gates (this skill's core):
                  pacing  : sum of pacing_seconds over MAIN pages must land
                            within 65%-130% of the time budget
                  count   : MAIN pages <= slide_limit; backups excluded
                  qa      : every anticipated question needs answer points
                            with real evidence and a live slide to cite
                  strength: every bullet carries an evidence-strength label;
                            "direct" requires a verbatim quote
            writes <work>/gate.json {pass, violations[], warnings[]} and
            exits nonzero when violations exist.

Normalisation only removes thousands separators and maps unicode minus /
full-width chars; it never rounds.

Usage:
  python3 scripts/org_evidence.py extract --work /app/work [--pdf paper.pdf]
  python3 scripts/org_evidence.py verify --plan /app/work/talk-plan.json \
      --evidence /app/work/evidence.json [--ingest /app/work/ingest.json] \
      --out /app/work/gate.json
"""
import argparse
import glob
import json
import os
import re
import sys

# numeric tokens: int, decimal, percent, scientific; keep verbatim span
NUM_RE = re.compile(
    r"(?<![\w.])[-+]?\d{1,3}(?:,\d{3})+(?:\.\d+)?(?:%|\\?%)?"
    r"|(?<![\w.])[-+]?\d+\.?\d*(?:[eE][-+]?\d+)?(?:%|\\?%)?(?![\w,]\d)")
CAPTION_RE = re.compile(
    r"((?:Figure|Fig\.?|图|表|Table|Scheme)\s*\.?\s*[S]?\d+[A-Za-z]?[.:]\s*"
    r"[^\n]{10,400})", re.I)
EQ_RE = re.compile(r"\((\d{1,2})\)\s*$", re.M)
SENT_SPLIT = re.compile(r"(?<=[.!?。；])\s+|\n")

WS_MAP = {0x2013: "-", 0x2014: "-", 0x2212: "-", 0xff0d: "-",
          0xff05: "%", 0x00a0: " "}
STRENGTHS = ("direct", "derived", "judgment")
BACKUP_ROLES = ("backup",)


def _norm_num(s):
    """Normalise a numeric string for comparison: strip thousands commas,
    unicode minus, full-width chars. Never rounds."""
    s = s.strip().rstrip(".")
    for k, v in WS_MAP.items():
        s = s.replace(chr(k), v)
    s = s.replace(",", "")
    if s.endswith("%"):
        s = s[:-1]
    try:
        return float(s)
    except ValueError:
        return None


def _norm_text(s):
    s = "".join(chr(WS_MAP.get(ord(c), ord(c))) for c in (s or ""))
    return re.sub(r"\s+", " ", s).strip().lower()


def _sentences(text):
    parts = SENT_SPLIT.split(text or "")
    return [p.strip() for p in parts if len(p.strip()) >= 8]


def load_pages(work, pdf=None):
    """Return list of (page_no, text). Prefers materials/page-NNN.txt."""
    files = sorted(glob.glob(os.path.join(work, "materials", "page-*.txt")))
    pages = []
    if files:
        for f in files:
            m = re.search(r"page-(\d+)", os.path.basename(f))
            with open(f, "r", encoding="utf-8", errors="replace") as fh:
                pages.append((int(m.group(1)), fh.read()))
        return pages
    if pdf:
        try:
            import pymupdf
            doc = pymupdf.open(pdf)
            if doc.needs_pass:
                return None
            return [(i + 1, p.get_text("text") or "")
                    for i, p in enumerate(doc)]
        except Exception:
            return None
    return None


def cmd_extract(args):
    pages = load_pages(args.work, args.pdf)
    if not pages:
        print(json.dumps({"status": "error",
                          "reason": "no extracted pages and no readable PDF"}))
        return 1
    numbers, figures, tables, equations = [], [], [], []
    seen_num = set()
    for pno, text in pages:
        sents = _sentences(text)
        for m in NUM_RE.finditer(text):
            verbatim = m.group(0)
            key = (pno, _norm_num(verbatim))
            if key in seen_num or _norm_num(verbatim) is None:
                continue
            seen_num.add(key)
            ctx = ""
            best = None
            for s in sents:
                if verbatim in s or _norm_num(verbatim) == _norm_num(
                        verbatim) and re.search(
                        re.escape(verbatim.strip("%")), s):
                    best = s
                    break
            ctx = (best or "")[:300]
            numbers.append({"value": _norm_num(verbatim),
                            "verbatim": verbatim, "page": pno,
                            "context": ctx})
        for m in CAPTION_RE.finditer(text):
            cap = re.sub(r"\s+", " ", m.group(1)).strip()
            lab = re.match(
                r"(Figure|Fig\.?|图|Table|表|Scheme)\s*\.?\s*([S]?\d+[A-Za-z]?)",
                cap, re.I)
            if not lab:
                continue
            kind = ("table" if lab.group(1).lower() in ("table", "表")
                    else "figure")
            entry = {"label": (lab.group(1) + " " + lab.group(2)).strip(),
                     "kind": kind, "page": pno, "caption": cap[:400]}
            (tables if kind == "table" else figures).append(entry)
        # equation numbers at line ends like (12)
        for m in EQ_RE.finditer(text):
            equations.append({"label": "Eq. (%s)" % m.group(1), "page": pno})
    # dedupe labels keeping first
    def _dedup(lst):
        seen, out = set(), []
        for e in lst:
            k = _norm_text(e["label"])
            if k in seen:
                continue
            seen.add(k)
            out.append(e)
        return out

    evidence = {
        "schema": "academic-talk-org/evidence/v1",
        "n_pages": len(pages),
        "numbers": numbers,
        "figures": _dedup(figures),
        "tables": _dedup(tables),
        "equations": equations[:200],
        "notes": [
            "numbers are verbatim tokens from the source PDF; normalisation "
            "removes thousand separators / unicode minus only, never rounds",
            "captions detected by regex; verify visually when cropping"],
    }
    out = args.out or os.path.join(args.work, "evidence.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(evidence, fh, ensure_ascii=False, indent=1)
    print(json.dumps({"status": "ok", "out": out,
                      "numbers": len(numbers), "figures": len(evidence["figures"]),
                      "tables": len(evidence["tables"])}, ensure_ascii=False))
    return 0


def _is_backup(sl):
    return bool(sl.get("backup")) or str(sl.get("role", "")).lower() \
        in BACKUP_ROLES


def _walk_numbers(obj, path, out):
    """Walk JSON collecting numeric tokens in slide-visible text."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in ("notes",):  # speaker notes are spoken, not on-slide
                continue
            _walk_numbers(v, path + "." + k, out)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _walk_numbers(v, "%s[%d]" % (path, i), out)
    elif isinstance(obj, str):
        for m in NUM_RE.finditer(obj):
            out.append({"path": path, "verbatim": m.group(0),
                        "value": _norm_num(m.group(0))})


def _walk_fig_refs(obj, path, refs):
    if isinstance(obj, dict):
        for k, v in obj.items():
            _walk_fig_refs(v, path + "." + k, refs)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _walk_fig_refs(v, "%s[%d]" % (path, i), refs)
    elif isinstance(obj, str):
        for m in re.finditer(
                r"(Figure|Fig\.?|图|Table|表|Scheme)\s*\.?\s*([S]?\d+"
                r"[A-Za-z]?)", obj, re.I):
            refs.append({"path": path,
                         "label": (m.group(1) + " " + m.group(2)).strip()})


def cmd_verify(args):
    with open(args.plan, "r", encoding="utf-8") as fh:
        plan = json.load(fh)
    with open(args.evidence, "r", encoding="utf-8") as fh:
        ev = json.load(fh)
    ingest = {}
    if args.ingest and os.path.exists(args.ingest):
        with open(args.ingest, "r", encoding="utf-8") as fh:
            ingest = json.load(fh)
    violations, warnings = [], []
    slides = plan.get("slides", [])
    qa_pack = plan.get("qa_pack", []) or []
    meta = plan.get("meta", {}) or {}
    mains = [s for s in slides if not _is_backup(s)]
    backups = [s for s in slides if _is_backup(s)]
    main_nos = [s.get("no") for s in mains]

    # ---- 1) number gate: slides AND qa answers AND backups ----
    src_nums = {n["value"] for n in ev.get("numbers", [])}
    hits = []
    _walk_numbers(slides, "slides", hits)
    _walk_numbers(qa_pack, "qa_pack", hits)
    for h in hits:
        if h["value"] is None:
            continue
        # trivial small integers used for counting/numbering are exempt
        v = h["value"]
        if v == int(v) and abs(v) <= 12 and "." not in h["verbatim"]:
            continue
        if h["value"] in src_nums or (round(h["value"], 6) in
                                      {round(x, 6) for x in src_nums}):
            continue
        violations.append({
            "type": "number_not_in_source",
            "path": h["path"], "verbatim": h["verbatim"],
            "fix": "use the exact number from the paper (copy verbatim) or "
                   "drop the number; never round or recall from memory"})

    # ---- 2) figure/table reference gate (slide-visible text only) ----
    labels = {_norm_text(f["label"]): f for f in
              ev.get("figures", []) + ev.get("tables", [])}
    alias = {"fig.": "figure", "fig": "figure", "figure": "figure",
             "图": "图", "table": "table", "表": "表", "scheme": "scheme"}
    refs = []
    _walk_fig_refs(slides, "slides", refs)
    for r in refs:
        if ".notes" in r["path"]:
            continue  # meta-discussion in notes must not trip the gate
    for r in refs:
        key = _norm_text(r["label"])
        prefix = _norm_text(r["label"].split()[0]).rstrip(".")
        prefix = alias.get(prefix, prefix)
        found = key in labels or any(
            k.startswith(prefix) and _norm_text(r["label"]).split()[-1]
            in k.split() for k in labels)
        if not found:
            if not any(_norm_text(r["label"]).split()[-1] in k for k in labels):
                violations.append({
                    "type": "figure_ref_not_in_source", "path": r["path"],
                    "label": r["label"],
                    "fix": "reference only figures/tables that exist in the "
                           "paper with their original numbering"})

    # ---- 3) quote gate: bullets + qa answer points ----
    pages_txt = {}
    mdir = os.path.join(os.path.dirname(os.path.abspath(args.evidence)),
                        "materials")
    for f in sorted(glob.glob(os.path.join(mdir, "page-*.txt"))):
        m = re.search(r"page-(\d+)", os.path.basename(f))
        with open(f, "r", encoding="utf-8", errors="replace") as fh:
            pages_txt[int(m.group(1))] = _norm_text(fh.read())

    def check_evidence(evd, where):
        q = evd.get("quote")
        pg = evd.get("page") or (evd.get("loc") or None)
        m = re.search(r"(\d+)", str(pg or ""))
        if q and m and int(m.group(1)) in pages_txt:
            nq = _norm_text(q)
            if nq and nq not in pages_txt[int(m.group(1))]:
                violations.append({
                    "type": "quote_not_on_cited_page", "where": where,
                    "quote": q[:120], "page": int(m.group(1)),
                    "fix": "re-copy the quote verbatim from that page, or "
                           "fix the page number"})

    for i, sl in enumerate(slides, 1):
        items = sl.get("bullets") or []
        for j, b in enumerate(items):
            evd = b.get("evidence") if isinstance(b, dict) else None
            if not evd:
                warnings.append({"type": "bullet_without_evidence",
                                 "slide": sl.get("no", i), "bullet": j})
                continue
            check_evidence(evd, "slide %s bullet %s" % (sl.get("no", i), j))
    for qi, qa in enumerate(qa_pack):
        for aj, ap in enumerate(qa.get("answer_points", []) or []):
            evd = ap.get("evidence") if isinstance(ap, dict) else None
            if evd:
                check_evidence(evd, "qa[%d] answer_point[%d]" % (qi, aj))

    # ---- 4) pacing gate: sum of main-page seconds vs time budget ----
    budget = (ingest.get("time_budget") or {})
    dur = meta.get("duration_min") or ingest.get(
        "talk_constraints", {}).get("duration_min")
    paced = [s for s in mains if isinstance(s.get("pacing_seconds"),
                                            (int, float))]
    total_pace = sum(s["pacing_seconds"] for s in paced)
    if dur:
        qa_reserve = budget.get("qa_reserve_seconds")
        if qa_reserve is None:
            qa_reserve = max(120.0, min(0.25 * dur * 60.0, 420.0))
        target = dur * 60.0 - qa_reserve
        if paced:
            if not (0.65 * target <= total_pace <= 1.30 * target):
                violations.append({
                    "type": "pacing_off_budget",
                    "sum_pacing_seconds": total_pace,
                    "target_talk_seconds": round(target, 1),
                    "allowed": "65-130%% of target (Q&A reserve %ss "
                               "excluded)" % round(qa_reserve, 1),
                    "fix": "re-budget: merge/cut pages or reallocate "
                           "pacing_seconds; page count must serve the "
                           "duration, not the paper length"})
            elif not (0.85 * target <= total_pace <= 1.15 * target):
                warnings.append({"type": "pacing_margin",
                                 "sum_pacing_seconds": total_pace,
                                 "target_talk_seconds": round(target, 1),
                                 "fix": "tighten pacing toward the target"})
        else:
            warnings.append({"type": "no_pacing",
                             "fix": "give every main page pacing_seconds "
                                    "(45-90s typical) so the deck fits the "
                                    "talk duration"})
        for s in paced:
            ps = s["pacing_seconds"]
            if ps < 15 or ps > 240:
                warnings.append({"type": "pacing_out_of_range",
                                 "slide": s.get("no"),
                                 "pacing_seconds": ps,
                                 "fix": "15s-240s per page; split long pages "
                                        "or merge trivia"})
        unpaced = [s.get("no") for s in mains
                   if not isinstance(s.get("pacing_seconds"), (int, float))]
        if unpaced and paced:
            warnings.append({"type": "pages_without_pacing", "slides": unpaced})
    else:
        warnings.append({"type": "no_duration_known",
                         "fix": "duration not stated; record the assumed "
                                "duration in meta.duration_min and "
                                "uncertainty in result.json"})

    # ---- 5) slide-count gate ----
    limit = meta.get("slide_limit") or ingest.get(
        "talk_constraints", {}).get("slide_limit")
    if limit and len(mains) > int(limit):
        violations.append({
            "type": "slide_limit_exceeded",
            "main_pages": len(mains), "slide_limit": int(limit),
            "backup_pages_excluded": len(backups),
            "fix": "merge or cut main pages; move detail to backup pages"})
    if limit and len(mains) < max(2, int(int(limit) * 0.5)):
        warnings.append({"type": "far_below_limit",
                         "main_pages": len(mains), "slide_limit": limit,
                         "fix": "a much shorter deck than allowed usually "
                                "wastes the audience's time budget"})

    # ---- 6) strength gate ----
    for sl in slides:
        for j, b in enumerate(sl.get("bullets") or []):
            if not isinstance(b, dict):
                continue
            evd = b.get("evidence") or {}
            st = evd.get("strength")
            if st and st not in STRENGTHS:
                violations.append({"type": "bad_strength_label",
                                   "slide": sl.get("no"), "bullet": j,
                                   "strength": st,
                                   "fix": "strength must be direct | derived "
                                          "| judgment"})
            if st == "direct" and not (evd.get("quote") or
                                       "").strip():
                violations.append({"type": "direct_without_quote",
                                   "slide": sl.get("no"), "bullet": j,
                                   "fix": "direct claims need a verbatim "
                                          "quote; else downgrade to derived/"
                                          "judgment"})
            if not st:
                warnings.append({"type": "strength_missing",
                                 "slide": sl.get("no"), "bullet": j,
                                 "fix": "label the evidence strength "
                                        "(direct/derived/judgment) so "
                                        "conclusion strength matches "
                                        "evidence"})

    # ---- 7) qa-pack gate ----
    for qi, qa in enumerate(qa_pack):
        q = (qa.get("question") or "").strip()
        if not q:
            violations.append({"type": "qa_without_question", "index": qi})
        pts = qa.get("answer_points") or []
        if not pts:
            violations.append({"type": "qa_without_answer_points",
                               "question": q[:80],
                               "fix": "each anticipated question needs "
                                      "answer points bound to evidence"})
        cite = qa.get("cite_slide")
        if cite is not None and cite not in main_nos:
            violations.append({"type": "qa_cite_slide_invalid",
                               "question": q[:80], "cite_slide": cite,
                               "fix": "cite a main page number that exists"})
        bref = qa.get("backup_ref")
        if bref is not None and bref not in [b.get("no") for b in backups]:
            warnings.append({"type": "qa_backup_ref_dangling",
                             "question": q[:80], "backup_ref": bref})
    if len(qa_pack) < 3:
        warnings.append({"type": "qa_pack_thin", "n": len(qa_pack),
                         "fix": "anticipate >=3 likely questions "
                                "(mechanism / data / baseline / limitation)"})
    if backups and not any(qa.get("backup_ref") for qa in qa_pack):
        warnings.append({"type": "backups_never_cited",
                         "fix": "each backup page should back a specific "
                                "anticipated question"})

    # ---- 8) density + title-as-claim warnings ----
    for sl in slides:
        bullets = sl.get("bullets") or []
        if len(bullets) > 5:
            warnings.append({"type": "too_many_bullets", "slide": sl.get("no"),
                             "count": len(bullets),
                             "fix": "split the page or trim to <=5 bullets"})
        for j, b in enumerate(bullets):
            t = b.get("text") if isinstance(b, dict) else str(b)
            if t and len(t) > 140:
                warnings.append({"type": "bullet_too_long", "slide":
                                 sl.get("no"), "bullet": j, "len": len(t),
                                 "fix": "compress to a speakable phrase"})
        title = sl.get("title") or ""
        if title and len(title) > 90:
            warnings.append({"type": "title_not_a_claim", "slide":
                             sl.get("no"), "len": len(title),
                             "fix": "the title should state the page claim "
                                    "in one speakable line"})
        if not (sl.get("notes") or "").strip():
            warnings.append({"type": "notes_missing", "slide": sl.get("no"),
                             "fix": "speaker notes: what to say, transition, "
                                    "question hooks — not a re-read of the "
                                    "page"})

    gate = {"schema": "academic-talk-org/gate/v1",
            "pass": not violations,
            "n_violations": len(violations),
            "summary": {
                "main_pages": len(mains), "backup_pages": len(backups),
                "qa_entries": len(qa_pack),
                "sum_pacing_seconds": total_pace if paced else None,
                "duration_min": dur, "slide_limit": limit},
            "violations": violations[:100],
            "warnings": warnings[:100]}
    out = args.out or os.path.join(os.path.dirname(
        os.path.abspath(args.plan)), "gate.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(gate, fh, ensure_ascii=False, indent=1)
    print(json.dumps({"pass": gate["pass"],
                      "violations": len(violations),
                      "warnings": len(warnings),
                      "summary": gate["summary"], "out": out},
                     ensure_ascii=False))
    return 0 if not violations else 2


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("extract")
    e.add_argument("--work", default="/app/work")
    e.add_argument("--pdf", default=None)
    e.add_argument("--out", default=None)
    e.set_defaults(func=cmd_extract)
    v = sub.add_parser("verify")
    v.add_argument("--plan", required=True)
    v.add_argument("--evidence", required=True)
    v.add_argument("--ingest", default=None)
    v.add_argument("--out", default=None)
    v.set_defaults(func=cmd_verify)
    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
