# localtest — academic-talk-org validation (not part of the submission bundle)

Reproducible local validation of the skill pipeline on synthetic fixtures
(the platform's 3 fixed cases are never available locally; these stand in
with the same input shape).

## Fixtures

`python -I localtest/make_fixtures.py` builds:

- `inputs/paper.pdf` — 5-page synthetic paper (FusionQA) with a vector
  figure + table + verbatim numbers (reportlab)
- `inputs/template.pptx` — real master/layout template with a footer
- `inputs/starting-deck.pptx` — a paper-order draft written for the wrong
  audience (wall-of-text bullets, imprecise numbers) for the adapt route
- `cases/{build,adapt,degraded}/input/` — case.json + task.md + materials

Authored plan fixtures (simulating model output, hand-checked against the
paper's verbatim numbers):

- `cases/build/plan/talk-plan.json` — group meeting, 10 min, 8+1 pages
- `cases/build/plan/bad-plan.json` — 7 planted violation classes
- `cases/adapt/plan/talk-plan.json` — defense, 15 min, 7+1 pages, edits
- `cases/degraded/plan/talk-plan.json` — review panel, 6 min, 4 pages

## Running a case

```bash
S=submission/scripts; C=localtest/cases/build
python -I $S/org_ingest.py --case $C/input/case.json --task $C/input/task.md \
  --work $C/work --result-out $C/output/result.json
python -I $S/org_evidence.py extract --work $C/work
python -I $S/org_evidence.py verify --plan $C/plan/talk-plan.json \
  --evidence $C/work/evidence.json --ingest $C/work/ingest.json
python -I $S/org_build.py --plan $C/plan/talk-plan.json \
  --ingest $C/work/ingest.json --out $C/output/deck.pptx \
  --work $C/work --version-tag v1
python -I $S/org_export.py --deck $C/output/deck.pptx --work $C/work
```

On Windows without soffice: `python -I localtest/com2pdf.py <deck> <dir>`
(PowerPoint COM) then pass `--pdf <dir>/deck.pdf` to org_export.py.

## Validated behaviour (2026-12-10, this run)

| Check | Result |
|-|-|
| ingest constraints (audience/duration/limit/goal) + time budget | ✓ group meeting 10 min → 450 s talk, 5 content pages suggested |
| gate: good build plan | ✓ pass, 8 main + 1 backup, pacing 460/450 s |
| gate: bad plan | ✓ exit 2, all 7 planted classes caught |
| gate: adapt plan pacing 495/720 s (69%) | ✓ violation-free, pacing_margin warning |
| build: master untouched, footer survives, [Backup] suffix | ✓ visual check on renders |
| build: figure crop lands, placeholder narrowing | ✓ slide-04, no overlap |
| adapt: old→new edit log, appended pages place figures | ✓ (bug found & fixed in v2) |
| export: page count / title survival / blank pages / previews | ✓ all green; 9 PNGs published |
| degraded: no template | ✓ blank 16:9 + recorded deviation |
| degraded: no converter | ✓ honest not-run, no fabricated checks |
| trace | ✓ 24 usable events (`playground trace validate`) |

## Trace

`python -I localtest/record_trace.py` re-runs the commands above (real
subprocess stdout) and writes `localtest/skill-agent-trace.jsonl`.
