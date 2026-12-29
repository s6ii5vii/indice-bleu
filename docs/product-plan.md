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
3. **League-season comparison from free totals** (done): `indice-bleu compare`.
4. **Scoring v0.2** (done): possession value in, noisy metrics out. Designed on
   Ligue 1 2015/16 and checked on the Premier League, where it is as stable as
   v0.1 but predicts no better.
   **v0.3** (done): weights learned from match results. On unseen
   La Liga and Serie A it was level with v0.2.
   **v0.4** (done, default): nine metrics, equal weights, size of differences
   kept. Beat v0.2 in five unseen 2017/18 leagues and matches plain npxG + xA
   ([results](methodology.md#results--methodology-040)).
5. **Read-only API + three pages**: player profile, two-player comparison,
   methodology page. Each number links to its definition, sample size and
   reliability.
6. **Case study 1 (Barcola)** published as a research note with the evidence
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

### Event-data audit (done)

`indice-bleu coverage Barcola` against StatsBomb Open Data:

| Competition | Match | Minutes | Role |
|---|---|---|---|
| Euro 2024 | France v Poland | 62 | LW |
| Euro 2024 | Portugal v France (ET) | 15 | LW |
| Euro 2024 | Spain v France | 34 | CF → LW → LM |
| Ligue 1 22/23 | PSG v Lyon (for Lyon) | 75 | LCF/RCF |
| Ligue 1 22/23 | Lyon v PSG (for Lyon) | 8 | LM |
| **Total** | | **~194** | none for PSG |

**Conclusion:** open event data cannot answer the question. Free 2024/25
season totals answer the individual half of it
([results](methodology.md#league-season-comparison-202425)): elite chance
getting, middling progression for his role, and a profile that benefits from
PSG's dominance (as Olise's does from Bayern's, and more than Cherki's from Lyon's).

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

1. **Baseline profile** (done): 2024/25 totals against top-five-league peers,
   with weight sensitivity and team adjustment.
2. **Trend:** several seasons, to see which traits last (his 2024/25 dribble
   success was well below his earlier seasons).
3. **Off-ball:** build run and space metrics on open tracking data, then
   apply them to France at World Cup 2022. Barcola was not in that squad, so
   his own off-ball value stays untestable with free data.
4. **Write-up:** supported / contradicted / untestable.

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

**Olise.** First profile done from season totals. Open: separating set-piece
creation, which the totals do not split, and opponent-strength splits.
His "best winger in the world" question requires a **cross-league pool** with
league-strength adjustment. That adjustment is an open methodological problem
and will be presented as such.

**Cherki.** Uses the **AM** peer group (different weights and
benchmarks). If he splits time between AM and wide roles, the profile is
reported per role rather than blended.
