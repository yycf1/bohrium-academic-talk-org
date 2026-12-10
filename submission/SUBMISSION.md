# academic-talk-org — submission notes

Skill for the Bohrium/Playground challenge **challenge-20870c35**
(按听众与时长组织学术汇报的 Skill / A Skill for Organizing
Evidence-Based Academic Presentations).

## What it does

Turns a paper PDF + (template .pptx | starting deck) + fixed
audience/duration/slide-count constraints into a deliverable talk:

1. `brief.json` — report goal as checkable objectives + audience profile +
   time budget (talk seconds after Q&A reserve).
2. `narrative.json` — research question / contributions / results with
   evidence anchors / limitations.
3. `talk-plan.json` — page-level plan: one claim per page (title states
   it), narrative arc per audience, per-page `pacing_seconds`, verbatim
   evidence quotes with `direct|derived|judgment` strength labels,
   `qa_pack` (anticipated questions with evidence-bound answers and
   `cite_slide`) and marked backup pages.
4. Gated build: `org_evidence.py verify` fails on numbers not in source,
   ghost figure refs, quotes not on the cited page, pacing off budget,
   slide-limit overflow, dangling Q&A citations, direct-without-quote.
5. `org_build.py` renders the plan into an editable PPTX (masters never
   touched; backups appended with `[Backup]` suffix; xfrm-safe placeholder
   narrowing; figure crops from the PDF).
6. `org_export.py` converts to PDF, runs render checks (page count, title
   survival, blank pages, fonts), publishes `deck.pdf` + `renders/*.png`
   next to the deck.
7. `result.json` — honest status, page_evidence map, pacing table,
   qa_pack, sources, uncertainties, change log; covers the case's
   `output_contract` fields.

## Layout

```
SKILL.md                      this skill's instructions (entry point)
scripts/org_ingest.py         phase 0: materials, constraints, time budget
scripts/org_evidence.py       phase 4: evidence extraction + verification gate
scripts/org_build.py          phase 5: master-preserving pptx build/adapt
scripts/org_export.py         phase 6: pdf export, render checks, previews
references/talk-plan-schema.md
references/audience-profiles.md
references/narrative-templates.md
references/evidence-rules.md
references/iteration-playbook.md
references/failure-playbook.md
examples/minimal-example.md    illustrative micro-example (marked)
GITHUB_URL.txt                 public repo link
```

## Dependencies

- Python 3.8+; `python-pptx` (build), `pymupdf` (text + crops + render
  checks), `Pillow` (blank-page check). Fallbacks: `pdftotext` (text),
  none required for the rest. PDF export needs `soffice`/`libreoffice`;
  without it the skill degrades honestly (deck + not-run render checks).
  No network access needed at any phase.

## Usage (one full run)

```bash
python3 scripts/org_ingest.py --case /input/case.json \
  --task /input/task.md --work /app/work \
  --result-out /app/output/result.json
# model: write /app/work/brief.json, narrative.json, talk-plan.json
python3 scripts/org_evidence.py extract --work /app/work
python3 scripts/org_evidence.py verify --plan /app/work/talk-plan.json \
  --evidence /app/work/evidence.json --ingest /app/work/ingest.json
python3 scripts/org_build.py --plan /app/work/talk-plan.json \
  --ingest /app/work/ingest.json --out /app/output/deck.pptx \
  --work /app/work --version-tag v1 --change-note "initial build"
python3 scripts/org_export.py --deck /app/output/deck.pptx --work /app/work
# model: fill /app/output/result.json per phase 7
```

Inputs: `case.json` (task, audience, duration_min, slide_limit,
language, optional output_contract), `task.md`, paper PDF, optional
template/starting deck. Outputs: `/app/output/deck.pptx` (+ `deck.pdf`,
`renders/`), `result.json`; intermediate evidence under `/app/work`.

## Scope & limits

- In scope: organising existing material into an audience/duration-fitted,
  evidence-traceable, editable talk (planning, page claims, Q&A prep,
  template-compliant delivery).
- Out of scope: deep paper comprehension tooling, prose writing of
  manuscripts, and figure/data creation from scratch (adjacent topics).
- Known limits: figure cropping is heuristic (raster→vector→caption
  anchor) and reported; scanned PDFs need OCR the runtime may not have
  (honest degradation); pacing sums measure planned speaking time, not
  live delivery.

## Maintenance

Version bumps = edit `talk-plan-schema.md` + the gate in
`org_evidence.py` together. Tests: the localtest/ folder in the GitHub
repo (not part of the submission bundle) builds fixture cases (build /
adapt / degraded) and asserts gate behaviour.

## Version

v1.0.0 — 2026-12-10 — initial submission (see metadata in SKILL.md).
