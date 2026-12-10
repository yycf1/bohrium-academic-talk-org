#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build local test fixtures for academic-talk-org: a small synthetic paper
PDF (vector figure + table), a simple template pptx, a starting deck to
adapt, and three case.json inputs. Test-only; not part of the submission
bundle."""
import json
import os
import sys

OUT = os.path.dirname(os.path.abspath(__file__))
INPUTS = os.path.join(OUT, "inputs")


def make_paper_pdf(path):
    from reportlab.lib.pagesizes import LETTER
    from reportlab.pdfgen import canvas

    c = canvas.Canvas(path, pagesize=LETTER)
    W, H = LETTER
    # page 1: title + abstract with numbers
    c.setFont("Helvetica-Bold", 14)
    c.drawString(72, H - 72, "FusionQA: Retrieval-Augmented Answering with Calibrated Fusion")
    c.setFont("Helvetica", 10)
    text = (
        "Abstract. We present FusionQA, a retrieval-augmented question answering\n"
        "system that calibrates retriever confidence before fusion. Across three\n"
        "benchmarks, FusionQA improves exact match from 62.4 to 71.8 on NaturalQA,\n"
        "from 55.1 to 63.9 on TriviaQA, and from 48.7 to 56.2 on SQuAD-opendra. The\n"
        "calibration loss reduces fusion error by 23.5% relative to uncalibrated\n"
        "concatenation. Code and models are released for reproducibility."
    )
    for i, line in enumerate(text.split("\n")):
        c.drawString(72, H - 100 - 12 * i, line)
    # page 2: intro
    c.showPage()
    c.setFont("Helvetica-Bold", 12)
    c.drawString(72, H - 72, "1 Introduction")
    c.setFont("Helvetica", 10)
    intro = (
        "Open-domain QA systems suffer from noisy retrieval. Prior fusion\n"
        "approaches concatenate passages with equal weight, which we show is\n"
        "suboptimal when retriever confidence varies by an order of magnitude.\n"
        "We ask: can calibration improve fusion without extra inference cost?"
    )
    for i, line in enumerate(intro.split("\n")):
        c.drawString(72, H - 96 - 12 * i, line)
    # page 3: method
    c.showPage()
    c.setFont("Helvetica-Bold", 12)
    c.drawString(72, H - 72, "2 Method")
    c.setFont("Helvetica", 10)
    meth = (
        "FusionQA scores each passage with a temperature-scaled retriever,\n"
        "then fuses top-10 passages weighted by calibrated probability. The\n"
        "calibration loss L = CE(p_cal, y) is applied on a held-out split of\n"
        "8,000 examples (2). Training uses AdamW with lr 3e-5 for 3 epochs."
    )
    for i, line in enumerate(meth.split("\n")):
        c.drawString(72, H - 96 - 12 * i, line)
    # page 4: figure (vector drawing) + caption + table
    c.showPage()
    c.setFont("Helvetica-Bold", 12)
    c.drawString(72, H - 72, "3 Results")
    # vector "figure": two line plots drawn as polygons
    x0, y0, w, h = 90, H - 320, 220, 180
    c.rect(x0, y0, w, h)
    c.setStrokeColorRGB(0.2, 0.2, 0.8)
    c.setLineWidth(2)
    p1 = [(x0 + 10, y0 + 30), (x0 + 60, y0 + 70), (x0 + 110, y0 + 95),
          (x0 + 160, y0 + 120), (x0 + 210, y0 + 150)]
    path = c.beginPath()
    path.moveTo(*p1[0])
    for pt in p1[1:]:
        path.lineTo(*pt)
    c.drawPath(path)
    c.setStrokeColorRGB(0.8, 0.3, 0.2)
    p2 = [(x0 + 10, y0 + 25), (x0 + 60, y0 + 40), (x0 + 110, y0 + 55),
          (x0 + 160, y0 + 62), (x0 + 210, y0 + 70)]
    path = c.beginPath()
    path.moveTo(*p2[0])
    for pt in p2[1:]:
        path.lineTo(*pt)
    c.drawPath(path)
    c.setFont("Helvetica", 9)
    c.drawString(x0, y0 - 14, "Figure 2: Exact match vs. number of fused passages "
                              "(blue: calibrated, red: uncalibrated).")
    # table
    ty = y0 - 60
    c.setFont("Helvetica-Bold", 9)
    c.drawString(72, ty, "Table 1: Exact match (%) on three benchmarks.")
    c.setFont("Helvetica", 9)
    rows = [
        ("System", "NaturalQA", "TriviaQA", "SQuAD-opendra"),
        ("Baseline", "62.4", "55.1", "48.7"),
        ("FusionQA", "71.8", "63.9", "56.2"),
    ]
    for r, row in enumerate(rows):
        c.drawString(72, ty - 14 * (r + 1), "  ".join(row))
    c.setFont("Helvetica", 10)
    para = (
        "Table 1 summarizes exact match. FusionQA gains +9.4 points on\n"
        "NaturalQA, +8.8 on TriviaQA, and +7.5 on SQuAD-opendra. Figure 2\n"
        "shows gains grow with more fused passages up to 10."
    )
    for i, line in enumerate(para.split("\n")):
        c.drawString(72, ty - 70 - 12 * i, line)
    # page 5: limitations + scope
    c.showPage()
    c.setFont("Helvetica-Bold", 12)
    c.drawString(72, H - 72, "4 Limitations")
    c.setFont("Helvetica", 10)
    lim = (
        "Calibration adds 1.2 ms latency per query on our V100 setup.\n"
        "Multilingual transfer is untested; all benchmarks are English.\n"
        "Long-form generative QA is out of scope. All comparisons use\n"
        "identical splits and the same retriever per benchmark."
    )
    for i, line in enumerate(lim.split("\n")):
        c.drawString(72, H - 96 - 12 * i, line)
    c.save()


def make_template_pptx(path):
    """A minimal but real template: layouts with title/body placeholders and
    a footer text box grafted onto every layout (visual contract)."""
    from pptx import Presentation
    from pptx.util import Inches, Pt
    import copy as _copy

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    master = prs.slide_masters[0]
    scratch_prs = Presentation()
    scratch = scratch_prs.slides.add_slide(
        scratch_prs.slide_masters[0].slide_layouts[6])
    footer = scratch.shapes.add_textbox(Inches(0.4), Inches(7.0),
                                        Inches(12.5), Inches(0.3))
    footer.text_frame.text = "FusionQA — talk template"
    for run in footer.text_frame.paragraphs[0].runs:
        run.font.size = Pt(10)
    for lay in master.slide_layouts:
        lay.shapes._spTree.append(_copy.deepcopy(footer._element))
    try:
        master.slide_layouts[5].name = "Title Only"
        master.slide_layouts[6].name = "Blank"
    except Exception:
        pass
    prs.save(path)


def make_starting_deck(path, template_path):
    """Starting deck to adapt: a paper-order draft written for the WRONG
    audience (wall-of-text, imprecise numbers) — the reorganisation
    target."""
    from pptx import Presentation
    import shutil

    shutil.copy2(template_path, path)
    prs = Presentation(path)
    lay = prs.slide_masters[0].slide_layouts[1]  # Title and Content
    pages = [
        ("FusionQA paper: section-by-section walkthrough (DRAFT)",
         ["Abstract: improves EM from 62 to about 72 on NaturalQA-ish data",
          "also TriviaQA improved slightly and SQuAD too",
          "calibration reduces fusion error by roughly a quarter",
          "method: retriever + fusion + some calibration thing (see paper)",
          "training details: AdamW, small lr, few epochs",
          "results tables copied in appendix of paper"]),
        ("Introduction (full text)",
         ["Open-domain QA systems suffer from noisy retrieval. Prior fusion",
          "approaches concatenate passages with equal weight, which we show",
          "is suboptimal when retriever confidence varies by an order of",
          "magnitude. We ask: can calibration improve fusion without extra",
          "inference cost? This paragraph is pasted from the paper."]),
        ("Conclusions and future work",
         ["works well (see above)",
          "latency unknown on other hardware",
          "maybe multilingual later",
          "thanks"]),
    ]
    for title, bullets in pages:
        slide = prs.slides.add_slide(lay)
        slide.shapes.title.text = title
        body = slide.placeholders[1]
        tf = body.text_frame
        tf.text = bullets[0]
        for b in bullets[1:]:
            p = tf.add_paragraph()
            p.text = b
    prs.save(path)


def main():
    os.makedirs(INPUTS, exist_ok=True)
    paper = os.path.join(INPUTS, "paper.pdf")
    template = os.path.join(INPUTS, "template.pptx")
    starting = os.path.join(INPUTS, "starting-deck.pptx")
    make_paper_pdf(paper)
    make_template_pptx(template)
    make_starting_deck(starting, template)

    cases = {
        "build": {
            "case_id": "localtest-build",
            "task": "Prepare a 10-minute group-meeting talk from the paper "
                    "using the provided template. Max 8 slides (backup "
                    "pages for Q&A do not count). Include anticipated "
                    "questions with prepared answers.",
            "slide_limit": 8, "audience": "group meeting",
            "duration_min": 10, "language": "en",
            "goal": "update the lab on FusionQA and decide next step",
            "paper": "paper.pdf", "template": "template.pptx",
            "output_contract": {"fields": ["deck", "page_evidence",
                                           "pacing_table", "qa_pack",
                                           "export_checks"]},
        },
        "adapt": {
            "case_id": "localtest-adapt",
            "task": "Reorganise the attached draft deck for a 15-minute "
                    "thesis defense: fix all numbers to match the paper, "
                    "restructure from paper-order into a novelty chain, "
                    "add speaker notes and Q&A backups. Edit the starting "
                    "deck; max 8 main slides.",
            "slide_limit": 8, "audience": "defense",
            "duration_min": 15, "language": "en",
            "paper": "paper.pdf", "template": "template.pptx",
            "starting_deck": "starting-deck.pptx",
            "output_contract": {"fields": ["deck", "page_evidence",
                                           "pacing_table", "qa_pack",
                                           "export_checks", "edits"]},
        },
        "degraded": {
            "case_id": "localtest-degraded",
            "task": "Create a deck from the paper for a 6-minute review "
                    "panel briefing (no template provided; the paper "
                    "references Figure 7 which does not exist).",
            "slide_limit": 4, "audience": "review panel",
            "duration_min": 6, "language": "en",
            "paper": "paper.pdf",
            "output_contract": {"fields": ["deck", "page_evidence",
                                           "pacing_table"]},
        },
    }
    import shutil
    for name, case in cases.items():
        d = os.path.join(OUT, "cases", name, "input")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "case.json"), "w", encoding="utf-8") as fh:
            json.dump(case, fh, indent=1)
        with open(os.path.join(d, "task.md"), "w", encoding="utf-8") as fh:
            fh.write(case["task"] + "\n")
        shutil.copy2(paper, os.path.join(d, "paper.pdf"))
        if name != "degraded":
            shutil.copy2(template, os.path.join(d, "template.pptx"))
        if name == "adapt":
            shutil.copy2(starting, os.path.join(d, "starting-deck.pptx"))
    print(json.dumps({"inputs": INPUTS,
                      "cases": sorted(os.listdir(os.path.join(OUT, 'cases')))}))


if __name__ == "__main__":
    sys.exit(main())
