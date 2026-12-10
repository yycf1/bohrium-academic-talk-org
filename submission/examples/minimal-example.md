# Minimal worked example — ILLUSTRATIVE ONLY

> This is a fabricated micro-example showing the interface and the shape
> of artifacts. It is NOT a formal case result; the platform's fixed cases
> provide their own papers and constraints.

## Input (example case.json)

```json
{
  "case_id": "EXAMPLE-ONLY",
  "task": "Prepare a 10-minute group-meeting talk from the attached paper;
          max 6 slides; include anticipated questions.",
  "slide_limit": 6, "audience": "group meeting", "language": "en",
  "duration_min": 10,
  "paper": "paper.pdf", "template": "template.pptx",
  "output_contract": {"fields": ["deck", "page_evidence", "pacing_table",
                                 "qa_pack", "export_checks"]}
}
```

## Phase 0 — ingest (scripted)

```bash
python3 scripts/org_ingest.py --case /input/case.json \
  --task /input/task.md --work /app/work \
  --result-out /app/output/result.json
```

prints (example): `route: build`, `constraints: {audience: "group
meeting", duration_min: 10.0, slide_limit: 6}`, `time_budget:
{talk_seconds: 480, qa_reserve_seconds: 180, suggested_content_pages: 5}`.

## Phase 1 — brief.json (excerpt)

```json
{
  "goal": "Update the lab on FusionQA progress and get a decision on the
           multilingual extension",
  "objectives": [
    {"objective": "the room can state the calibration result and its cost",
     "check": "pages 3-5 carry the numbers; page 6 asks for the decision",
     "basis": "group-meeting profile: progress + decisions"}
  ],
  "audience": {"type": "group meeting",
    "prior_knowledge": "knows RAG; has seen last month's numbers",
    "likely_challenges": ["is 62.4→71.8 fair against the same splits?",
                           "latency cost?"],
    "background_share": 0.15, "evidence_depth":
    "headline numbers + one figure per claim"},
  "duration_min": 10,
  "time_budget": {"talk_seconds": 480, "qa_reserve_seconds": 180,
                  "content_pages": 5},
  "out_of_scope": ["related-work survey (advisor did not ask)",
                   "training details beyond lr/epochs"]
}
```

## Phase 3 — talk-plan.json (excerpt: one main page, one backup, qa_pack)

```json
{
  "meta": {"route": "build", "slide_limit": 6, "duration_min": 10,
           "audience": "group meeting"},
  "slides": [
    {"no": 4, "section": "results", "role": "result",
     "title": "Calibrated fusion lifts NaturalQA EM 62.4 → 71.8",
     "bullets": [
       {"text": "+9.4 EM over uncalibrated concatenation",
        "evidence": {"kind": "table", "loc": "p.4 Table 1", "page": 4,
          "quote": "Baseline 62.4 55.1 48.7 FusionQA 71.8 63.9 56.2",
          "strength": "derived"}},
       {"text": "gains grow with fused passages, saturating at 10",
        "evidence": {"kind": "figure", "loc": "p.4 Figure 2", "page": 4,
          "quote": "Figure 2: Exact match vs. number of fused passages",
          "strength": "direct"}}],
     "figures": [{"source": "Figure 2", "action": "crop_from_pdf",
                  "pdf_page": 4}],
     "notes": "[~75s] In: 'so does paying attention to confidence pay off?'
      Point at the blue curve. Out: 'but this costs 1.2 ms — next page.'
      If asked whether splits match the baseline: see backup 5.",
     "pacing_seconds": 75},
    {"no": 5, "role": "backup", "backup": true, "section": "results",
     "title": "Full benchmark table (backup)",
     "bullets": [
       {"text": "all three benchmarks, identical splits",
        "evidence": {"kind": "table", "loc": "p.4 Table 1", "page": 4,
          "quote": "Table 1: Exact match (%) on three benchmarks.",
          "strength": "direct"}}],
     "pacing_seconds": 0}
  ],
  "qa_pack": [
    {"question": "Are the baseline numbers on the same splits?",
     "audience_source": "group meeting — fairness concern",
     "answer_points": [
       {"text": "yes — identical splits, same table",
        "evidence": {"kind": "table", "loc": "p.4 Table 1", "page": 4,
          "quote": "Table 1: Exact match (%) on three benchmarks.",
          "strength": "direct"}}],
     "cite_slide": 4, "backup_ref": 5}
  ]
}
```

## Phase 4 — gate (example output)

```json
{"pass": true, "violations": 0, "warnings": 1,
 "summary": {"main_pages": 6, "backup_pages": 1, "qa_entries": 4,
             "sum_pacing_seconds": 455, "duration_min": 10}}
```

(the warning was `strength_missing` on the title page's affiliation
bullet — cosmetic, fixed in v2.)

## Phase 5–6 — build/export (example summary)

`org_build.py` → `n_slides: 7` (6 main + 1 backup, backup title carries
"[Backup]", pacing summary 455 s vs 480 s budget).
`org_export.py` → `page_count_match: true`, `text_survival_ok: true`,
`non_blank_ok: true`, previews published to `/app/output/deck.pdf` +
`/app/output/renders/`.

## Phase 7 — result.json (fields actually filled)

`status: ok`, `brief` (above), `deck {route: build, main_slides: 6,
backup_slides: 1}`, `page_evidence` (7 entries, one per slide),
`pacing_table` (7 rows + sum vs budget), `qa_pack` (4), `export_checks`,
`uncertainty: ["Figure 2 crop via vector_cluster heuristic"]`,
`changes: [v1 initial build]`.
