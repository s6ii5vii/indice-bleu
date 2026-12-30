# Data sources, licensing and limitations

> Licence summaries here are orientation, not legal advice. Read each
> provider's current terms before using data, and before any commercial use.

## Currently used

### StatsBomb Open Data (Hudl StatsBomb)
* **What:** event data (≈3,500 events/match), lineups, and 360 freeze-frames
  for selected competitions. Repo: `github.com/statsbomb/open-data`.
* **Terms:** free for research / genuine interest. Anything published must
  name StatsBomb as the source and use their logo. Commercial use needs a
  separate agreement. Indice Bleu records a licence note on every
  downloaded file (`data/raw/.../provenance.jsonl`).
* **Good for:** building and validating definitions and the scoring
  pipeline. Tournaments (Euro 2020/2024, World Cup 2022, Copa América 2024)
  are **complete competitions**, so every team is covered.
* **Limitations found so far:**
  * **Team-centred club releases.** Ligue 1 2021/22 and 2022/23 contain only
    PSG matches; Bundesliga 2023/24 only Leverkusen's. Peer pools built from
    them are biased: the focal team's players have 30+ matches, everyone
    else 1–2. They must not be used for league-wide peer comparison.
  * **Tournament samples are small.** At Euro 2024 only 6 wingers and 3
    attacking midfielders reach 450 minutes. Percentiles from such pools are
    coarse.
  * **Lineup spells are unreliable for timing.** In extra-time matches some
    spells run backwards or duplicate. Indice Bleu derives minutes from
    Starting XI / Substitution / Player Off / red-card events instead, and checks every
    team-match reconciles to ≤ 11 players.
  * **Case-study coverage is negligible** (audit, `indice-bleu coverage`):

    | Player | Matches with minutes | Minutes | Roles |
    |---|---|---|---|
    | Barcola | Euro 2024 (3), Ligue 1 22/23 for Lyon v PSG (2) | ~194 | LW, LM, CF |
    | Olise | – | 0 | – |
    | Cherki | Ligue 1 21/22–22/23 for Lyon v PSG (3) | ~108 | CAM, RM, RW |

### League-season totals 2024/25 (`league.py`)
* **What:** FBref's Opta season totals for every player in the top five
  leagues, from a [community copy on Kaggle](https://www.kaggle.com/datasets/hubertsidorowicz/football-players-stats-2024-2025).
  2024/25 is the last season with the advanced columns: FBref lost them in
  January 2026. Exact positions come from
  [transfermarkt-datasets](https://github.com/dcaribou/transfermarkt-datasets) (CC0).
* **Terms:** the uploader's licence label does not override FBref's and
  Opta's rights. Use it privately, never commit or republish the files, and
  do not build a public product on it.
* **Limits:** totals only, so no locations, game states or opponents, and no
  pressures. 73 of 1,576 players with 900+ minutes have no safe position
  match and are left out of peer pools.

## Other free sources

| Source | What it adds | Access | Notes |
|---|---|---|---|
| StatsBomb 2015/16 La Liga, Serie A | near-complete seasons of events | already supported | Used once, to judge v0.3, then to build v0.4. |
| [Impect open data](https://github.com/ImpectAPI/open-data) | all of Bundesliga 2023/24, with bypassed opponents | open, non-commercial | No raw redistribution; do not replicate their metrics. Before Olise joined Bayern. |
| [Wyscout / Pappalardo](https://figshare.com/collections/Soccer_match_event_dataset/4415000) | 2017/18 top-five leagues, World Cup 2018, Euro 2016 events | `indice-bleu build wyscout France` | Used once, to judge v0.4. No pressures, carries or xG. Published as open data, but the download record names no licence: cite the [paper](https://doi.org/10.1038/s41597-019-0247-7). |
| [PFF FC World Cup 2022](https://www.blog.fc.pff.com/blog/pff-fc-release-2022-world-cup-data) | tracking + events, all 64 matches | free, request form | Only free route to off-ball data on French stars. |
| [SkillCorner open data](https://github.com/SkillCorner/opendata) | tracking + labelled off-ball runs, 20 A-League matches | MIT | For prototyping run metrics. |
| [Football data lake](https://huggingface.co/datasets/eatpizzanot/soccer-dataset) | match-by-match box statistics, 2015 to Feb 2026 | labelled CC BY 4.0 | From API-Football; private use. Used for the three [case studies](cherki.md#the-three-together). Its xG is a rough formula: do not use it. |

**Not acceptable:** scraping statistics websites ourselves, republishing
copied data, or ripping broadcast video.

## Video
Broadcast footage belongs to leagues and broadcasters. Clips may only be
shown under a licence that covers the use. Computer-vision work in Phase 4
should start on research datasets with clear terms. Broadcast-derived
positions must be validated against ground-truth tracking before any metric
uses them.

## Recommendation
No paid data. Use StatsBomb events to develop the methodology, league-season
totals for the three case studies, and PFF's World Cup 2022 tracking before
promising any off-ball or utilisation feature.
