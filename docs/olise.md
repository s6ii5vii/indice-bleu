# Case study: Michael Olise

**Question:** is Olise one of the best wingers in the top five leagues, once
corners and free kicks, Bayern's dominance and the opponents are allowed for?

**Answer: yes in the league, not yet shown in Europe.** He is 4th of 189 wingers in
2024/25 and stays in the top 10 % without set pieces and after adjusting for
Bayern. He was already an elite creator of shots at Crystal Palace. But in the Champions League he creates a
third less, a bigger drop than other forwards have.

The pass mark was fixed before the analysis (commit `2ac6428`): top 10 %, so 19th or
better, in tests 1 to 3. Tests 4 and 5 ask whether it is a lasting level. The
results of 1 and 3 were already known from the comparison.

| Test | Result | Verdict |
|---|---|---|
| 1. As scored | 4th of 189 | **Passed** |
| 2. Without set pieces | 5th | **Passed** |
| 3. Without Bayern's dominance | 11th | **Passed, but fragile** |
| 4a. Strong league opponents | output up 10 %; other forwards lose 15 % | **Passed** |
| 4b. Champions League | keeps 75 % of his output; other forwards keep 97 % | **Failed** |
| 5. Other seasons | top 12 % of forwards for creating shots, five seasons running | **Passed** |

"Best in the world" is not testable: it needs a league-strength adjustment
nobody has with free data.

## 1 to 3. The 2024/25 league season
Wingers with 900+ minutes in the top five leagues.

| | Value | Rank | Attacking | Creativity | Progression | Defending |
|---|---|---|---|---|---|---|
| Against 189 wingers | +0.22 | 4 | 91 | 100 | 93 | 96 |

* **It survives other choices.** 1st to 6th under other category weights (90 % of
  draws), 1st to 5th with any one metric dropped, and 1st when assists count the
  quality of the pass instead of the shot.
* **Set pieces matter little.** Only 17 of the 138 passes that led to his shots
  created were dead balls (12 %), despite 72 corners. Taking every winger's share
  out leaves him 5th, and so does counting dead balls as worth half as much again.
* **Bayern's help is the weak point.** 11th after adjusting for the team, but that
  moves a lot: 26th without npxG and 31st without the turnover rate.
* **He leads Bayern's attack, narrowly.** He had a hand in 36 % of their chances while
  on the pitch, just ahead of Sané (35 %) and Gnabry (34 %). Among all wingers that is only 28th.
* **Bayern with and without him:** cannot tell. "Without" is eight matches' worth.

## 4. Opponents
Output here is passes to a shot plus own shots that were not blocked, per 90,
over 2024/25 and 2025/26 (to February).

| | Weaker half of the league | Stronger half | Champions League |
|---|---|---|---|
| Olise | 5.4 | 5.9 | 4.3 |

* **In the league he does not fade.** Other forwards lose 15 % against the stronger
  half. His ratio is 1.10 (90 % interval 0.87 to 1.37).
* **In the Champions League he does.** He keeps 0.75 of his league rate (0.60 to
  0.92). It is his passing: 3.3 passes to a shot per 90 become 2.2, while
  his shots hold up better (2.4 to 2.1).
* **Being a top creator does not excuse it.** Someone at the very top should drop a
  little, but forwards in the top 10 % for creating keep 0.92 on those passes. He keeps 0.67.
* **Keep it in proportion.** It is 1,664 minutes, the second season was better
  (0.83 against 0.71), and what he creates there still beats 85 % of forwards.

## 5. Seasons
League only. Percentiles are against forwards with 900+ minutes in the top five leagues.

| | Palace 21/22 | Palace 22/23 | Palace 23/24 | Bayern 24/25 | Bayern 25/26 to Feb |
|---|---|---|---|---|---|
| Minutes | 1,152 | 2,762 | 1,277 | 2,346 | 1,613 |
| Passes to a shot per 90 | 1.9 (88th) | 2.3 (94th) | 2.5 (96th) | **3.5 (best of 298)** | **3.1 (2nd of 204)** |
| Shots not blocked per 90 | 1.2 (8th) | 0.9 (3rd) | 2.5 (84th) | 2.2 (78th) | 2.6 (87th) |
| Goals per 90, no penalties | 0.16 (17th) | 0.07 (4th) | 0.63 (93rd) | 0.46 (81st) | 0.56 (93rd) |

* **The creating is his, not Bayern's.** He was already in the top 6 % in his last two
  seasons at Palace, a mid-table side.
* **The goal threat is newer.** It arrived in his last Palace season, before the
  move, and has stayed for three.

## Next to Barcola
Too close to call: +0.22 against +0.24, and the score's usual error is 0.05. The
order even flips with the stricter assists (Olise 1st, Barcola 4th). Olise has the
longer record as a creator; [Barcola](barcola.md) gets more chances in the box.

## What would change the answer
* **A third Champions League season like his league ones** would clear the failed test.
* **Off-ball data.** Nothing here sees runs, space or pressing.

## Sources and checks
* **2024/25 totals:** FBref / Opta; tests 1 and 3 are in `indice-bleu pages`. Positions: Transfermarkt.
* **Set pieces:** each winger's xA times the live-ball share of his shot-creating passes.
  The totals do not say how much xA came from dead balls, so this is an estimate.
* **Seasons and opponents:** [Global Football Data Lake](https://huggingface.co/datasets/eatpizzanot/soccer-dataset)
  (API-Football, labelled CC BY 4.0), with the query in the [Barcola study](barcola.md#sources-and-checks)
  and player 43784. It agrees with FBref on his 12 goals, 15 assists and 90 passes to a shot.
  It leaves out blocked shots (58 against 86), equally in every competition.
* **Strong opponents:** the upper half of each league by goal difference that season.
