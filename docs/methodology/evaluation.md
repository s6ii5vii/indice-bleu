# Evaluating the score

Reproduce everything below with:

```bash
pip install -e .[dev]
indice-bleu build 55 282          # UEFA Euro 2024, StatsBomb Open Data (~170 MB download)
indice-bleu evaluate 55 282 --role W --draws 200
```

## Test catalogue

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

The last four need multi-season league data and are not yet runnable.

## First results — UEFA Euro 2024 (methodology 0.1.0)

51 matches, all teams covered. After the minutes fix, **0 data-quality
warnings**. Peer pools at ≥ 450 minutes: W 6, AM 3, ST 5, CM 1, DM 9, FB
11, CB 12. That is far too small for fine percentiles: the tournament is a
pipeline test bed, not a scouting pool.

### Data-integrity finding
Before the fix, the first build showed Portugal fielding the equivalent of
16 players against Slovenia. The cause: StatsBomb lineup position spells in
extra-time matches run backwards in time (`116:53` P4 → `64:39` P2) and
contain open-ended duplicates. Minutes now come from Starting XI /
Substitution / red-card events. All 102 team-matches reconcile, and the
largest equals exactly 11 × match length.

### Event-semantics findings
* **Failed recoveries.** 295 of 4,144 `Ball Recovery` events (7 %) carry
  `recovery_failure`. They are not credited as recoveries, and count as
  contested contact rather than control.
* **Events logged after the ball is dead.** After 1,301 of 1,570 passes out,
  goals and similar, the next event is an incomplete receipt or a
  goalkeeper event. Treating these as live play wrongly revived it. Only a
  restart or a controlled action now does so (25 cases remain, mostly
  recoveries after an injury clearance).

### Split-half reliability (104 players, ≥ 180 min in each half)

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

### Redundancy
The winger pool (n = 6) is too small, so the test pooled outfield roles
(n = 47). That inflates correlations through role differences: wingers
press high, dribble *and* turn the ball over more than centre-backs. Pairs
with ρ ≥ 0.8 included carries-into-box ↔ successful dribbles (0.91) and
turnover rate ↔ final-third pressures. **This must be re-run within roles on
league data** before any metric is merged or dropped.

The first version used turnovers per 90. It correlated with dribbling
volume, which penalised ball-dominant players for having the ball, so it
was replaced by **turnovers per on-ball action**.

### Weight sensitivity (wingers, 200 draws)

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

### Barcola smoke test
112 minutes at Euro 2024 → `reliability: very low`, `in_peer_pool: false`.
The profile leans toward carrying (progressive carries and carries into the
box at the top of the pool after shrinkage). Two caveats are printed
automatically: the minutes are below the threshold, and the pool has only 6
players. **This is not evidence about Barcola.** It shows the system
declining to over-claim.
