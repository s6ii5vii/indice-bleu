"""Data-coverage audit: what does the available data say about a player?

Run this *before* any player study. If the player has 90 minutes of data,
the honest output is "insufficient data", not a score.
"""

from __future__ import annotations

import pandas as pd

from .events import flatten_events
from .ingest import StatsBombOpenData
from .minutes import player_spells


def find_player_appearances(src: StatsBombOpenData, name_query: str,
                            competitions: list[tuple[int, int]]) -> pd.DataFrame:
    q = name_query.lower()
    rows = []
    comp_names = {(c["competition_id"], c["season_id"]): f"{c['competition_name']} {c['season_name']}"
                  for c in src.competitions()}
    for cid, sid in competitions:
        for m in src.matches(cid, sid):
            mid = m["match_id"]
            lineups = src.lineups(mid)
            hit = [p for t in lineups for p in t["lineup"] if q in p["player_name"].lower()]
            if not hit:
                continue
            ev = flatten_events(src.events(mid), mid)
            spells = player_spells(lineups, ev, mid)
            for p in hit:
                sp = spells.loc[spells["player_id"].eq(p["player_id"])]
                rows.append({
                    "player": p["player_name"], "competition": comp_names.get((cid, sid), f"{cid}/{sid}"),
                    "match_id": mid, "date": m["match_date"],
                    "fixture": f"{m['home_team']['home_team_name']} v {m['away_team']['away_team_name']}",
                    "minutes": round(float(sp["minutes"].sum()), 1),
                    "positions": ", ".join(dict.fromkeys(sp["position"])) or "unused",
                    "has_360": m.get("match_status_360") == "available",
                })
    return pd.DataFrame(rows)
