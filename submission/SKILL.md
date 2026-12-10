---
name: academic-talk-org
description: Organize a paper into an audience- and duration-fitted academic talk (组会/答辩/评审) — report brief with checkable goals, audience profile, time budget with per-page pacing, narrative arc instead of paper-order copying, one claim per page with verbatim evidence and strength labels, speakable notes, anticipated Q&A with backup slides, master-preserving editable .pptx with render checks and diffs. Use when asked to prepare or reorganize 学术汇报/演示 slides under audience, time or slide-count constraints.
---

# academic-talk-org — audience- and duration-driven talk organisation

You are turning real research material into a talk that can be delivered to
a SPECIFIC audience in a SPECIFIC time budget. The non-negotiables:

1. **Goal → audience → duration decide the pages**, not the paper's section
   order or its length.
2. Every on-slide number or claim is copied **verbatim** from the source and
   carries an **evidence anchor** (figure/table/section/page + quote) and a
   **strength label** (direct / derived / judgment) — conclusion strength
   must match evidence strength.
3. Every page has ONE claim (its title), speakable speaker notes that are
   NOT a re-read of the page, and a pacing estimate in seconds; the sum
   fits the talk duration (Q&A reserve excluded).
4. Likely questions are anticipated with prepared, evidence-bound answers
   and **backup slides** that sit after the closing page, visibly marked.
5. The deck stays editable inside the given template (masters never
   modified) and ships with real rendered previews; every iteration is
   diffable and reversible; degradations are reported honestly.

## Inputs

- `/input/case.json` — the case: task instructions, constraints (audience,
  duration, slide limit, language, goal), `output_contract`.
- `/input/task.md` — the task statement. Read it; do not assume from labels.
- Materials discovered by `org_ingest.py`: paper PDF, template `.pptx`
  (master/layout based), and for edit tasks a starting deck `.pptx`.

Work under `/app/work`; final artifacts go under `/app/output` (editable
deck, rendered previews, evidence map, `result.json`). Scripts live next to
this file under `scripts/` — resolve them against this skill's base
directory (on the platform: `/skills/weekly-skill/scripts/`).

## Workflow (8 phases, run in order)

### Phase 0 — ingest (scripted, no model judgement)

```bash
python3 scripts/org_ingest.py --case /input/case.json --task /input/task.md \
  --work /app/work --result-out /app/output/result.json
```

Read `/app/work/ingest.json`. It tells you: which files exist, the route
(`build` = create from template; `adapt` = edit a starting deck), template
layouts/placeholders/fonts, per-page paper text under
`/app/work/materials/page-NNN.txt`, the parsed **talk constraints**
(audience / duration_min / slide_limit / language / goal) and a derived
**time budget** (talk seconds after Q&A reserve, suggested content pages).
If `status=error` (no PDF / locked), follow `references/failure-playbook.md`
and degrade honestly.

### Phase 1 — report brief (model; the organisation contract)

Write `/app/work/brief.json` following `references/audience-profiles.md`:

```json
{
  "goal": "what this talk must achieve, from the case task",
  "objectives": [
    {"objective": "audience should leave believing X",
     "check": "how to verify the deck delivers it (which pages)",
     "basis": "why this objective follows from the task/audience"}
  ],
  "audience": {
    "type": "group meeting | defense | review panel | collaborators | public",
    "prior_knowledge": "...", "concerns": ["..."],
    "likely_challenges": ["questions they will ask"],
    "background_share": "0.2", "terminology": "define X, assume Y",
    "evidence_depth": "headline numbers + one figure per claim | full tables"
  },
  "duration_min": 12,
  "time_budget": {"talk_seconds": 600, "qa_reserve_seconds": 240,
                  "content_pages": 8},
  "out_of_scope": ["what NOT to include and why (the taking decisions)"]
}
```

