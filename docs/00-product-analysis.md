# Indice Bleu — Product & Research Analysis

*Response to §13 of the product brief. Status: Phase 1 foundation, November 2026.*

This document answers the eight first-task questions. Companion documents:

| Topic | Document |
|---|---|
| Datasets, licensing, what each can and cannot support | [`data-sources.md`](data-sources.md) |
| Football definitions (progressive, ball state, minutes…) | [`methodology/definitions.md`](methodology/definitions.md) |
| Scoring methodology v0.1 | [`methodology/scoring-v0.1.md`](methodology/scoring-v0.1.md) |
| Evaluation tests + first results (Euro 2024) | [`methodology/evaluation.md`](methodology/evaluation.md) |
| Barcola case study plan + data audit | [`case-studies/barcola-plan.md`](case-studies/barcola-plan.md) |

---

## 1. The product vision, restated

Indice Bleu is an **explainable, context-aware player evaluation system**.
Its job is to answer *"how much does this player actually contribute, and
why?"* in a way that a scout, coach or informed supporter can audit.

It is built on three ideas:

1. **Not all actions are equal.** An action's value depends on where it
   happens, how difficult it is, what it leads to, and under what pressure.
2. **Output is not ability.** What a player produces is shaped by his role,
   team-mates, tactics, opponents and game state. Low output may mean low
   ability, *or* low opportunity. The system must keep these apart.
3. **Every claim is traceable.** Each number has a definition, a data source,
   a sample size, a reliability estimate and a methodology version.

The headline 0–100 score is the entry point, not the product. The product
is the explanation behind it.

### Core analytical questions

| # | Question | Brief section |
|---|---|---|
| Q1 | How much value does a player add with the ball, accounting for difficulty and consequence? | §2A, §3A–C |
| Q2 | What does he contribute that conventional stats do not credit (off-ball movement, drawing defenders)? | §2B, §3D |
| Q3 | How much of his output is explained by opportunity (how the team uses him) rather than ability? | §2C, §4 |
| Q4 | What does he cost defensively, relative to his role? | §3E |
| Q5 | How does he compare with *appropriate* peers, given minutes, role, league and opponents? | §2D, §3F |
| Q6 | How confident are we in each of the above? | §3 scoring principles |

Q1, Q4, Q5 and Q6 can be partly answered with event data. **Q2 and most of Q3
cannot**: they need tracking data (see §2 below). That split shapes the
whole roadmap.

---

## 2. What event data can support vs. what needs tracking or video

**Event data** logs on-ball actions (pass, carry, shot, duel…) with location,
outcome and a few qualifiers. **360 freeze-frames** (StatsBomb) add the
positions of visible players *at the moment of each event*. **Tracking
data** gives every player and the ball 10–25 times a second.

| Capability | Events only | + 360 frames | Tracking / video |
|---|---|---|---|
| Shots, xG, shot quality | ✅ | better (defender positions) | ✅ |
| Chance creation, xA, passes into box, through balls, cut-backs | ✅ | ✅ | ✅ |
| Progressive passes / carries, dribbles | ✅ | ✅ | ✅ |
| "Under pressure" flag on actions | ✅ (provider binary flag) | defenders nearby (count, distance) | full pressure model |
| Turnovers and their consequences | ✅ | ✅ | ✅ |
| Pressing volume, recoveries, tackles, interceptions | ✅ | ✅ | ✅ + pressing intensity |
| Possession-value models (xT, VAEP) | ✅ | ✅ | richer (EPV) |
| Dead-ball vs live-ball, restarts | ✅ | ✅ | ✅ |
| Contested vs controlled ball, possession changes | ⚠️ approximate (only logged touches) | ⚠️ | ✅ |
| Space available at reception | ❌ | ⚠️ partial (only visible players) | ✅ |
| Number of defenders eliminated by an action | ❌ | ⚠️ partial | ✅ |
| **Runs made but not found (underutilisation)** | ❌ | ❌ (no frames when nothing happens) | ✅ |
| **Defenders dragged away / space created for others** | ❌ | ❌ | ✅ |
| Off-ball positioning, defensive shape, recovery runs | ❌ | ⚠️ snapshot only | ✅ |
| Opponent defensive tendencies (e.g. aggressive vs positional fullback) | ⚠️ from opponent event profile | ⚠️ | ✅ |
| Decision quality (options available vs option chosen) | ❌ | ⚠️ partial | ✅ |

