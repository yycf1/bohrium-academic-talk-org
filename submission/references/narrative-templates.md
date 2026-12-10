# Narrative templates & pacing rules

Page order follows the ARGUMENT the audience needs, never the paper's
section order. Pick an arc by (audience, goal); adapt, then record the
choice and the deliberate deviations in brief.json.

## Arc library

### A. gap-driven arc (default for papers with a clear novelty claim)
opening: hook + problem stakes (1p) → gap/limitation of existing practice
(1p) → question of this talk (1 line, its own page if defense) →
approach in one picture (1p) → approach details (1–3p) → headline result
per claim (1p each, figure attached) → comparison/ablation (1p) →
boundary/limitations (1p) → take-aways (1p).

### B. progress arc (group meeting)
what changed since last time (1p) → experiments run + verdicts (1–2p) →
what failed and why (1p — first-class content) → current blocker (1p) →
decision needed from the room (1p) → next steps + timeline (1p).

### C. aims arc (review panel / proposal)
problem & stakes (1p) → specific aims, 1 page each (aim → method →
success criterion) → evidence to date with strength labels (1–2p) →
risks & mitigations (1p) → ask & what it buys (1p).

### D. validation arc (when the contribution IS the evaluation)
evaluation question (1p) → setup/protocol (1p) → result per dimension
(1p each) → threats to validity (1p) → verdict + strength (1p).

### E. story arc (public/outreach)
person/problem (1p) → obstacle (1p) → the turn/idea (1p) → resolution +
one number (1p) → what remains open (1p).

Transitions (起承转合): each page's notes state the sentence that gets you
IN from the previous page and OUT to the next. If you cannot write the OUT
sentence, the page is in the wrong place — move it or cut it.

## Pacing rules

- Budget: `talk_seconds = duration_min × 60 − qa_reserve`; qa_reserve =
  max(2 min, min(25% of slot, 7 min)); group meetings and defenses bias to
  the high end.
- Comfortable page: 45–90 s. A page you cannot fill for 30 s is a bullet,
  not a page; a page needing > 3 min is two pages.
- Title + closing are cheap (20–30 s each). Figures deserve their seconds:
  a two-panel result figure ≈ 60–90 s (say what to look at, then the
  takeaway, then the caveat).
- Checkpoint rule: cumulative pacing should hit ~50% of talk_seconds at
  the END of the approach section. If not, rebalance before building.
- Write pacing_seconds per page in the plan; the gate enforces the sum
  within 65–130% of talk_seconds (target 85–115%).

## One-claim compression recipe

For each candidate page:
1. Write the claim as a full sentence: "X does Y under Z because W".
2. Delete what the audience already believes → title = the rest,
   ≤ 10 words, verb included ("Calibrated fusion lifts NaturalQA EM from
   62.4 to 71.8" is a title; "Results" is not).
3. Each bullet = one fact that makes the title believable, phrased
   speakably; attach evidence {loc, page, quote, strength}.
4. Anything that merely supports support → notes; anything the audience
   may drag you into → backup page + qa_pack entry.
5. Label the claim's strength on the page when it is not direct:
   "reading:" / "preliminary:" / "expected:" prefixes keep conclusion
   strength matched to evidence.

## Choosing what gets a page (the taking rules)

Rank candidate content by (audience concern × evidence strength). A page
earns its slot when: (a) the profile says this audience asks about it, OR
(b) it carries a headline result, OR (c) removing it breaks the arc's
transition chain. Everything else: notes, backup, or out_of_scope. Record
the three biggest cuts in `brief.json.out_of_scope` — that list is the
audit trail of "organised, not compressed".
