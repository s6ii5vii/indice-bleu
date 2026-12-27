# Indice Bleu score — methodology v0.1

Config: `src/indice_bleu/methodology/v0.1.json`. Code: `scoring.py`.
Every output carries `methodology = "<version>+<config fingerprint>"`.

## What the number means
> The Indice Bleu is the role-weighted average percentile, across the
> **measured** categories, of a player's shrunk per-90 / per-action rates
> relative to **players in the same role group in the same dataset** with
> at least 450 minutes.

It is an average of percentiles, not itself a percentile: 70 does not mean
"better than 70 % of peers". It is **relative to its peer pool**. It is never an absolute quality scale,
and scores from different pools are not comparable. Every displayed score
must come with: peer-pool size, minutes, reliability, coverage and
methodology version.

## Steps
1. **Counts.** Additive counts per player-match (`player_match_counts`),
   summed over the scope.
2. **Rate.** Numerator / denominator, where the denominator is minutes/90
   or an attempt count (shots, dribbles, pressured passes, on-ball
   actions).
3. **Shrinkage** (empirical-Bayes style):
   `shrunk = (num + prior × k) / (den + k)`. Here `prior` is the pooled
   peer-group rate and `k` the metric's prior strength: 270 minutes for
   per-90 metrics, 10 shots for npxG/shot, 8 attempts for dribble success,
   20 pressured passes, 150 actions for turnover rate. In effect a cameo is
   treated as "average until proven otherwise".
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
7. **Reliability** = minutes / (minutes + 900), labelled very low (<0.25),
   low (<0.5), moderate (<0.7) or good. This is a first proxy, to be
   replaced by per-metric split-half reliability at the player's sample
   size.

## Scored metrics (17)

| Category | Metric | Denominator |
|---|---|---|
| Attacking | Non-penalty xG | p90 |
| | npxG per shot (shot selection) | shots |
| | Receptions in the box | p90 |
| Creativity | xA (expected assists) | p90 |
| | Completed passes into the box | p90 |
| | Progressive passes | p90 |
| Progression & security | Progressive carries | p90 |
| | Carries into the box | p90 |
| | Successful dribbles | p90 |
| | Dribble success rate | attempts |
| | Pass completion under pressure | pressured passes |
| | Turnover rate ↓ | on-ball actions |
| Defending | Pressures (padj) | p90 |
| | Final-third pressures (padj) | p90 |
| | Ball recoveries (padj) | p90 |
| | Tackles won + interceptions (padj) | p90 |
| | Dribbled past ↓ | p90 |

Diagnostic (shown, never scored): shots/90, goals − npxG, shot assists,
open-play/set-piece xA, through balls, cut-backs, turnovers/90,
counter-pressures, progressive passes received, team pass share, share of
team npxG while on pitch.

Not measured (registered so the gap is visible): unreceived runs,
defender attraction, space at reception.

## Category weights (initial hypotheses)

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
as missing coverage. Goalkeepers are not scored in v0.1.

## Safeguards
* **Double counting:** metrics share a `family` when one contains the other
  (npxG ⊃ shot volume; xA ⊃ shot assists). Scoring refuses to run if two
  scored metrics share a family.
* **Volume bias:** defensive volumes are possession-adjusted, turnovers are
  per action, and success rates are shrunk toward the peer rate.
* **Small samples:** shrinkage, the peer-pool threshold and the reliability
  label.
* **Weights are opinions:** `evaluation.weight_sensitivity` reports
  score and rank intervals under 200 Dirichlet-perturbed weightings.

## Known weaknesses → v0.2 candidates
* Counting metrics give every pass into the box equal value. A
  **possession-value model** (xT or VAEP) would value actions by how much
  they change the probability of scoring and conceding. It would also
  replace several correlated counts, reducing double counting at its root.
* npxG/shot and dribble success fail split-half reliability over a
  tournament (see `evaluation.md`). Strengthen their shrinkage, or drop
  them from the score below a sample threshold.
* There is no opponent-strength or game-state adjustment yet.
* Wide midfielders in a 4-4-2 are grouped with wingers.
* A single 3-second resolution window in ball-state rules.
