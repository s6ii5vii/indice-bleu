# Case Study 1 — Bradley Barcola

**Research question:** Is Bradley Barcola one of the most valuable left
wingers to his own team's attacking system?

This is a hypothesis to test. The study must be able to conclude *no*, or
*the data cannot tell*.

## 0. Data audit (done)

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

## 1. Sub-questions → evidence → data needed

| Sub-question | Evidence | Data |
|---|---|---|
| Ball progression & dribbling | progressive carries, carries into box, dribbles (volume + shrunk success), by zone and pressure | events |
| Attacking threat | npxG, box receptions, xA, possession value added (xT/VAEP, v0.2) | events |
| Relationship with team-mates | pass network on the left side; combinations ending in shots; who finds him and from where | events |
| Effect on defenders / space for others | defenders drawn, team-mate space when he makes a run | **tracking** |
| Does PSG use him optimally? | *Opportunity:* progressive receptions, share of left-side entries ending with him. *Underuse:* runs not found. | events (opportunity); **tracking** (underuse) |
| Defensive responsibility | pressures, final-third pressures, recoveries, dribbled-past; opponent attacks down his flank | events (+ tracking for positioning) |
| Comparison with similar left wingers | category profile v. Ligue 1 W pool (≥ 900 min); later a cross-league elite pool | events, multiple leagues |

## 2. Incremental plan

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

## 3. What would count as an answer
* "Most valuable to his team's attacking system" needs **both**:
  * high individual rates against Ligue 1 wingers (category percentiles ≥ 80,
    stable under the weight-sensitivity test), **and**
  * high team importance: share of PSG's npxG + xA while on the pitch,
    and team performance with versus without him (with-or-without-you
    analysis, used with caution because of confounding).
* If the rates are high but team importance is moderate, the honest answer
  is "an elite individual profile in a system that spreads threat", not "the
  most valuable".
