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
5. **Player pages** (done): `indice-bleu pages` writes rankings, profiles,
   two-player comparisons and a methodology page as one HTML file. An API and
   a server would add upkeep without showing anything more.
6. **Case study 1 (Barcola)** (done): [the result](barcola.md), including where
   the evidence is inconclusive.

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
               pages (one self-contained HTML file)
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

Planned addition: `tracking/` (Phase 4), kept separate so tracking-derived
features can never leak into an event-only score.

## Case study 1: Bradley Barcola (done)

[An elite individual season in a team that spreads its threat](barcola.md). His
off-ball value stays untestable with free data: the only open tracking data on
France is World Cup 2022, and he was not in that squad.

## Case study 2: Michael Olise (done)

[One of the best wingers in the league, not yet shown in Europe](olise.md).

## Case study 3: Rayan Cherki

**Question:** is Cherki one of the best attacking midfielders in the top five
leagues, and does it hold when the role, the opponents and the club change?

**Pass mark, set before the analysis.** One of the best = top 10 % of the 87
attacking midfielders of 2024/25 (9th or better) on value, in every one of these:

1. **As scored**, under other category weights and with any one metric dropped.
2. **Without set pieces**, taken out for every player.
3. **With defending counted double**, since it is his weak side.
4. **In the other role:** top 10 % (19th or better) when judged as a winger.

Two more tests decide whether it is a lasting level or one good season. Peers
are attacking midfielders and wingers; output is passes to a shot plus shots.

5. **Opponents:** his output falls no more than his peers' against the stronger
   half of the league and in European competition.
6. **Seasons and clubs:** top quarter for creating shots at Lyon before 2024/25,
   and again at Manchester City in 2025/26.

Known beforehand from the comparison: 1st as scored, 1st team-adjusted, 27 out
of 100 for defending, and 17 % of his shot-creating passes were dead balls.
Tests 2 to 6 were not.
