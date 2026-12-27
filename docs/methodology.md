# Methodology v0.1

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

Config: `src/indice_bleu/methodology/v0.1.json`. Code: `scoring.py`.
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

### Scored metrics (17)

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
as missing coverage. Goalkeepers are not scored in v0.1.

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

### Known weaknesses → v0.2 candidates
* Counting metrics give every pass into the box equal value. A
  **possession-value model** (xT or VAEP) would value actions by how much
  they change the probability of scoring and conceding. It would also
  replace several correlated counts, reducing double counting at its root.
* npxG/shot and dribble success fail split-half reliability over a
  tournament (see [Evaluation](#evaluation)). Strengthen their shrinkage, or drop
  them from the score below a sample threshold.
* There is no opponent-strength or game-state adjustment yet.
* Wide midfielders in a 4-4-2 are grouped with wingers.
* A single 3-second resolution window in ball-state rules.

## League-season comparison (2024/25)
`indice-bleu compare Barcola Olise Cherki` runs the same scoring on season
totals (`league.py`). All players in the named players' roles with 900+
minutes form one pool, here 276 wingers and attacking midfielders.

| | Barcola | Olise | Cherki |
|---|---|---|---|
| Score | 79 | 87 | 79 |
| Rank range under other weights (5–95 %) | 2–17 | 1–2 | 3–19 |
| Team-adjusted score (rank) | 61 (46) | 69 (12) | 73 (2) |

* **Team adjustment** regresses each metric on the team's pass share and
  ranks the residuals. Good players gather at dominant clubs, so it
  over-corrects: for such players the truth lies between the two scores.
* **Checked:** Barcola is third in all five team-strength variants tried
  (pass share, team npxG, with and without the player's own part). Cherki
  leads Olise in four and trails narrowly in one. Peer minutes of 600 or
  1,500 and own-league pools leave the plain picture unchanged.
* **Definition matters for Barcola:** his xA is 0.42 per 90 when it counts the
  quality of the shots he set up (used here), but 0.24 from Opta's
  pass-based model.
* **Not covered:** pressing, pressured passing and off-ball work (coverage
  77 %), league strength, and set pieces (Olise and Cherki take many corners,
  which lifts their creativity).

## Evaluation

Reproduce everything below with:

```bash
pip install -e .[dev]
indice-bleu build 55 282          # UEFA Euro 2024, StatsBomb Open Data (~170 MB download)
indice-bleu evaluate 55 282 --role W --draws 200
```

### Test catalogue

| Test | What it guards against | Pass criterion (proposed) |
|---|---|---|
| Unit tests on definitions | wrong football logic | all pass (`pytest`) |
| Minutes integrity | provider timing errors inflating per-90 rates | every team-match ≤ 11 × match length |
| Split-half reliability (odd vs even matches, Spearman-Brown) | rewarding noise | scored metrics ≥ 0.6 at the intended sample size |
| Redundancy (Spearman ρ within role pool, n ≥ 20) | double counting | no scored pair with ρ ≥ 0.8 inside a role |
| Weight sensitivity (Dirichlet, concentration 20) | conclusions that depend on our weighting opinion | a claim such as "top 3 in role" must hold across the 5–95 % rank interval |
| Year-on-year stability | a score that is a season-specific artefact | higher than for raw goals + assists |
| Predictive validity | a score unrelated to winning | team-aggregated scores predict next-period goal difference |
| Context invariance (transfers) | a score that only measures the team | individual-rate profile correlation across a transfer > baseline |
| Expert review / match audit | plausible-looking nonsense | logged disagreements investigated; event conclusions checked against video samples |

The last four need multi-season league data and are not yet runnable. A metric
only keeps its weight in the score if it passes the reliability and redundancy
checks at the intended sample size.

### First results — UEFA Euro 2024 (methodology 0.1.0)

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

#### Split-half reliability (104 players, ≥ 180 min in each half)

| Metric | Reliability | Verdict |
|---|---|---|
| Pressures (padj) | 0.94 | stable trait |
| Final-third pressures (padj) | 0.91 | stable |
| Turnover rate | 0.90 | stable |
| Carries into box | 0.86 | stable |
| Progressive carries | 0.85 | stable |
| Box receptions | 0.82 | stable |
| Successful dribbles | 0.81 | stable |
| npxG | 0.77 | acceptable |
| xA | 0.70 | acceptable |
| Passes into box | 0.70 | acceptable |
| Progressive passes | 0.69 | acceptable |
| Tackles + interceptions (padj) | 0.69 | acceptable |
| Pressured pass completion | 0.59 | borderline |
| Ball recoveries (padj) | 0.44 | weak |
| Dribbled past | 0.43 | weak |
| Dribble success rate | 0.19 | **noise at this sample** |
| npxG per shot | −0.22 | **noise at this sample** |
| *Goals − npxG (diagnostic)* | *0.34* | *confirms finishing is not scored* |

**Action for v0.2:** stronger shrinkage, or a minimum sample, for dribble
success and npxG/shot. Revisit recoveries and dribbled-past on league data.

#### Redundancy
The winger pool (n = 6) is too small, so the test pooled outfield roles
(n = 47). That inflates correlations through role differences: wingers
press high, dribble *and* turn the ball over more than centre-backs. Pairs
with ρ ≥ 0.8 included carries-into-box ↔ successful dribbles (0.91) and
turnover rate ↔ final-third pressures. **This must be re-run within roles on
league data** before any metric is merged or dropped.

The first version used turnovers per 90. It correlated with dribbling
volume, which penalised ball-dominant players for having the ball, so it
was replaced by **turnovers per on-ball action**.

#### Weight sensitivity (wingers, 200 draws)

| Player | Score | 5–95 % score | 5–95 % rank |
|---|---|---|---|
| Lamine Yamal | 71.8 | 67.5–77.1 | 1–1 |
| Nico Williams | 64.8 | 62.4–67.5 | 2–2 |
| Cody Gakpo | 54.0 | 50.9–57.3 | 3–3 |
| Bukayo Saka | 44.1 | 37.1–50.1 | 4–5 |
| Barış Alper Yılmaz | 36.8 | 32.5–41.6 | 4–5 |
| Phil Foden | 28.6 | 23.9–32.4 | 6–6 |

At the top, the ordering does not depend on the weights. Ranks 4–5 do, so
the product must not claim an order between those two. The ordering is
face-valid for the tournament: Yamal and Williams were the standout
wide players. Foden's low score may reflect his role in England's system as much as his
ability. That is exactly the output-versus-opportunity question that event
data cannot settle on its own.

#### Barcola smoke test
112 minutes at Euro 2024 → `reliability: very low`, `in_peer_pool: false`.
The profile leans toward carrying (progressive carries and carries into the
box at the top of the pool after shrinkage). Two caveats are printed
automatically: the minutes are below the threshold, and the pool has only 6
players. **This is not evidence about Barcola.** It shows the system
declining to over-claim.
