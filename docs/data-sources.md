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

## Candidate sources for the case studies

| Source | Type | Coverage relevant to case studies | Access | Notes |
|---|---|---|---|---|
| **Hudl StatsBomb (commercial)** | events + 360 | Ligue 1, Bundesliga, PL, UCL | paid licence | Same schema as open data → no pipeline change. **Recommended first purchase.** |
| **Stats Perform Opta** | events (+ tracking in some leagues) | all target leagues | paid licence | Industry standard; needs a second provider adapter. |
| **Hudl Wyscout** | events | very wide league coverage | paid licence | Good for wide scouting pools; coarser qualifiers. |
| **SkillCorner** | broadcast tracking | top leagues | paid licence | Most realistic route to off-ball/utilisation metrics. Validate accuracy. |
| **League / club tracking feeds** (e.g. via the league's official data provider) | optical tracking | league-specific | partnership | Highest quality; hardest to obtain. |
| Wyscout public dataset (Pappalardo et al., 2019) | events | 2017/18 top-5 leagues | CC BY 4.0 | Useful for methodology research; predates the case-study players' current roles. |
| Metrica Sports sample data | tracking + events | 3 anonymised matches | open | Prototyping tracking features only. |
| SkillCorner open data | broadcast tracking | a handful of matches | open (check licence) | Prototyping tracking features only. |
| SoccerNet (tracking, game-state, action spotting) | video-derived research datasets | benchmark matches | research terms / NDA for video | For evaluating CV models in Phase 4, not for player scoring. |

**Not acceptable:** scraping statistics websites (terms of use; opaque
definitions; no event-level provenance), or ripping broadcast video.

## Video
Broadcast footage belongs to leagues and broadcasters. Clips may only be
shown under a licence that covers the use. Computer-vision work in Phase 4
should start on research datasets with clear terms. Broadcast-derived
positions must be validated against ground-truth tracking before any metric
uses them.

## Recommendation
1. Keep StatsBomb Open Data as the **methodology test bed** (it is
   already integrated).
2. License **one full league-season** of event data (Ligue 1 first,
   for Barcola), including all teams, ideally with 360. This unlocks Case
   Study 1.
3. Add Bundesliga for Olise and Cherki's current league. Then evaluate a
   tracking provider before promising any off-ball or utilisation features.
