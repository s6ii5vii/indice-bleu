# Methodology v0.4

[Definitions](#definitions) · [Scoring](#scoring) · [Evaluation](#evaluation)

## Definitions

All definitions are implemented in code and unit-tested on hand-built
edge cases (`tests/`). Coordinates are StatsBomb's 120 × 80 pitch, with
every event normalised so the acting team attacks toward x = 120.

### Zones (`geometry.py`)
* **Penalty area:** x ≥ 102 and 18 ≤ y ≤ 62.
* **Final third:** x ≥ 80.

### Progressive action (`geometry.is_progressive`)
An open-play pass (completed) or carry is progressive if **both** hold:
* it ends at most **75 %** of its starting distance from the goal centre
  (120, 40), **and**
* it moves the ball at least **5 yards** toward the opponent's goal line.

Set-piece passes are excluded. The 5-yard minimum stops tiny touches near
goal from qualifying. Both thresholds are hypotheses to revisit, e.g. by
checking which threshold best separates actions by their subsequent
possession value.

### Passes and chance creation (`events.py`)
* **Completed pass:** StatsBomb pass with no outcome.
* **Set-piece pass:** corner, free kick, throw-in, goal kick, kick-off.
* **xA:** xG of the non-penalty shot that a pass directly assisted
  (`assisted_shot_id`). It measures the chance quality created, independent
  of the finish.
* **Set-piece vs open-play xA:** split by the possession's play pattern
  (from corner / free kick / throw-in).

### Possession value (`value.py`)
The pitch is split into 16 × 12 zones, mirrored left to right. A zone is worth
the average chance quality (non-penalty xG) a possession goes on to create
after the ball is played from there in open play. A completed open-play pass or
a carry is worth value at the end minus value at the start, so moving
backwards costs. Failed passes and lost balls get no value here; losses with
the ball are covered by turnover rate.

The grid was fitted on Ligue 1 2015/16. On Euro 2024, which it never saw, zones
it values more did lead to better chances, from the lowest tenth of actions to
the highest, but possessions there created 21 % more than predicted. Use it to
compare actions, not as an exact probability.

### Playing time (`minutes.py`)
* On/off times come from **Starting XI, Substitution, Player Off /
  Player On and red-card events**. A player who leaves without being replaced
  stops accruing minutes until he returns.
  Lineup position spells are used only to label the position played.
* Real period lengths come from `Half End` events, so stoppage time counts.
* Penalty shoot-outs never count as playing time.
* **Integrity check:** each team-match must total ≤ 11 × match length.

### Role groups (`positions.py`)
GK, CB, FB (incl. wing-backs), DM, CM, AM, W (wingers *and* wide
midfielders), ST. A player's primary role in a scope is the group with the
most minutes. Grouping wide midfielders with wingers is a known
simplification.

### Ball state and control (`ball_state.py`)
Each event is classified as one of:

| Class | Examples |
|---|---|
| `restart` | corner, free kick, throw-in, goal kick, kick-off, penalty, dropped ball |
| `controlled` | open-play pass, carry, dribble, completed receipt, successful ball recovery, keeper collection |
| `contested` | duel, 50/50, block, clearance, interception, miscontrol, dispossession, failed receipt, failed recovery, parry |
| `stoppage` | foul without advantage, injury stoppage, end of period |
| `off_ball` | pressure, substitution, tactical shift |

Passes that go out and shots that go dead (goal, off target, wayward, saved
off target) also end live play. Play stays **dead** until the next restart, or
until a controlled action shows that a restart was not logged. Contested
events logged after the ball is dead never revive play.

A contested sequence is **resolved** to the team that next performs a
controlled action, but only within **3 seconds** and with no stoppage in
between. Otherwise its state is **unknown**. The system prefers *unknown*
to a forced attribution. `control_changes()` lists each change of
established control and whether it went through contested contact.

**Limitation:** event data only sees logged touches. Unlogged deflections
and loose-ball phases are invisible; tracking data is required to validate
these rules.

### Possession adjustment (`metrics.py`)
Defensive volumes are multiplied by 0.5 / (opponent pass share in the
match), clipped to [0.5, 2]. Pass share is a proxy for possession.
Defenders in teams that dominate the ball get fewer chances to defend, and
the adjustment compensates for that.

## Scoring

Config: `src/indice_bleu/methodology/v0.4.json`. Code: `scoring.py`. v0.1 to
v0.3 stay available, unchanged, through `--methodology` or
`Methodology.load("v0.2")`. Every output carries
`methodology = "<version>+<config fingerprint>"`.

### What the number means
> The Indice Bleu is the percentage of **players in the same role in the same
> dataset**, with at least 450 minutes, whose measured **value** is lower.

**Value** (`+0.20`) is the npxG difference per 90 minutes that comes with a
player like this instead of an average one in his role. Percentiles bunch near
100, so compare top players on value. Both are **relative to the peer pool**,
never an absolute quality scale, and scores from different pools are not
comparable. Every displayed score must come with: peer-pool size, minutes,
reliability, coverage and methodology version.

### Steps
1. **Counts.** Additive counts per player-match (`player_match_counts`),
   summed over the scope.
2. **Rate.** Numerator / denominator, where the denominator is minutes/90
   or an attempt count (pressured passes, on-ball actions).
3. **Shrinkage** (empirical-Bayes style):
   `shrunk = (num + prior × k) / (den + k)`. Here `prior` is the pooled
   peer-group rate and `k` the metric's prior strength, estimated from its
   split-half reliability on Ligue 1 2015/16: from 230 minutes (carrying) to
   1,000 (xA). A cameo is treated as "average until proven otherwise", and
   more so for noisy metrics.
4. **Size.** Distance from the average role peer, divided by the metric's
   spread among all outfield players. First by a mile counts more than first by
   an inch, and what sets a role apart follows from the data: centre-backs
   barely differ in npxG, so npxG barely moves their value.
5. **Category** = mean size of its metrics. **Value** = sum of the measured
   categories, equally weighted (0.0256 npxG per unit, fitted on 1,517 matches).
   **Scores** are percentiles of value and categories in the role peer pool.
6. **Coverage** is the share of the intended weight actually measured: at most
   0.85, because off-ball (a reserved 0.15) cannot be measured from events.
7. **Reliability** = minutes / (minutes + 460), labelled very low (<0.25),
   low (<0.5), moderate (<0.7) or good.

### Scored metrics (9)

| Category | Metric | Denominator |
|---|---|---|
| Attacking | Non-penalty xG | p90 |
| | Receptions in the box | p90 |
| Creativity | xA (expected assists) | p90 |
| | Value added by passing | p90 |
| Progression & security | Value added by carrying | p90 |
| | Pass completion under pressure | pressured passes |
| | Turnover rate ↓ | on-ball actions |
| Defending | Ball recoveries (padj) | p90 |
| | Tackles won + interceptions (padj) | p90 |

No longer scored, still shown on the player pages: successful dribbles, pressures
and times dribbled past. They describe a style, but added nothing to predicting results
once the nine above were in.

Other diagnostics: progressive passes and carries, passes and
carries into the box, dribble success rate, npxG per shot, shots/90, goals − npxG, shot assists,
open-play/set-piece xA, through balls, cut-backs, turnovers/90,
counter-pressures, progressive passes received, team pass share, share of
team npxG while on pitch.

Not measured (registered so the gap is visible): unreceived runs,
defender attraction, space at reception.

### Comparing two players
The player pages call a gap **too close to call** below one standard error,
**narrow** up to two and **clear** beyond that. The error is
`spread of values in the pool × √(2 × (1 − 0.78))`, where 0.78 is the headline's
average reliability over nine league seasons: about 0.05 for wingers.

### Safeguards
* **Double counting:** metrics share a `family` when one contains the other
  (npxG ⊃ shot volume; xA ⊃ shot assists). Scoring refuses to run if two
  scored metrics share a family.
* **Volume bias:** defensive volumes are possession-adjusted, turnovers are
  per action, and success rates are shrunk toward the peer rate.
* **Small samples:** shrinkage, the peer-pool threshold and the reliability
  label.
* **Weights are a choice:** `evaluation.weight_sensitivity` reports
  score and rank intervals under 200 Dirichlet-perturbed weightings.

### Known weaknesses
* **Value absorbs team strength.** Good players gather in good teams, and the
  score is tuned to predict results. Use the team-adjusted rank across clubs.
* Possession value depends on location only. It ignores pressure, how many
  defenders an action beat, and how hard it was.
* There is no opponent-strength or game-state adjustment.
* Wide midfielders in a 4-4-2 are grouped with wingers.
* A single 3-second resolution window in ball-state rules.

## League-season comparison (2024/25)
`indice-bleu compare Barcola Olise Cherki` runs the scoring on season totals
(`league.py`). Totals carry no locations, so progressive passes and carries
stand in for possession value. All players in the named players' roles with
900+ minutes form one pool, here 276 wingers and attacking midfielders.

| | Barcola | Olise | Cherki |
|---|---|---|---|
| Value (npxG difference per 90) | +0.24 | +0.22 | +0.16 |
| Score | 100 | 99 | 98 |
| Rank range under other weights (5–95 %) | 1–5 | 1–6 | 3–28 |
| Team-adjusted rank | 6 | 15 | 1 |

* **All three are among the best of the 276.** Barcola and Olise are level:
  dropping any single metric keeps them within 0.06 of each other, and without
  carries or tackles, or with dribbles added back, Olise is ahead. Cherki is a little behind on value.
* **Team adjustment** regresses each metric on the team's pass share and
  scores the residuals. Good players gather at dominant clubs, so it
  over-corrects: for such players the truth lies between the two ranks. It
  favours Cherki, whose Lyon side dominated less than PSG or Bayern.
* **The method matters for Barcola.** v0.2 had him third (81, against 91 and
  80): it capped his chance getting at "99th percentile" however far ahead he
  was, and scored the dribbles he completes less often. v0.4 predicts better,
  but this verdict has moved once and could again.
* **Checked:** peer minutes of 600 or 1,500 leave the picture unchanged.
* **Definition matters for Barcola:** his xA is 0.42 per 90 when it counts the
  quality of the shots he set up (used here), but 0.24 from Opta's
  pass-based model.
* **Not covered:** pressing, pressured passing and off-ball work (coverage
  78 %) and league strength.
* **Set pieces matter little:** 12 % of the passes behind Olise's shots created and
  17 % of Cherki's were dead balls ([Olise study](olise.md)).

## Evaluation

Reproduce everything below with:

```bash
pip install -e .[dev]
indice-bleu build 7 27            # Ligue 1 2015/16, StatsBomb Open Data (377 matches)
indice-bleu evaluate 7 27 --role W --draws 200
indice-bleu build wyscout France  # Ligue 1 2017/18, also England, Germany, Italy, Spain
indice-bleu evaluate wyscout France
```

### Test catalogue

| Test | What it guards against | Pass criterion (proposed) |
|---|---|---|
| Unit tests on definitions | wrong football logic | all pass (`pytest`) |
| Minutes integrity | provider timing errors inflating per-90 rates | every team-match ≤ 11 × match length |
| Split-half reliability (odd vs even matches, within roles, Spearman-Brown) | rewarding noise | scored metrics ≥ 0.6 at the intended sample size |
| Redundancy (Spearman ρ within role pool, n ≥ 20) | double counting | no scored pair with ρ ≥ 0.8 inside a role |
| Weight sensitivity (Dirichlet, concentration 20) | conclusions that depend on our weighting opinion | a claim such as "top 3 in role" must hold across the 5–95 % rank interval |
| Year-on-year stability | a score that is a season-specific artefact | higher than for raw goals + assists |
| Predictive validity | a score unrelated to winning | team-aggregated scores predict next-period goal difference |
| Context invariance (transfers) | a score that only measures the team | individual-rate profile correlation across a transfer > baseline |
| Expert review / match audit | plausible-looking nonsense | logged disagreements investigated; event conclusions checked against video samples |

Year-on-year stability, transfers and expert review are not done yet. A metric
only keeps its weight in the score if it passes the reliability and redundancy
checks at the intended sample size.

### Results — methodology 0.4.0
Built on four 2015/16 leagues (StatsBomb, 1,517 matches), always judging an
idea on a league its weights were not learned from. Then locked (commit
`96b69a6`) and tested once on five **unseen leagues, 2017/18** (Wyscout, 1,826
matches). Rule set in advance: it becomes the default only if the whole 90 %
interval of its gain over v0.2 is above zero.

**How well do ratings from half the matches predict the npxG difference in
the other half?** (correlation)

| 2017/18, unseen | Ligue 1 | Premier League | Bundesliga | Serie A | La Liga | Mean |
|---|---|---|---|---|---|---|
| v0.2 | 0.39 | 0.41 | 0.39 | 0.44 | 0.32 | 0.389 |
| v0.3 | 0.43 | 0.42 | 0.40 | 0.45 | 0.38 | 0.416 |
| **v0.4** | **0.44** | **0.43** | 0.41 | 0.47 | 0.35 | 0.420 |
| npxG + xA per 90 alone | **0.44** | 0.40 | **0.42** | **0.49** | **0.39** | **0.427** |

| v0.4 minus | npxG difference (90 % interval) | Goal difference (90 % interval) |
|---|---|---|
| v0.2 | **+0.030 (+0.017 to +0.043)** | **+0.031 (+0.018 to +0.044)** |
| v0.3 | +0.004 (−0.008 to +0.016) | +0.012 (0.000 to +0.023) |
| npxG + xA alone | −0.007 (−0.027 to +0.014) | +0.004 (−0.016 to +0.025) |

* **Passed:** better than v0.2 in all five leagues.
* **Level with plain npxG + xA**, where v0.2 trailed it. The score now explains
  *how* a player contributes without predicting worse than the simple number.
* **Repeats at least as well as v0.2:** headline reliability 0.72–0.84 against
  0.65–0.80 here, and about the same in 2015/16 (0.76–0.84 against 0.75–0.82).
* **Corrected once.** These numbers were redone, with the score unchanged, after a
  fix to player positions. Four of 1,664 regulars had been given a namesake's
  position, and 48 had none. The gain over v0.2 was +0.033 before the fix.
* **What helped:** keeping the size of differences, and scoring fewer metrics.
  Learned weights did not: each league wants different ones, and equal weights
  did as well or better in leagues left out.
* **Overlap:** npxG and box receptions exceed ρ 0.8 in 2 of 28 role-and-league
  groups of 2015/16 (CM in England, FB in Italy), so both stay.

The Wyscout data has no pressures, pressured passes or carries, and its xG is
our own small model (`wyscout.py`), so this tests 7 of the 9 metrics. All
nine leagues are now used up.

### Earlier results — methodology 0.2.0

v0.2 was designed on **Ligue 1 2015/16** (377 matches, 343 players with 900+
minutes) and then checked, unchanged, on the **Premier League 2015/16** (380
matches, 332 players). Both have 0 data-quality warnings.

#### Split-half reliability (Ligue 1: 306 outfield players, ≥ 450 min in each half)
v0.1 pooled all roles, which credits a metric for telling centre-backs from
wingers. Reliability is now measured within roles, a stricter test.

| Metric | Reliability | Decision |
|---|---|---|
| Pressures (padj) | 0.91 | keep |
| **Value added by carrying** | 0.90 | **new** |
| Turnover rate | 0.84 | keep |
| Final-third pressures (padj) | 0.83 | keep |
| Successful dribbles | 0.81 | keep |
| **Value added by passing** | 0.79 | **new** |
| Ball recoveries (padj) | 0.78 | keep |
| Box receptions | 0.77 | keep |
| npxG | 0.75 | keep |
| Tackles + interceptions (padj) | 0.75 | keep |
| Dribbled past | 0.70 | keep |
| Pressured pass completion | 0.68 | keep |
| xA | 0.67 | keep |
| Progressive carries | 0.90 | replaced: ρ 0.83 with carry value |
| Progressive passes | 0.86 | replaced: ρ 0.85 with pass value (DM) |
| Carries into box | 0.82 | replaced: ρ 0.80 with carry value |
| Passes into box | 0.73 | replaced: ρ 0.80 with pass value |
| npxG per shot | 0.28 | **dropped: noise** |
| Dribble success rate | 0.03 | **dropped: noise** |

**Premier League check (297 players):** the dropped metrics are noise there
too (dribble success 0.09, npxG per shot 0.36), and possession value repeats
well (carrying 0.88, passing 0.83). npxG falls to 0.53, below the 0.6 bar.

Charging players for failed passes was tried and rejected: among attackers
reliability fell to 0.47, and it punishes those asked to take risks.

#### Redundancy
No scored pair reaches ρ 0.8 inside any role with 20+ players. The closest are
the two pressure metrics (0.78, ST and CM) and pass value with xA (0.78, FB).
In the Premier League two pairs do: the pressure metrics for ST (0.83, n = 38)
and npxG with box receptions for CM (0.86, n = 23).
v0.3 drops final-third pressures and keeps both of the second pair.

#### Predictive validity
Players were scored on half of the matches, and line-up averages used to
predict the npxG difference of the other half (both directions). Players
unseen in the first half count as average. Correlations, from
`evaluation.predictive_validity`:

| Predictor | Ligue 1 | Premier League | La Liga | Serie A |
|---|---|---|---|---|
| Indice Bleu v0.1 | 0.35 | 0.36 | 0.47 | **0.50** |
| Indice Bleu v0.2 | 0.37 | 0.36 | 0.47 | **0.50** |
| Indice Bleu v0.3 | 0.44* | 0.42* | 0.50 | 0.46 |
| npxG + xA per 90 alone | 0.39 | **0.46** | **0.52** | 0.45 |
| The team's own npxG difference | 0.40 | 0.41 | 0.46 | 0.48 |

\* v0.3 learned its weights from these matches, so these two are flattering.
Learned on one of the two leagues and tested on the other, it gets 0.43 and 0.42.

* **v0.2 does not predict better than v0.1**, but it is cleaner: 13 metrics
  instead of 17, none of them noise in Ligue 1.

#### v0.3: weights learned from results
v0.3 introduced sizes and learned one set of category weights from match
results (`evaluation.learn_category_weights`), on Ligue 1 and the Premier League
only. On unseen La Liga and Serie A 2015/16 (760 matches) it was level with v0.2:
0.49 against 0.48 (interval of the gain −0.01 to +0.03), so it did not become the
default. The reason led to v0.4: fitted separately, defending gets 3 % of the
weight in La Liga and 38 % in Serie A, so one season cannot pin the weights down.

### Pipeline checks — UEFA Euro 2024

51 matches, all teams covered. After the minutes fix, **0 data-quality
warnings**. Peer pools at ≥ 450 minutes: W 6, AM 3, ST 5, CM 1, DM 9, FB
11, CB 12. That is far too small for fine percentiles: the tournament is a
pipeline test bed, not a scouting pool.

#### Data-integrity finding
Before the fix, the first build showed Portugal fielding the equivalent of
16 players against Slovenia. The cause: StatsBomb lineup position spells in
extra-time matches run backwards in time (`116:53` P4 → `64:39` P2) and
contain open-ended duplicates. Minutes now come from Starting XI /
Substitution / red-card events. All 102 team-matches reconcile, and the
largest equals exactly 11 × match length.

#### Event-semantics findings
* **Failed recoveries.** 295 of 4,144 `Ball Recovery` events (7 %) carry
  `recovery_failure`. They are not credited as recoveries, and count as
  contested contact rather than control.
* **Events logged after the ball is dead.** After 1,301 of 1,570 passes out,
  goals and similar, the next event is an incomplete receipt or a
  goalkeeper event. Treating these as live play wrongly revived it. Only a
  restart or a controlled action now does so (25 cases remain, mostly
  recoveries after an injury clearance).
