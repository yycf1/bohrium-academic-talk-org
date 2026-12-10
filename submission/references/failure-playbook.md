# Failure playbook — degradation matrix

Every failure has a status, an honest report line, and a next action.
`result.json.status` becomes `partial` when the deck degrades but still
delivers; `error` only when nothing reviewable was produced. Never
fabricate content to cover a failure; never report a check that did not
run.

| Failure | Detect | Degrade to | Report |
|-|-|-|-|
| No paper PDF / unreadable | ingest status=error | no deck; honest error | status=error + reason |
| Locked PDF | engine=locked | no text extraction | status=error; ask for unlock |
| No PDF text engine (no pymupdf/pdftotext) | engine=unavailable | try harness pdf-text-tool if exposed; else error | status=error + reason |
| Text layer garbled (scanned PDF) | materials/page-*.txt near-empty | probe OCR if available; else treat as no-text, build only from other materials, mark uncertainty | uncertainty + status=partial |
| Missing figure (label cited but not in source) | gate figure_ref_not_in_source | remove the ref or reference_only with the paper's own numbering | gate log |
| Figure region not found / crop empty | build-report crop note | reference_only + note | uncertainty |
| Bitmap too low-res | visual/dpi check | show smaller, or reference_only; never upscale-invent | uncertainty |
| Formula/symbols lost in extraction | garbled eq text | cite eq number + page, quote prose definition, no re-typesetting from memory | uncertainty |
| Template lacks needed slot | no matching layout/placeholder | nearest layout; bullets to notes if body missing | template deviation list |
| Template conflicts with content (fixed footers, logos eating space) | overlap warnings | shorten text, narrow placeholders (recorded), never master edits | build warnings |
| Font missing at export | fc-list / fonts_in_pdf vs template | keep template fonts, substitution noted | export report |
| Export converter missing/fails | export degradation | deliver editable .pptx; previews reported not-run | degradation note |
| Render blank pages | blank_check | rebuild that page (usually empty placeholder); if persistent, mark | export report |
| Slide count over limit | gate slide_limit_exceeded | merge weakest pages or move to backups | gate log |
| Pacing off budget | gate pacing_off_budget | re-budget: cut/merge pages, reallocate seconds | gate log |
| Duration not stated | no_duration_known | assume from talk type (e.g. group meeting ≈ 15 min), plan to it | uncertainty entry |
| No Q&A material / no limitations section | narrative lacks fields | qa_pack answers say "not covered in source" citing scope passage | qa honesty |
| Time/timeout pressure mid-run | elapsed vs budget | ship the passing-gate version you have; finish result.json first | status=partial + note |
| python-pptx unavailable | import error at build | author plan + evidence map + markdown deck draft as text; honest error for pptx | status=partial |

## Honesty contract

- A degraded run reports `status: partial`, the failure list, and what WAS
  produced (evidence map can be complete even when the deck is not).
- "Evaluation failed" language belongs to the platform, not you: your
  result.json states facts (files produced, checks run/not run).
- Uncertainty entries name the heuristic and where it applied (e.g.
  "figure crop via caption_anchor heuristic, page 4").
