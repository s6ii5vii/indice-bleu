# Methodology v0.2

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

Config: `src/indice_bleu/methodology/v0.2.json`. Code: `scoring.py`. v0.1
(unchanged) and the experimental [v0.3](#v03-weights-learned-from-results-experimental)
stay available through `--methodology` or `Methodology.load("v0.1")`.
Every output carries `methodology = "<version>+<config fingerprint>"`.

### What the number means
> The Indice Bleu is the role-weighted average percentile, across the
> **measured** categories, of a player's shrunk per-90 / per-action rates
> relative to **players in the same role group in the same dataset** with
> at least 450 minutes.

It is an average of percentiles, not itself a percentile: 70 does not mean
"better than 70 % of peers". It is **relative to its peer pool**. It is never an absolute quality scale,
and scores from different pools are not comparable. Every displayed score
must come with: peer-pool size, minutes, reliability, coverage and
methodology version.

### Steps
1. **Counts.** Additive counts per player-match (`player_match_counts`),
   summed over the scope.
2. **Rate.** Numerator / denominator, where the denominator is minutes/90
   or an attempt count (shots, dribbles, pressured passes, on-ball
   actions).
3. **Shrinkage** (empirical-Bayes style):
   `shrunk = (num + prior × k) / (den + k)`. Here `prior` is the pooled
   peer-group rate and `k` the metric's prior strength, estimated from its
   split-half reliability on Ligue 1 2015/16: from 210 minutes (pressures) to
   1,000 (xA). A cameo is treated as "average until proven otherwise", and
   more so for noisy metrics.
4. **Percentile** of the shrunk value within the role peer pool (mid-rank).
   Lower-is-better metrics (turnover rate, dribbled past) are inverted.
   Players below the minutes threshold are placed *against* the pool but are
   not part of it.
5. **Category score** = mean of its metrics' percentiles. Metric weights
   default to 1 and can be overridden in the config.
6. **Headline** = weighted mean of the category scores, using the
   role's category weights, renormalised over categories that have at least
   one measured metric. **Coverage** is the share of intended weight
   actually measured: 0.85 for wingers, because off-ball (0.15) cannot be
   measured from events.
7. **Reliability** = minutes / (minutes + 460), labelled very low (<0.25),
   low (<0.5), moderate (<0.7) or good. 460 is
   where the headline's own split-half reliability reaches 0.5.

### Scored metrics (13)

| Category | Metric | Denominator |
|---|---|---|
| Attacking | Non-penalty xG | p90 |
| | Receptions in the box | p90 |
| Creativity | xA (expected assists) | p90 |
| | Value added by passing | p90 |
| Progression & security | Value added by carrying | p90 |
| | Successful dribbles | p90 |
| | Pass completion under pressure | pressured passes |
| | Turnover rate ↓ | on-ball actions |
| Defending | Pressures (padj) | p90 |
| | Final-third pressures (padj) | p90 |
| | Ball recoveries (padj) | p90 |
| | Tackles won + interceptions (padj) | p90 |
| | Dribbled past ↓ | p90 |

Diagnostic (shown, never scored): progressive passes and carries, passes and
carries into the box, dribble success rate, npxG per shot, shots/90, goals − npxG, shot assists,
open-play/set-piece xA, through balls, cut-backs, turnovers/90,
counter-pressures, progressive passes received, team pass share, share of
team npxG while on pitch.

Not measured (registered so the gap is visible): unreceived runs,
defender attraction, space at reception.

### Category weights (initial hypotheses)

| Role | Attacking | Creativity | Progression | Defending | Off-ball* |
|---|---|---|---|---|---|
| W | .25 | .25 | .25 | .10 | .15 |
| AM | .20 | .30 | .25 | .10 | .15 |
| ST | .40 | .15 | .10 | .10 | .25 |
| CM | .10 | .25 | .30 | .25 | .10 |
| DM | .05 | .15 | .30 | .40 | .10 |
| FB | .05 | .25 | .25 | .35 | .10 |
| CB | .05 | .10 | .25 | .50 | .10 |

\* Not measured from event data; excluded from the headline and reported
as missing coverage. Goalkeepers are not scored.

### Safeguards
* **Double counting:** metrics share a `family` when one contains the other
  (npxG ⊃ shot volume; xA ⊃ shot assists). Scoring refuses to run if two
  scored metrics share a family.
* **Volume bias:** defensive volumes are possession-adjusted, turnovers are
  per action, and success rates are shrunk toward the peer rate.
* **Small samples:** shrinkage, the peer-pool threshold and the reliability
  label.
* **Weights are opinions:** `evaluation.weight_sensitivity` reports
  score and rank intervals under 200 Dirichlet-perturbed weightings.

### Known weaknesses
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
| Score | 81 | 91 | 80 |
| Rank range under other weights (5–95 %) | 4–11 | 1–1 | 4–20 |
| Team-adjusted score (rank) | 62 (51) | 72 (8) | 74 (2) |

* **Team adjustment** regresses each metric on the team's pass share and
  ranks the residuals. Good players gather at dominant clubs, so it
  over-corrects: for such players the truth lies between the two scores.
* **Checked:** Barcola is third in all five team-strength variants tried
  (pass share, team npxG, with and without the player's own part). Cherki
  leads Olise in three and trails in two, so treat them as level. Peer minutes
  of 600 or 1,500 and own-league pools leave the plain picture unchanged.
* **Definition matters for Barcola:** his xA is 0.42 per 90 when it counts the
  quality of the shots he set up (used here), but 0.24 from Opta's
  pass-based model.
* **Dribble success is not scored.** Barcola's 25 % ranks among the lowest in the pool,
  but in Ligue 1 2015/16 the rate barely repeated from one half of the
  season to the other.
* **The method matters for Barcola.** Under the experimental v0.3 all three are
  level at the top (Olise 100, Barcola 99, Cherki 98), as it rewards the size of
  his chance getting and gives progression little weight.
* **Not covered:** pressing, pressured passing and off-ball work (coverage
  75 %), league strength, and set pieces (Olise and Cherki take many corners,
  which lifts their creativity).

## Evaluation

Reproduce everything below with:

```bash
pip install -e .[dev]
indice-bleu build 7 27            # Ligue 1 2015/16, StatsBomb Open Data (377 matches)
indice-bleu evaluate 7 27 --role W --draws 200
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

### Results — methodology 0.2.0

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
| Indice Bleu v0.2 (default) | 0.37 | 0.36 | 0.47 | **0.50** |
| Indice Bleu v0.3 (experimental) | 0.44* | 0.42* | 0.50 | 0.46 |
| npxG + xA per 90 alone | 0.39 | **0.46** | **0.52** | 0.45 |
| The team's own npxG difference | 0.40 | 0.41 | 0.46 | 0.48 |

\* v0.3 learned its weights from these matches, so these two are flattering.
Learned on one of the two leagues and tested on the other, it gets 0.43 and 0.42.

* **v0.2 does not predict better than v0.1.** The small gain on Ligue 1 did not
  carry over. What v0.2 offers is a cleaner score: 13 metrics instead of 17,
  none of them noise in Ligue 1, equally repeatable (0.82 in both leagues).
* **Plain npxG + xA predicts results better than the score** in the Premier
  League (90 % interval of the gap to v0.1: +0.02 to +0.15). The score describes *how*
  players contribute; it is not the best measure of *how much*.

#### v0.3: weights learned from results (experimental)
v0.3 changes two things. It keeps the size of a difference instead of a
percentile (first by a mile and first by an inch no longer count the same), and
it learns one set of category weights for all roles from match results
(`evaluation.learn_category_weights`). Built on Ligue 1 and the Premier League
only, then locked and tested once on La Liga and Serie A 2015/16 (760 matches).

| 760 unseen matches | v0.2 | v0.3 | npxG + xA | v0.3 minus v0.2 (90 % interval) |
|---|---|---|---|---|
| npxG difference | 0.48 | 0.49 | 0.50 | +0.01 (−0.01 to +0.03) |
| Goal difference | 0.40 | 0.42 | 0.41 | +0.02 (0.00 to +0.04) |

* **Not enough to become the default.** It is better in La Liga and worse in
  Serie A, both beyond chance, and level overall. It is also less repeatable
  (headline reliability 0.65–0.77, against 0.75–0.82).
* **It matches plain npxG + xA** overall, but so does v0.2 within error.
* **Why it does not carry over: the right weights differ by league.** Fitted
  separately, defending gets 3 % of the weight in La Liga and 38 % in Serie A,
  progression 0 % in Ligue 1 and 30 % in Serie A. A single season cannot pin
  down weights that hold everywhere.
* Weights learned this way also absorb team strength, since good players
  gather in good teams.

La Liga and Serie A are now used up too. The complete seasons left in this
format are the Indian Super League 2021/22 (115 matches) and women's leagues
(up to 131): too small and too different to settle weights for the top five leagues.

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
