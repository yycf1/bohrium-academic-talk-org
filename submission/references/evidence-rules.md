# Evidence rules — kinds, strength ladder, quoting, figure decisions

## Evidence kinds

- `text` — a statement in the paper prose. Locate as page + section.
- `figure` — a figure in the paper. Locate as page + label; the quote is
  the caption or the sentence citing it.
- `table` — numbers in a table. The quote copies the row/column header
  plus the value, verbatim.
- `equation` — an equation; locate by its number, quote its verbal
  definition in the prose.

## Strength ladder (label EVERY bullet's evidence)

- `direct` — the exact number/claim sits in front of you in the source;
  a verbatim quote is REQUIRED (the gate enforces this). On-slide phrasing
  may compress but not alter: "62.4 → 71.8 EM" is a direct rendering of
  "improves exact match from 62.4 to 71.8".
- `derived` — computed ONLY from directly-quoted numbers by transparent
  arithmetic (a difference "+9.4 points" from 71.8−62.4; a ratio). The
  underlying quotes must exist in the plan (keep them in the bullet's
  evidence or the page's other bullets). Never derive from numbers you did
  not quote.
- `judgment` — interpretation, expectations, generalisation beyond the
  data ("should transfer to multilingual settings"). Allowed on slides
  ONLY with a visible qualifier ("we expect", "our reading:", "preliminary
  reading") and preferably in notes/closing/Q&A answers. A judgment bullet
  still needs evidence — the passage that motivates the reading.

Calibration examples: pilot on 12 samples + "this demonstrates robustness"
= violation (downgrade: "12-sample pilot suggests"). Table numbers + "the
table shows X beats Y on all three benchmarks" = direct. "The gain likely
comes from calibration because the uncalibrated ablation drops 23.5%"
= derived (if 23.5% is quoted) + judgment wording ("likely").

## Quoting rules

- `quote` = contiguous snippet from the cited PDF page, ≤ ~40 words,
  copied character-for-character (whitespace-insensitive at check time).
  Numbers inside keep their original form ("62.4", not "62.40" or "≈62").
- The cited `page` is the PDF page number (materials/page-NNN.txt), which
  may differ from the printed page label — use the PDF page.
- If the same fact appears on several pages, cite the one you actually
  read (usually first occurrence or the table page).
- Formulas extracted as garbled text: cite page + equation number, quote
  the surrounding prose sentence instead of the mangled symbols, and mark
  rendering as uncertain in result.json. Never re-typeset a formula from
  memory.

## Figure decisions (per figure)

```
Is the figure load-bearing for a page claim?
├─ no  → reference_only ("see Fig. 4 for details"), no image
└─ yes → are its numbers readable in a table of the paper?
         ├─ yes → prefer crop_from_pdf (truth) — redraw only when the
         │        template needs native styling AND redraw_data quotes
         │        every value verbatim
         └─ no  → crop_from_pdf
    crop fails / bitmap too low-res → reference_only + honest note,
    NEVER an invented or "improved" redrawing
```

- `crop_from_pdf`: the script finds the figure region (raster blocks →
  vector clusters → caption-anchored); check the crop note in
  build-report.json. Low-resolution crops (< ~150 dpi effective) get a
  note in uncertainty.
- Multi-panel figures: crop whole and let the notes say which panel to
  look at; splitting panels is the rare, explicitly-noted exception.
- Every placed figure must be cited in the page's text/bullets (gate:
  figure refs must exist in source; rubric: 图表与页内结论对应).

## Q&A answer evidence

Answers you plan to SAY still need anchors: each answer_point carries the
same {kind, loc, page, quote, strength}. If the honest answer is "the
paper does not test that", the answer_point says exactly that with
strength `judgment` and cites the scope/limitations passage — a boundary
answer is a good answer; an invented one is a disqualification.