Objectives must be checkable ("by the end, the panel can state the
novelty claim"), never vague ("present the paper well").

### Phase 2 — narrative extraction (model, from the page texts)

Read the page texts (skip boilerplate). Extract, as short strings:
- research question; contributions chain (ordered); key results with their
  evidence anchors (figure/table/page); limitations; related-work position.

Write `/app/work/narrative.json`:
`{research_question, contributions[], results[{claim, evidence}], limitations[], audience_notes}`.

### Phase 3 — talk plan (model; the ONLY place content is authored)

Write `/app/work/talk-plan.json` following `references/talk-plan-schema.md`
and the arc templates in `references/narrative-templates.md`. Core rules:

- order pages by the ARGUMENT the audience needs (see the arc templates),
  never by the paper's section order;
- one claim per page; the page title STATES the claim (≤ ~10 words);
  bullets are speakable phrases (≤ 5 per page), never pasted sentences;
- every bullet carries `evidence: {kind, loc, page, quote, strength}`;
  numbers are copied character-for-character; `strength`:
  `direct` (verbatim quote/number in front of you), `derived` (computed
  only from quoted numbers, e.g. a delta stated as delta), `judgment`
  (interpretation — allowed only in notes, conclusions and Q&A, and must
  be labelled as such);
- every page carries `pacing_seconds` (45–90 typical) and a `section`
  (opening / background / approach / results / discussion / closing);
  the sum must fit the time budget from Phase 0;
- figures: decide `crop_from_pdf` (raster/vector figure worth showing),
  `reference_only` (bitmap we cannot re-derive, or minor figure), or
  `redraw` only when the underlying numbers are in a table AND the table
  numbers are quoted in the plan — never redraw from memory;
- `notes` = what to SAY (transition in/out, emphasis, which question this
  page invites), never a re-read of the page text; start with the pacing
  tag like `[~60s]`;
- `qa_pack` (≥ 3 entries): anticipated questions from the audience profile
  (mechanism / data / baselines / limitations / generality), each with
  `answer_points[]` bound to evidence, `cite_slide` (the live page to
  point at) and `backup_ref` when a backup page exists;
- `backup: true` pages (raw tables, extra figures, derivation) are
  excluded from the slide limit and pacing; each should serve a qa_pack
  entry.

### Phase 4 — evidence & organisation gate (scripted; must pass)

```bash
python3 scripts/org_evidence.py extract --work /app/work
python3 scripts/org_evidence.py verify --plan /app/work/talk-plan.json \
  --evidence /app/work/evidence.json --ingest /app/work/ingest.json
```

`verify` fails (exit 2) on: numbers not present verbatim in the source,
figure/table references that do not exist, quotes not found on the cited
page, pacing off the time budget, main pages over the slide limit,
dangling Q&A citations, `direct` strength without a quote. Fix the PLAN
(never edit evidence.json to silence the gate), re-run until pass.
Warnings (density, thin qa_pack, missing strength labels) should be fixed
when cheap.

### Phase 5 — build/adapt (scripted, master-preserving)

```bash
python3 scripts/org_build.py --plan /app/work/talk-plan.json \
  --ingest /app/work/ingest.json --out /app/output/deck.pptx \
  --work /app/work --version-tag v1 \
  --change-note "initial build from brief + narrative"
```

`build`: copies the template, adds slides via its layouts, fills only
placeholders, crops figures from the PDF, writes speaker notes; backup
pages are appended after the closing page with a visible `[Backup]` title
suffix. `adapt`: copies the starting deck, edits only the targeted slides
(old→new logged), appends pages from template layouts when needed, trims
main-page overflow. Read `/app/work/build-report.json` (layout choices,
pacing summary, overflow warnings): fix warnings by shortening text or
splitting pages in the plan, then re-run Phases 4–5.

### Phase 6 — export, render checks, publish previews (scripted)

```bash
python3 scripts/org_export.py --deck /app/output/deck.pptx --work /app/work
```

Checks page-count match, title text survival in the PDF, blank pages,
records fonts, and copies `deck.pdf` + `renders/slide-NN.png` next to the
deck (default `/app/output`) so the editable file ships with real rendered
previews. If no converter exists it degrades honestly (deck stays the
deliverable; render checks are reported as not-run, never as passed).

### Phase 7 — assemble result.json (model)

Fill `/app/output/result.json` (skeleton from Phase 0) with: `status`
(ok/partial/error + reason), `brief` (from Phase 1), `deck` (route, main +
backup slide counts, template used), `page_evidence` — one entry per
slide: `{no, section, role, title, claim, evidence:[{kind, loc, page,
quote, strength}], pacing_seconds, backup, figure_actions}` —,
`pacing_table` (per page + sum vs budget), `qa_pack`, `narrative`,
`sources` (file paths + paper identity), `export_checks` (from
export-report), `checks` (gate + build results), `uncertainty` (figure
crop method, heuristics, template deviations, assumptions like an assumed
duration), `changes` (version log). Include every `output_contract` field
from the case; if a field cannot be produced, state why honestly.

### Phase 8 — self-review before declaring done (model)

Re-read the rubric essence: (a) pick 2 pages at random and re-verify their
quotes against `materials/page-NNN.txt`; (b) check the narrative serves
the audience profile (a defense panel wants novelty+boundary, a group
meeting wants progress+risk); (c) confirm the deck answers "what do I say
at minute N" via the pacing table; (d) confirm the Q&A prep cites real
pages. Fix and re-run the gate if anything is off; record what you checked
in `result.json.checks.self_review`.

## Iteration (edit tasks, audience/duration switches, reviewer feedback)

1. Edit `talk-plan.json` (never the deck XML by hand). For an audience or
   duration switch, redo Phases 1–3 first (the brief changes the plan),
   then continue.
2. Re-run Phase 4 (gate) → Phase 5 with `--version-tag v2 --change-note
   "what and why"` → Phase 6 with `--diff-a work/versions/v1/slide-text.json
   --diff-b work/versions/v2/slide-text.json`.
3. The page-level diff lands in export-report.json — attach it to
   `result.json.changes`. To roll back: rebuild from
   `work/versions/vN/talk-plan.json`.

## Failure handling (summary)

Missing figure → `reference_only` + note. Bitmap figure we cannot take
numbers from → cite the original, no invented curves. Formula/symbol lost
in text extraction → quote its number and page, mark rendering as
uncertain, never re-typeset from memory. Template lacks a needed slot →
pick nearest layout, record deviation. Font missing → keep template
fonts, never inject exotic fonts. Slide over limit → merge weakest pages
or move to backup, record the trade-off. Export fails → deliver editable
pptx + honest degradation. Time/page mismatch → re-budget, do not cram.
No duration stated → assume one from the talk type, record it in
uncertainty. Details: `references/failure-playbook.md`.

## Hard rules

1. Never fabricate or round a number; the gate enforces verbatim sourcing.
2. Never put a `judgment`-strength claim on a slide as if it were a
   measured result; label it.
3. Never modify slide masters/layouts/theme of the template or starting
   deck.
4. Never claim a render check passed when it was not run.
5. Never paste whole paper paragraphs into body placeholders.
6. Text resources are UTF-8; scripts are stdlib + python-pptx + pymupdf
   only (pdfminer/pdftotext as fallbacks), no network needed.

## References

- `references/talk-plan-schema.md` — the plan JSON contract (slides, qa
  pack, backups) and the brief schema
- `references/audience-profiles.md` — audience profile library (group
  meeting / defense / review panel / collaborators / public) and how each
  changes background, terminology, evidence depth and Q&A pressure
- `references/narrative-templates.md` — narrative arc templates per
  goal/audience + pacing rules and the one-claim compression recipe
- `references/evidence-rules.md` — evidence kinds, strength ladder,
  quoting rules, figure redraw-vs-crop decision tree
- `references/iteration-playbook.md` — versioning, diffs, rollback,
  audience/duration switch recipes
- `references/failure-playbook.md` — degradation matrix
- `examples/minimal-example.md` — one worked micro-example (marked as
  illustrative, not a formal case result)
