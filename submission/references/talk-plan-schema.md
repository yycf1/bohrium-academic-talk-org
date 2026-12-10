# talk-plan.json schema (academic-talk-org/plan/v1)

The plan is the single authored artifact. The build script renders it; the
gate verifies it. Keep it pure UTF-8 JSON.

```json
{
  "schema": "academic-talk-org/plan/v1",
  "case_id": "case-xyz",
  "meta": {
    "route": "build | adapt",
    "title": "deck title",
    "slide_limit": 12,
    "audience": "group meeting | defense | review panel | collaborators | public",
    "duration_min": 15,
    "language": "en | zh",
    "paper": {"title": "...", "authors_short": "..."}
  },
  "narrative": {
    "research_question": "...",
    "contributions": ["..."],
    "limitations": ["..."]
  },
  "slides": [
    {
      "no": 1,
      "section": "opening | background | approach | results | discussion | closing",
      "role": "title | motivation | question | method | result | figure | table | limitation | related | conclusion | backup",
      "target_slide": 1,
      "title": "one-sentence claim (<= ~10 words)",
      "claim": "optional subtitle claim",
      "bullets": [
        {
          "text": "speakable phrase",
          "evidence": {
            "kind": "text | figure | table | equation",
            "loc": "p.5 §3.2 / Fig. 3 / Table 2",
            "page": 5,
            "quote": "verbatim snippet from that page",
            "strength": "direct | derived | judgment"
          }
        }
      ],
      "figures": [
        {
          "source": "Figure 3",
          "action": "crop_from_pdf | reference_only | redraw",
          "pdf_page": 7,
          "caption": "verbatim caption from the paper",
          "redraw_data": {"table": "Table 2", "rows": ["verbatim values"]}
        }
      ],
      "notes": "[~60s] what to say: transition in, emphasis, question this page invites, where the backup lives",
      "pacing_seconds": 60,
      "layout_hint": "substring of a template layout name (optional)",
      "action": "new | delete | replace_figure (adapt route only)",
      "backup": false
    }
  ],
  "qa_pack": [
    {
      "question": "How do you know the gain is not from X?",
      "audience_source": "review panel — baseline concern",
      "answer_points": [
        {"text": "ablation removes X and keeps +Y",
         "evidence": {"kind": "table", "loc": "Table 3", "page": 8,
                      "quote": "verbatim row text", "strength": "direct"}}
      ],
      "cite_slide": 6,
      "backup_ref": "B1"
    }
  ]
}
```

## Field rules

- `no` is the plan order (1-based). Backup pages may use plain integers in
  sequence (the `[Backup]` title suffix is added at build time); `B1`-style
  ids are allowed only in `qa_pack.backup_ref`, which must then match a
  backup page's `no` — use integers for `no` and reference that integer.
- `title` states the page claim; avoid noun-only titles like "Results".
- `bullets`: max 5 per page, each a phrase; never paste sentences from the
  paper — compress, but keep terminology and symbols identical.
- `evidence` is mandatory per bullet (the gate warns when missing).
  `page` is the PDF page number of the quote; `quote` must appear on that
  page verbatim (whitespace-insensitive). `strength` is mandatory in
  practice: `direct` requires a quote; `judgment` content belongs in
  notes/conclusions and must be visually labelled ("we believe", "our
  reading of").
- `pacing_seconds` is required on main pages; 45–90 s is typical, 15–240 s
  the accepted range. The gate sums main pages against
  `duration_min×60 − qa_reserve`.
- `backup: true` (or `role: "backup"`) pages: excluded from the slide
  limit and the pacing sum; each should be referenced by a qa_pack entry.
- `qa_pack` entries: `question`, `answer_points[]` (each with evidence,
  same rules as bullets), `cite_slide` = the live page to point at, and
  `backup_ref` when a backup page exists (its `no`).
- `figures[].action`:
  - `crop_from_pdf` — crop the actual figure region from the PDF page
    (script auto-detects raster/vector regions);
  - `reference_only` — cite in text, no image (use for bitmaps we cannot
    re-derive or minor figures);
  - `redraw` — allowed ONLY with `redraw_data` quoting verbatim table
    values; never redraw from memory.
- `notes` must add what the page cannot say: transitions, emphasis, the
  question this page invites, where the backup lives. Start with the
  pacing tag `[~60s]`.
- `meta.slide_limit` is a hard cap on MAIN pages; the build trims overflow
  from the end of the main flow and reports it — better to plan within the
  limit.

## brief.json schema (academic-talk-org/brief/v1) — Phase 1 artifact

```json
{
  "schema": "academic-talk-org/brief/v1",
  "goal": "from the case task, one sentence",
  "objectives": [
    {"objective": "audience leaves believing X",
     "check": "which pages deliver it and how to verify",
     "basis": "why the task/audience implies it"}
  ],
  "audience": {
    "type": "group meeting | defense | review panel | collaborators | public",
    "prior_knowledge": "what they already know",
    "concerns": ["what they care about"],
    "likely_challenges": ["questions they will ask"],
    "background_share": 0.2,
    "terminology": "define X; assume Y",
    "evidence_depth": "headline numbers + one figure per claim"
  },
  "duration_min": 12,
  "time_budget": {"talk_seconds": 600, "qa_reserve_seconds": 240,
                  "content_pages": 8},
  "out_of_scope": ["what was deliberately NOT put on pages, and why"]
}
```

Objectives are checkable commitments, not vibes: "the panel can restate
the novelty claim and its two supporting results (pages 3, 6, 7)" beats
"present the paper well". `out_of_scope` is where the taking decisions
live — it is what reviewers audit to see the deck was organised, not
compressed.
