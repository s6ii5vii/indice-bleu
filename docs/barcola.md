# Case study: Bradley Barcola

**Question:** is Barcola one of the most valuable left wingers to his own
team's attack?

**Answer: he had an elite individual season in a team that spreads its
threat. "Most valuable to his team" is not shown.** In 2024/25 he was among the
best five wingers of 189, however the score is built. But he was third at PSG
for share of the chances, and the data cannot tell whether PSG are better with him.

The pass mark was set before looking: he needed high individual rates (80+ in
every category, stable under other weights) **and** high importance to PSG.

| Test | Result | Verdict |
|---|---|---|
| Individual rates | 88 to 99 in all four categories; 1st of 189 | **Passed** |
| Share of PSG's chances | 37 %: 3rd of 89 left wingers, or 29th with stricter assists | **Depends on the definition** |
| PSG with and without him | +0.18 goals per match, anywhere from −0.69 to +1.02 | **Cannot tell** |
| Runs, space made for others | not in free data | **Cannot tell** |

## 1. Individual rates: passed
League season 2024/25, wingers with 900+ minutes in the top five leagues.

| | Value | Rank | Attacking | Creativity | Progression | Defending |
|---|---|---|---|---|---|---|
| Against 189 wingers | +0.24 | 1 | 99 | 97 | 94 | 88 |
| Against 43 in Ligue 1 | +0.24 | 1 | 99 | 97 | 97 | 87 |

* **It survives other choices.** Other category weights put him 1st to 5th (90 % of draws).
  Dropping any one metric leaves him 1st to 3rd. Counting assists by the quality
  of the pass instead of the shot puts him 4th.
* **Being first is not the finding, being in the leading group is.** Doué, Doku,
  Olise and Yamal are within the score's usual error (0.05).
* **PSG help.** With their dominance taken out he is 5th, or 15th with the
  stricter assists. The truth lies in between
  ([why](methodology.md#league-season-comparison-202425)).

## 2. Importance to PSG: mixed
**Share of the chances.** npxG + xA, as a share of PSG's xG while the player was
on the pitch:

| PSG, 900+ minutes | Share | With stricter assists |
|---|---|---|
| Dembélé | 46 % | 44 % |
| Ramos | 42 % | 40 % |
| **Barcola** | **37 %** | **30 %** |
| Doué | 26 % | 22 % |

Among the 89 left wingers 37 % ranks 3rd, behind Raphinha and Lookman. That
rests on the usual xA, which credits a pass with the full xG of the shot it led
to: 10.1 for Barcola. Opta's stricter version, which rates only the pass, gives
him 5.9 and he falls to 29th. On actual goals and assists he is 20th.

**PSG look for him.** He received 15.4 progressive passes per 90, second of 189
wingers. He is not short of service; whether his other runs are missed is unknown.

**With and without him.** PSG's xG difference per 90 was +1.83 with him and
+1.36 without, but "without" is only ten matches' worth. Over 123 Ligue 1 and
Champions League matches (August 2023 to February 2026), allowing for opponent,
venue, competition and season, a full match from him goes with:

| Per match | Estimate | 90 % interval |
|---|---|---|
| PSG goals | +0.18 | −0.49 to +0.91 |
| Goal difference | +0.18 | −0.69 to +1.02 |
| PSG shots | −0.1 | −2.6 to +2.2 |

These are too wide to say anything. For Dembélé the same method finds about 3
more PSG shots per match (+1.0 to +4.9), so it can find a large effect.

## 3. What lasts: chances yes, dribbling fell
Ligue 1 only. Percentiles are against forwards with 900+ minutes in the top five leagues.

| | 2022/23 | 2023/24 | 2024/25 | 2025/26 to Feb |
|---|---|---|---|---|
| Minutes | 1,446 | 1,646 | 2,192 | 1,054 |
| Shots not blocked per 90 | 1.2 (13th) | 1.3 (15th) | **2.8 (91st)** | **3.1 (96th)** |
| Passes to a shot per 90 | 1.5 (76th) | 1.8 (83rd) | 2.1 (92nd) | 2.0 (91st) |
| Dribbles completed | 51 % (69th) | 50 % (69th) | **27 % (6th)** | 42 % (49th) |

* **He became a goal threat in 2024/25 and stayed one.** Two seasons in a row is
  the best evidence here. It came the summer Mbappé left, so a new role
  may explain part of it. The data cannot separate the two.
* **The dribbling slump was mostly a Ligue 1 thing.** He completed 46 % in the
  same season's Champions League (29 of 63). Of 341 year-to-year changes (60+ dribbles
  in both seasons), none fell further, and more than half of it has come back.
* **Europe is quieter.** 2.3 such shots per 90 in the 2024/25 Champions League and 1.5
  in 2025/26 (583 minutes), below his league rate both times.

## What would change the answer
* **Off-ball data for PSG.** Runs and space made for others are the strongest
  case for a player like him, and no free source has them.
* **More matches without him.** At this rate it takes many seasons to narrow
  the with-and-without interval to a useful size.

## Sources and checks
* **2024/25 totals:** FBref / Opta. The numbers in section 1 and the 37 % are in
  `indice-bleu pages`; positions are from Transfermarkt.
* **Seasons and matches:** [Global Football Data Lake](https://huggingface.co/datasets/eatpizzanot/soccer-dataset)
  (API-Football, labelled CC BY 4.0). It agrees with FBref on his 14 goals and 34
  dribbles won and on PSG's 92-35 season. Its player shots leave out blocked ones
  (67 against 74), equally in every competition. Its xG is a rough formula (61
  against 89 for PSG), so it is not used. Its season table comes from:

```sql
SELECT CASE WHEN month(f.date_utc) >= 7 THEN year(f.date_utc) ELSE year(f.date_utc) - 1 END AS season,
       l.name AS competition, sum(s.games_minutes) AS minutes, sum(s.shots_total) AS shots,
       sum(s.passes_key) AS key_passes, sum(s.dribbles_success) AS won, sum(s.dribbles_attempts) AS dribbles
FROM 'fixture_players_stats_flat.parquet' s
JOIN 'fixtures.parquet' f ON f.id = s.fixture_id
JOIN 'leagues.parquet' l ON l.id = f.league_id
WHERE s.player_id = 59443 AND s.games_minutes > 0
GROUP BY ALL ORDER BY season, minutes DESC
```

* **StatsBomb events** hold only about 194 of his minutes, none for PSG, too few to use.