**Consequence for Indice Bleu:** the *Off-ball intelligence* category (§3D)
and the core of *Tactical utilisation* (§4) are **not measured** in the
current product. The code registers them as `status="not_measured"` metrics
so they appear as visible gaps with their data requirements. The score
reports **coverage** (e.g. "85% of the intended weight is measured") rather
than pretending the category exists.

What *can* be said about utilisation from events alone is limited to
**opportunity indicators** — e.g. progressive passes received per 90, the
player's share of team npxG while on the pitch, team possession share.
These describe how often the team finds the player. They cannot show
how often it *should have*.

---

## 3. Minimum viable product

The MVP is the smallest thing that is **honest, reproducible and useful**:

1. **Data foundation** (done): ingestion with provenance,
   canonical event table, robust minutes, ball-state classification, metric
   registry, data-coverage audit.
2. **Scoring v0.1** (done): position-aware, shrunk, percentile-based
   category scores and headline, with reliability and coverage. Plus the
   evaluation suite (split-half reliability, redundancy, weight
   sensitivity).
3. **Licensed league-season data for at least Ligue 1 and Bundesliga** (next; this
   decides whether the case studies can be answered at all, see §8).
4. **Read-only API + three pages**: player profile, two-player comparison,
   methodology page. Each number links to its definition, sample size and
   reliability.
5. **Case study 1 (Barcola)** published as a research note with the evidence
   behind it, including where the evidence is inconclusive.

Explicitly **out of MVP**: computer vision, tracking-derived features,
underutilisation claims, video clips, "best winger in the world" rankings.

---

## 4. Datasets and licensing (summary)

Full detail in [`data-sources.md`](data-sources.md). Key points:

* **StatsBomb Open Data** is the right starting point for building and
  testing the methodology. It is free for research, needs attribution, and
  comes with 360 frames for recent tournaments. **It cannot answer the three
  case-study questions:** the coverage audit (run with
  `indice-bleu coverage`) found:

  | Player | Open-data minutes | Context |
  |---|---|---|
  | Bradley Barcola | **~194** | 112 for France at Euro 2024, 82 for Lyon in two matches v PSG (2022/23). **None for PSG.** |
  | Michael Olise | **0** | Not in any released competition. No Bayern data. |
  | Rayan Cherki | **~108** | Three Lyon v PSG matches, 2021–23. Not in his current role or team. |

