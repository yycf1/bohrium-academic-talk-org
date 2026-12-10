# academic-talk-org

Skill submission for the Bohrium/Playground challenge
**challenge-20870c35** — 按听众与时长组织学术汇报的 Skill
(*A Skill for Organizing Evidence-Based Academic Presentations*).

## What it does

Turns a paper PDF + (template `.pptx` | starting deck) + fixed
audience / duration / slide-count constraints into a deliverable,
evidence-traceable academic talk. The skill's centre of gravity is the
**organisation** layer, not slide styling:

| Phase | Artifact | What it fixes |
|-|-|-|
| 0 ingest | `ingest.json` | materials, route, constraints, derived time budget |
| 1 report brief | `brief.json` | goal → checkable objectives, audience profile, background share, out-of-scope (taking decisions) |
| 2 narrative | `narrative.json` | question / contributions / results+anchors / limitations |
| 3 talk plan | `talk-plan.json` | one claim per page, narrative arc (not paper order), per-page pacing seconds, verbatim evidence + direct/derived/judgment strength, qa_pack, marked backups |
| 4 gate | `gate.json` | verbatim numbers, figure refs, quotes on cited pages, pacing vs budget, slide limit, Q&A citations, strength rules |
| 5 build | `deck.pptx` | master-preserving build/adapt, [Backup] pages after closing, figure crops from the PDF, old→new edit log |
| 6 export | `export-report.json` | PDF + PNG render checks, previews published next to the deck |
| 7 result | `result.json` | honest status, page_evidence map, pacing table, qa_pack, sources, uncertainty, changes |

## Layout

- [`submission/`](submission/) — the skill (SKILL.md + 4 scripts + 6
  references + example). This is what the platform installs.
- [`localtest/`](localtest/) — reproducible validation on synthetic
  fixtures: 3 routes (build / adapt / degraded) + a bad-plan gate test
  with 7 planted violation classes + a real-run trace recorder. See
  [`localtest/README.md`](localtest/README.md).

## Reproduce locally

```bash
python -I localtest/make_fixtures.py     # synthetic paper + template + draft deck
python -I localtest/record_trace.py      # full pipeline on 2 cases, writes trace JSONL
```

Dependencies: Python 3.8+, python-pptx, pymupdf, Pillow (reportlab only
for fixtures). PDF export uses soffice when present and degrades honestly
otherwise.

## License

MIT.
