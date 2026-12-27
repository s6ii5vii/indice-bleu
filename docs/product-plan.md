# Product plan

What Indice Bleu is, what the data allows, and what gets built in which order.
See also [data sources](data-sources.md) and [methodology](methodology.md).

## Vision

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

| # | Question |
|---|---|
| Q1 | How much value does a player add with the ball, accounting for difficulty and consequence? |
| Q2 | What does he contribute that conventional stats do not credit (off-ball movement, drawing defenders)? |
| Q3 | How much of his output is explained by opportunity (how the team uses him) rather than ability? |
| Q4 | What does he cost defensively, relative to his role? |
| Q5 | How does he compare with *appropriate* peers, given minutes, role, league and opponents? |
| Q6 | How confident are we in each of the above? |

Q1, Q4, Q5 and Q6 can be partly answered with event data. **Q2 and most of Q3
cannot**: they need tracking data (see below). That split shapes the
whole roadmap.

## What event data can support vs. what needs tracking or video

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

**Consequence for Indice Bleu:** the *Off-ball intelligence* category
and the core of *Tactical utilisation* are **not measured** in the
current product. The code registers them as `status="not_measured"` metrics
so they appear as visible gaps with their data requirements. The score
reports **coverage** (e.g. "85% of the intended weight is measured") rather
than pretending the category exists.

What *can* be said about utilisation from events alone is limited to
**opportunity indicators** — e.g. progressive passes received per 90, the
player's share of team npxG while on the pitch, team possession share.
These describe how often the team finds the player. They cannot show
how often it *should have*.

## Minimum viable product

The MVP is the smallest thing that is **honest, reproducible and useful**:

1. **Data foundation** (done): ingestion with provenance,
   canonical event table, robust minutes, ball-state classification, metric
   registry, data-coverage audit.
2. **Scoring v0.1** (done): position-aware, shrunk, percentile-based
   category scores and headline, with reliability and coverage. Plus the
   evaluation suite (split-half reliability, redundancy, weight
   sensitivity).
3. **Licensed league-season data for at least Ligue 1 and Bundesliga** (next; this
   decides whether the case studies can be answered at all).
4. **Read-only API + three pages**: player profile, two-player comparison,
   methodology page. Each number links to its definition, sample size and
   reliability.
5. **Case study 1 (Barcola)** published as a research note with the evidence
   behind it, including where the evidence is inconclusive.

Explicitly **out of MVP**: computer vision, tracking-derived features,
underutilisation claims, video clips, "best winger in the world" rankings.

**Two separate views (planned):** an *individual performance* score and a
*team importance* view (share of team npxG/xA on the pitch, dependency). The
context metric `team_xg_involvement` is the first piece.

## Architecture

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

Each module's job is listed in `src/indice_bleu/__init__.py`.

Planned additions: `api/` (FastAPI over derived outputs) and `web/`
(frontend), both Phase 3. Then `tracking/` (Phase 4), kept separate so
tracking-derived features can never leak into an event-only score.

## Case study 1: Bradley Barcola

**Research question:** Is Bradley Barcola one of the most valuable left
wingers to his own team's attacking system?

This is a hypothesis to test. The study must be able to conclude *no*, or
*the data cannot tell*.

### Data audit (done)

`indice-bleu coverage Barcola` against StatsBomb Open Data:

| Competition | Match | Minutes | Role |
|---|---|---|---|
| Euro 2024 | France v Poland | 62 | LW |
| Euro 2024 | Portugal v France (ET) | 15 | LW |
| Euro 2024 | Spain v France | 34 | CF → LW → LM |
| Ligue 1 22/23 | PSG v Lyon (for Lyon) | 75 | LCF/RCF |
| Ligue 1 22/23 | Lyon v PSG (for Lyon) | 8 | LM |
| **Total** | | **~194** | none for PSG |

**Conclusion:** the question cannot be answered with open data. It needs
Ligue 1 (and ideally Champions League) event data for PSG's seasons
since 2023/24, **covering every team**, so that he can be compared with all
Ligue 1 left wingers.

### Sub-questions → evidence → data needed

| Sub-question | Evidence | Data |
|---|---|---|
| Ball progression & dribbling | progressive carries, carries into box, dribbles (volume + shrunk success), by zone and pressure | events |
| Attacking threat | npxG, box receptions, xA, possession value added (xT/VAEP, v0.2) | events |
| Relationship with team-mates | pass network on the left side; combinations ending in shots; who finds him and from where | events |
| Effect on defenders / space for others | defenders drawn, team-mate space when he makes a run | **tracking** |
| Does PSG use him optimally? | *Opportunity:* progressive receptions, share of left-side entries ending with him. *Underuse:* runs not found. | events (opportunity); **tracking** (underuse) |
| Defensive responsibility | pressures, final-third pressures, recoveries, dribbled-past; opponent attacks down his flank | events (+ tracking for positioning) |
| Comparison with similar left wingers | category profile v. Ligue 1 W pool (≥ 900 min); later a cross-league elite pool | events, multiple leagues |

### Incremental plan

1. **Ingest** licensed Ligue 1 seasons through a provider adapter, mapped
   onto the canonical event table. Run the minutes integrity checks.
2. **Coverage report:** minutes by role and side, starts, opponents, and
   team possession.
3. **Baseline profile:** `indice-bleu profile` against Ligue 1 wingers,
   with reliability, coverage and the weight-sensitivity interval.
4. **Context splits:** by opponent block (opponent pass share as a proxy),
   game state, home/away, and with/without key team-mates.
5. **Relationships:** a left-side passing network, and xA/npxG generated in
   combinations.
6. **Opportunity panel:** how often he is found progressively, compared
   with peers in high-possession teams. This is labelled *opportunity*,
   never *underuse*.
7. **Match evidence:** 5–10 selected sequences per finding (event plots;
   clips only if licensed).
8. **Write-up:** supported / contradicted / untestable. Peer-review it
   internally before publishing.
9. **If tracking is licensed:** add runs, space at reception and defender
   attraction. Validate each feature on its own first.

### What would count as an answer
* "Most valuable to his team's attacking system" needs **both**:
  * high individual rates against Ligue 1 wingers (category percentiles ≥ 80,
    stable under the weight-sensitivity test), **and**
  * high team importance: share of PSG's npxG + xA while on the pitch,
    and team performance with versus without him (with-or-without-you
    analysis, used with caution because of confounding).
* If the rates are high but team importance is moderate, the honest answer
  is "an elite individual profile in a system that spreads threat", not "the
  most valuable".

## Later case studies: Olise and Cherki

**Olise.** Same pipeline on Bundesliga data. Additions: set-piece
creation (already separated as `xa_set_piece`) and opponent-strength splits.
His "best winger in the world" question requires a **cross-league pool** with
league-strength adjustment. That adjustment is an open methodological problem
and will be presented as such.

**Cherki.** Uses the **AM** peer group (different weights and
benchmarks). If he splits time between AM and wide roles, the profile is
reported per role rather than blended.
