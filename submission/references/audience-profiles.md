# Audience profiles — how the listener changes the pages

The same paper yields different decks. Pick the profile from the case's
audience/occasion wording (组会→group meeting; 答辩→defense; 评审/基金/
review→review panel; 合作方/collaborators; 公众/outreach→public). When the
case names a mixed audience, blend and RECORD the blend in brief.json.
These defaults are starting points — override with case-specific evidence
(task text, stated concerns) and note the override.

## group meeting (组会)

- Who: advisor + peers in the same subfield.
- Prior: knows the field's basics AND your previous progress; does NOT know
  this paper's internals.
- They want: what changed since last time, what is blocked, what you need
  from them (decisions, compute, co-authors).
- Background share ≈ 0.10–0.15 (one context page at most); terminology:
  field jargon fine, define only the paper's OWN new terms.
- Evidence depth: methods detail and current numbers; negative results are
  first-class content here (unlike a defense).
- Arc: progress-since-last → what we tried (incl. what failed) → current
  blocker → decision needed → next steps. See narrative-templates.md.
- Q&A pressure: low-medium; likely questions: "why not try X?", "is the
  evaluation fair?", "what's the risk?" Prepare 3.
- Pacing note: discussion IS the goal — bias toward fewer, denser pages and
  a larger Q&A reserve (up to 30% of the slot).

## defense (答辩)

- Who: committee that has read (or skimmed) the work, judging novelty,
  rigour and boundaries.
- Prior: deep in adjacent areas; will probe claims at their weakest edge.
- They want: the novelty chain, the boundary of validity, evidence that the
  work is yours and sound.
- Background share ≈ 0.15–0.25 (you must still frame the problem for the
  non-specialist on the committee); terminology: define every term the
  committee's outside member would not know.
- Evidence depth: headline results on main pages, full tables on backup
  pages; the claim/evidence mapping must survive hostile reading.
- Arc: gap → novelty chain (one page per claim, each with its evidence) →
  validation → boundary/limitations → contributions recap. Never hide a
  limitation — pre-empt it on a main page.
- Q&A pressure: highest; likely questions: mechanism ("why does it work"),
  baselines ("why is X the right comparison"), data ("leakage? splits?"),
  generality ("does it hold outside the benchmark"), scope ("is this a
  thesis-scale contribution"). Prepare ≥5 with backups.
- Pacing: keep 20–25% reserve; committee interruptions eat time.

## review panel / grant review (评审)

- Who: cross-disciplinary experts scoring impact vs feasibility under time
  pressure.
- Prior: broad, shallow in your specifics; reading fast.
- They want: what will change if this succeeds, how strong the evidence
  today is, what the risks are.
- Background share ≈ 0.25–0.35; terminology: plain-language claims with the
  technical term in brackets, once.
- Evidence depth: conclusion strength MUST be calibrated — a pilot on 12
  samples reads "promising but preliminary" (strength: judgment), not
  "demonstrates" (strength: direct). This calibration is exactly what the
  rubric calls 结论强度与证据匹配.
- Arc: problem & stakes → specific aims → evidence to date (strengths
  labelled) → risks & mitigation → what the ask buys. Budget/feasibility
  pages if the case demands.
- Q&A pressure: medium-high; likely: "what's the biggest risk?", "what if
  aim 1 fails?", "why you?". Prepare 3–4.

## collaborators (合作方 / industry)

- Who: domain experts or engineers who will build on / use the output.
- They want: interface, assumptions, failure modes, integration cost.
- Background share ≈ 0.2; terminology: map paper terms to THEIR vocabulary
  (a table mapping terms is a good backup page).
- Evidence depth: operating characteristics (latency, accuracy under
  drift, failure cases) over benchmark headlines.
- Arc: what it does → when it works → when it fails → what we need from
  you → roadmap. Q&A: "how does it behave on OUR data?" — prepare the
  honest transfer answer.

## public / outreach

- Background share ≥ 0.5; no jargon on main pages (glossary backup);
  one number per page, big; narrative arc = story (person/problem/
  obstacle/turn/resolution). Evidence depth: one memorable figure.

## Applying a profile (Phase 1 checklist)

1. Write `prior_knowledge` and `concerns` from the CASE text first,
   profile defaults second.
2. Convert concerns → `likely_challenges` (they seed the qa_pack).
3. Set `background_share`, `terminology`, `evidence_depth` — these three
   numbers drive page selection: background pages ≈ share × content pages;
   each defined term costs ~5 s of pacing.
4. Record any override of these defaults in `brief.json.audience` with a
   one-line reason; reviewers audit this to see audience adaptation was
   deliberate, not templated.
