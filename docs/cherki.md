# Case study: Rayan Cherki

**Question:** is Cherki one of the best attacking midfielders in the top five
leagues, and does it hold when the role, the opponents and the club change?

**Answer: yes, on every test.** He is 1st of 87 attacking midfielders in 2024/25, in a
leading group too close to separate. It holds without set pieces, as a winger, against
strong opponents and in Europe, and he still creates near that rate at
Manchester City. The evidence from City is thin so far: 1,080 league minutes.

The pass mark was fixed before the analysis (commit `d2611d1`): top 10 %, so 9th or
better of 87, in tests 1 to 3, and 19th or better among wingers in test 4. Tests 5
and 6 ask whether it is a lasting level. His rank as scored was already known.

| Test | Result | Verdict |
|---|---|---|
| 1. As scored | 1st of 87 | **Passed** |
| 2. Without set pieces | 2nd | **Passed** |
| 3. Defending counted double | 5th | **Passed** |
| 4. Judged as a winger | 6th of 190 | **Passed** |
| 5a. Strong league opponents | output down 7 %; peers lose 15 % | **Passed** |
| 5b. Europe | output up 34 %; peers level | **Passed, mostly Europa League** |
| 6. Other seasons, other club | top 18 % for creating shots, four seasons running | **Passed** |

## 1 to 4. The 2024/25 league season
Attacking midfielders with 900+ minutes in the top five leagues.

| | Value | Rank | Attacking | Creativity | Progression | Defending |
|---|---|---|---|---|---|---|
| Against 87 attacking midfielders | +0.17 | 1 | 90 | 99 | 97 | **27** |
| As a winger, against 190 | +0.16 | 6 | 76 | 100 | 88 | **34** |

* **It survives other choices.** 1st to 6th under other category weights (90 % of
  draws), 1st to 4th with any one metric dropped, and still 1st when assists count the
  quality of the pass instead of the shot.
* **Being first is not the finding.** Musiala, Cabella, Wirtz and Bruno Fernandes are
  within the score's usual error (0.05).
* **Lyon did not flatter him.** He stays 1st after adjusting for the team. He had a
  hand in 39 % of Lyon's chances while on the pitch, the most there and 3rd
  of the 87.
* **As a winger the lead is less safe.** Other weights move him between 3rd and 20th,
  because defending and chance getting count against him there.
* **Lyon with and without him:** cannot tell. "Without" is eleven matches' worth.

## 5. Opponents
Output is passes to a shot plus own shots that were not blocked, per 90, over 2024/25
and 2025/26 (to February). Peers are attacking midfielders and wingers.

| | Weaker half of the league | Stronger half | Europe |
|---|---|---|---|
| Cherki | 4.6 | 4.3 | 6.0 |

* **Strong opponents cost him little now.** He keeps 0.93, his peers 0.85, but the
  90 % interval is wide (0.66 to 1.24). In his two seasons before, he kept only 0.70, less than peers (0.84).
* **He raised his level in Europe.** 1.34 times his league rate (1.12 to 1.61).
* **But it was mostly the Europa League.** That is 919 of the 1,207 minutes, and the 22
  peers who played it also rose (1.15). In the Champions League he has 288 minutes, too
  few to judge.

## 6. Seasons and clubs
League only. Percentiles are against attacking midfielders and wingers with 900+
minutes in the top five leagues.

| | Lyon 22/23 | Lyon 23/24 | Lyon 24/25 | City 25/26 to Feb |
|---|---|---|---|---|
| Minutes | 1,876 | 1,717 | 2,054 | 1,080 |
| Passes to a shot per 90 | 3.3 (3rd of 268) | 2.2 (82nd) | **3.3 (3rd of 283)** | **2.8 (8th of 193)** |
| Assists per 90 | 0.29 (83rd) | 0.31 (87th) | 0.48 (3rd of 283) | 0.58 (2nd of 193) |
| Dribbles won per 90 | 3.8 (98th) | 4.3 (99th) | 2.1 (83rd) | 2.3 (89th) |
| Tackles + interceptions per 90 | 0.9 (6th) | 1.8 (49th) | 0.9 (6th) | **2.3 (67th)** |

* **The creating moved with him.** A new league, a new club and a stronger team, and
  he is still among the ten best.
* **He defends more at City.** From the bottom 6 % to above average, in a side that has
  most of the ball. But it is half a season, and this number swings: he was average in
  2023/24 too, before falling back.
* **He is not a fixed starter yet.** 12 starts in 20 league matches.

## The three together
Against 276 wingers and attacking midfielders in 2024/25:

| | Value | What is shown | What is not |
|---|---|---|---|
| [Barcola](barcola.md) | +0.24 | 2nd of the 276 for attacking; a goal threat two seasons running | that PSG depend on him |
| [Olise](olise.md) | +0.22 | 2nd for creativity; among the best at creating shots five seasons running | the same level in the Champions League |
| Cherki | +0.16 | 1st for creativity; creates in both roles, at Lyon and at City | defending over a full season; the Champions League |

Barcola and Olise are too close to call. Cherki trails narrowly on value, and is first
once team strength is taken out.

## What would change the answer
* **A full City season**, with the tackling kept up and more starts.
* **Champions League minutes.** 288 so far.
* **Off-ball data.** Nothing here sees pressing, runs or space.

## Sources and checks
* **2024/25 totals:** FBref / Opta; test 1 is in `indice-bleu pages`. Positions: Transfermarkt.
* **Set pieces:** estimated as in the [Olise study](olise.md#sources-and-checks). 21 of his 122
  shot-creating passes were dead balls (17 %).
* **Seasons and opponents:** [Global Football Data Lake](https://huggingface.co/datasets/eatpizzanot/soccer-dataset)
  (API-Football, labelled CC BY 4.0), with the query in the [Barcola study](barcola.md#sources-and-checks)
  and player 44566. It agrees with FBref on his 8 goals, 11 assists, 75 passes to a shot and
  48 dribbles won. Tackles here are not adjusted for possession.