* The case-study questions are about **current club seasons** (PSG,
  Bayern, Cherki's current club). Answering them needs **licensed
  league-season event data** (Hudl StatsBomb, Stats Perform Opta, or Hudl
  Wyscout). Utilisation and off-ball questions also need **tracking**
  (e.g. SkillCorner broadcast tracking, or league tracking feeds).
* Scraping aggregate statistics sites is **not** an acceptable source: it
  usually breaches their terms, the definitions are opaque, and
  play-by-play provenance is lost.
* Match video and clips are owned by leagues and broadcasters. Clips can
  only be shown under licence.

---

## 5. Metrics and scoring methodology (summary)

Full detail in [`methodology/scoring-v0.1.md`](methodology/scoring-v0.1.md).

* **17 scored, event-derived metrics** in four measurable categories
  (Attacking, Creativity, Progression & security, Defending), plus
  diagnostic metrics that are shown but never scored (shot volume,
  finishing, set-piece xA, opportunity / context).
* **Per-player pipeline:** additive counts → pooled rate → empirical-Bayes
  shrinkage toward the role-peer mean → percentile within role peers
  (≥ 450 min) → weighted category scores → role-weighted headline over
  *measured* categories only.
* **Guards built into the code:**
  * no two scored metrics may share a *family* (e.g. npxG and shots), which
    prevents double counting;
  * defensive volumes are possession-adjusted;
  * turnovers are per action, not per 90, so ball-heavy players aren't
    penalised for volume;
  * every output row carries the methodology version and the config
    fingerprint.
* **Weights are hypotheses.** The weight-sensitivity test reports, for each
  player, the range of scores and ranks across 200 plausible alternative
  weightings.
* **Two separate views (planned):** an *individual performance* score versus
  a *team importance* view (share of team npxG/xA on the pitch, dependency).
  The context metric `team_xg_involvement` is the first piece.

The headline means: *"across what we can measure, this player's metrics
average the Nth percentile of his role peers in this dataset."* It is
relative, so an Indice Bleu of 70 from a 6-player tournament pool means much less than
70 from a 60-player league pool. The product must always show the pool size
next to the score.

---

## 6. Architecture, data pipeline and repository structure

```
             ┌──────────────┐   raw JSON + provenance.jsonl (sha256, url, ref, licence)
 providers ─▶│  ingest      │──────────────────────────────────────────────┐
             └──────────────┘                                              │
             ┌──────────────┐   canonical events (typed, provider-neutral) │ data/raw/
             │  events      │◀─────────────────────────────────────────────┘
             └──────┬───────┘
     ┌──────────────┼───────────────┬───────────────┐
     ▼              ▼               ▼               ▼
  minutes       positions       ball_state      (future) tracking features
     └──────────────┴───────┬───────┴───────────────┘
                            ▼
                     metrics (registry)  ──▶ player_match_counts.csv  (measured layer)
                            ▼
                     scoring (methodology/vX.json) ──▶ scores.csv, metric_percentiles.csv
                            ▼
                     evaluation (reliability, redundancy, sensitivity)
                            ▼
              manifest.json (inputs sha256, git sha, methodology fingerprint)
                            ▼
               [Phase 3] API (FastAPI, read-only) ──▶ web frontend
```

Principles:

* **Separate layers.** Ingestion knows nothing about football. Metrics know
  nothing about weights. Scoring knows nothing about providers. The UI only
  reads stored results.
* **Additive counts are the source of truth.** Rates are always recomputed
  from summed counts, never averaged, so any scope (season, last 10
  matches, versus top-6 opponents) is exact.
* **Reproducibility.** Methodology configs are versioned JSON files with a
  content fingerprint. A build manifest pins the inputs (SHA-256), the code
  (git SHA) and the methodology. Re-running an old manifest reproduces an
  old assessment exactly. Changing weights creates a new version; it never
  silently rewrites history.
* **Measured / derived / estimated / interpreted** are stored separately:
  provider fields → `events` table; deterministic definitions → derived
  flags and counts; model outputs (xG, future xT/VAEP) → labelled with the
  model and version; written interpretations → generated from `explain()`
  output, so each sentence cites a metric and percentile.

Repository layout:

```
src/indice_bleu/
  ingest.py          provider download + cache + provenance
  events.py          canonical event table + derived flags
  geometry.py        pitch zones and the progressive-action definition
  minutes.py         playing time from Starting XI / substitution / off / red-card events
  positions.py       provider positions -> role groups (peer groups)
  ball_state.py      restart / controlled / contested / stoppage + control changes
  metrics.py         metric registry and per-player-match counts
  scoring.py         shrinkage, percentiles, category + headline scores, explain()
  evaluation.py      split-half reliability, redundancy, weight sensitivity
  coverage.py        what data exists for a player
  pipeline.py        reproducible competition build + manifest
  cli.py             `indice-bleu coverage|build|profile|evaluate`
  methodology/v0.1.json
tests/               offline unit tests on synthetic events (no network)
docs/                product, data, methodology, case-study documents
data/                (git-ignored) raw cache and derived outputs
```

Planned additions: `api/` (FastAPI over derived outputs) and `web/`
(frontend), both Phase 3. Then `tracking/` (Phase 4), kept separate so
tracking-derived features can never leak into an event-only score.

---

## 7. Evaluation: how we know the score means something

Full detail and the first results are in
[`methodology/evaluation.md`](methodology/evaluation.md). The test suite is:

| Test | Question | Status |
|---|---|---|
| Definition unit tests | Do definitions behave on hand-built edge cases? | ✅ `tests/` (28 tests) |
| Data-integrity checks | Do minutes reconcile (≤ 11 players × match length)? | ✅ automatic in every build |
| Split-half reliability | Is a metric a stable trait or noise at this sample size? | ✅ implemented, run on Euro 2024 |
| Redundancy | Are two scored metrics measuring the same thing (double counting)? | ✅ implemented |
| Weight sensitivity | Do rankings survive plausible alternative weights? | ✅ implemented |
| Year-on-year stability | Does a player's score predict his next-season score better than raw G+A does? | needs multi-season licensed data |
| Predictive validity | Do team aggregates of player scores predict team goal difference? | needs league-season data |
| Context invariance | Do players who change clubs keep similar *rate* profiles once context-adjusted? | needs transfers in data |
| Face validity / expert review | Do analysts recognise the profiles? Every disagreement is logged and investigated. | process |
| Match-level audit | For a sample of matches, do event-derived conclusions match video review? | process |

A metric only gets weight in the score if it passes reliability and
redundancy checks at the intended sample size. **Euro 2024 already showed
two metrics that fail:** npxG per shot and dribble success rate are noise
over a tournament.

---

## 8. Incremental plan: Barcola first, then Olise and Cherki

Detail in [`case-studies/barcola-plan.md`](case-studies/barcola-plan.md).

**Step 0 — data decision (blocking).** Open data holds ~112 minutes of
Barcola as a winger and none for PSG. A credible case study needs at least
one full Ligue 1 season of event data covering *all* teams. That gives a
fair peer pool of left wingers. Champions League data and 360 / tracking
data are strongly preferred. This is a procurement/licensing decision for
the project owner.

**Step 1 — methodology rehearsal on open data (now).** Use Euro 2024 (and
Bundesliga 2023/24 for a league-season structure) to harden the
definitions, tune shrinkage and run the evaluation suite. Barcola's Euro 2024
minutes serve as a **pipeline smoke test only**. The tool correctly labels
them *very low reliability* and refuses to rank him among peers.

**Step 2 — Barcola event-data study (on licensed data).** Ligue 1 season(s):

1. Coverage & context: minutes, positions, team possession, opponents.
2. Category profile against Ligue 1 left wingers (≥ 900 min), plus a
   cross-league elite-winger pool once data allows.
3. Progression: carries, dribbles and pressured actions, split by zone and
   by opponent block height.
4. Threat: npxG, xA, and possession value (xT/VAEP) gained per action.
5. Relationships: passing combinations with team-mates (the left-side
   triangle: full-back, left CM, striker).
6. Defensive cost: pressures, recoveries, dribbled-past, turnovers leading
   to opponent shots.
7. Opportunity: progressive receptions, share of team entries via the left.
   These are *opportunity* indicators only.
8. Robustness: weight-sensitivity interval, split-half reliability, and
   by-match variance.
9. Written conclusion that states what is supported, what is contradicted,
   and what remains **untestable without tracking** (space creation, runs not
   found).

**Step 3 — tracking extension (if licensed).** Runs, space at reception,
defenders attracted, runs not found. Validate each feature on its own
before it touches the score.

**Step 4 — Olise.** Same pipeline on Bundesliga data. Additions: set-piece
creation (already separated as `xa_set_piece`) and opponent-strength splits.
His "best winger in the world" question requires a **cross-league pool** with
league-strength adjustment. That adjustment is an open methodological problem
and will be presented as such.

**Step 5 — Cherki.** Uses the **AM** peer group (different weights and
benchmarks). If he splits time between AM and wide roles, the profile is
reported per role rather than blended.
