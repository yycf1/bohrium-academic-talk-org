# Iteration playbook — versions, diffs, rollback, re-planning

## The one rule

Edits happen in `talk-plan.json` (and, for audience/duration switches,
`brief.json` first), never in the exported deck XML. Re-run the gate, then
the build with a new version tag; the page-level diff is your audit trail.

## Standard loop

1. Change the plan (shorten a bullet, move a page, add a backup).
2. `org_evidence.py verify ...` — must pass before building.
3. `org_build.py ... --version-tag v2 --change-note "what and why"`.
4. `org_export.py ... --diff-a work/versions/v1/slide-text.json
   --diff-b work/versions/v2/slide-text.json` — the diff lands in
   export-report.json; attach it to `result.json.changes`.
5. Rollback = rebuild from `work/versions/vN/talk-plan.json` with that
   tag's plan (snapshots keep plan + slide-text + deck per version).

## Audience switch (the case asks: same work, new audience)

A switch is a RE-PLAN, not a restyle:
1. Rewrite `brief.json` (new profile: background_share, terminology,
   evidence_depth, likely_challenges).
2. Re-select pages with the taking rules — the page SET usually changes
   (defense novelty chain ≠ group-meeting progress arc).
3. Re-budget pacing (Q&A reserve grows for defense/review).
4. Rewrite qa_pack for the new audience's questions; retarget backups.
5. Build as v2 with change-note "audience X → Y: pages dropped/added/..."
   and put the page-set diff in result.json.changes so the adaptation is
   auditable.

## Duration switch (e.g. 20 min → 8 min)

1. Recompute the time budget; the target content pages drop.
2. Do NOT shrink fonts or cram bullets — cut to the arc's spine: keep one
   page per headline claim, push detail to notes/backups.
3. Re-run pacing gate; update the checkpoint sentence in the closing
   notes.
4. Long→short usually promotes former backups to nowhere (they stay
   backups); short→long may promote a backup to a main page — re-evidence
   it if promoted (it must pass the main-page gates again).

## Reviewer feedback loop

Map each comment to one of: plan content (edit bullets/titles), structure
(move/cut pages — update sections + pacing), evidence (fix quotes/strength
— gate re-run mandatory), or template/export (fix in build/export
settings). Log the mapping in the change-note so the next reader can
verify the feedback was addressed, page by page.
