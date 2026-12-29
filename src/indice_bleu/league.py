"""Season totals for leagues that free event data does not cover.

FBref published Opta season totals for the top five leagues until January
2026. A copy of the complete 2024/25 season is mapped here onto the same
count columns as ``metrics.aggregate``, so ``scoring`` works unchanged.
Columns the source lacks (pressures, passes under pressure) stay NaN and lower
the reported coverage. Exact positions come from Transfermarkt, because FBref
only distinguishes FW / MF / DF.

Close to, but not identical with, the event-data definitions: box touches
stand in for box receptions, xA is FBref's xAG, and "progressive" follows
Opta's rule. Never mix the two sources in one peer pool.
"""

from __future__ import annotations

import re
import unicodedata

import numpy as np
import pandas as pd

from .evaluation import weight_sensitivity
from .ingest import data_root, download
from .metrics import COUNT_COLUMNS, METRICS, _possession_factor
from .scoring import DEFAULT_VERSION, Methodology, headline_from_categories, score_players

SEASON = "2024-25"
FILES = {
    "fbref.csv": (
        "https://www.kaggle.com/api/v1/datasets/download/hubertsidorowicz/"
        "football-players-stats-2024-2025/players_data-2024_2025.csv",
        "FBref / Opta season totals, community copy on Kaggle. Private analysis only: do not redistribute.",
    ),
    "transfermarkt.csv": (
        "https://www.kaggle.com/api/v1/datasets/download/davidcariboo/player-scores/players.csv",
        "transfermarkt-datasets by dcaribou, CC0.",
    ),
}

ROLES = {
    "Goalkeeper": "GK", "Centre-Back": "CB", "Left-Back": "FB", "Right-Back": "FB",
    "Defensive Midfield": "DM", "Central Midfield": "CM", "Attacking Midfield": "AM",
    "Left Winger": "W", "Right Winger": "W", "Left Midfield": "W", "Right Midfield": "W",
    "Second Striker": "ST", "Centre-Forward": "ST",
}

# Season share of passes ~ 0.5 + slope * (share against an average league opponent - 0.5).
# Slope fitted on match-level pass counts for the same 96 clubs (r = 0.97).
PASS_SHARE_SLOPE = 1.6

_LETTERS = str.maketrans({"ø": "o", "Ø": "o", "ı": "i", "ł": "l", "Ł": "l", "đ": "d", "Đ": "d", "ß": "ss", "æ": "ae"})


def name_key(name: str) -> str:
    text = unicodedata.normalize("NFKD", str(name).translate(_LETTERS)).encode("ascii", "ignore").decode()
    return " ".join(re.sub(r"[^a-z ]", "", text.lower().replace("-", " ")).split())


def match_roles(players: pd.DataFrame, tm: pd.DataFrame) -> pd.Series:
    """Role group per row of ``players`` (Player, Born), or None if no safe match.

    Matches on birth year plus the same name, or, if that fails, a single
    candidate whose name contains all parts of the other ("Son Heung-min" /
    "Heung-min Son", "Fabián Ruiz Peña" / "Fabián Ruiz").
    """
    tm = tm.assign(role=tm["sub_position"].map(ROLES), born=pd.to_datetime(tm["date_of_birth"]).dt.year)
    tm = tm.dropna(subset=["role", "born"])
    by_year: dict[int, list[tuple[str, frozenset, str]]] = {}
    for name, born, role in zip(tm["name"], tm["born"], tm["role"]):
        key = name_key(name)
        by_year.setdefault(int(born), []).append((key, frozenset(key.split()), role))

    def find(name, born):
        if pd.isna(born):
            return None
        key, candidates = name_key(name), by_year.get(int(born), [])
        roles = {r for k, _, r in candidates if k == key}
        if not roles:
            parts = frozenset(key.split())
            close = [r for _, p, r in candidates if min(len(p), len(parts)) >= 2 and (p <= parts or parts <= p)]
            roles = set(close) if len(close) == 1 else set()
        return roles.pop() if len(roles) == 1 else None

    return pd.Series([find(n, b) for n, b in zip(players["Player"], players["Born"])], index=players.index, dtype=object)


def season_counts(fb: pd.DataFrame, tm: pd.DataFrame) -> pd.DataFrame:
    """One row per player in the shape of ``metrics.aggregate``."""
    club = fb.groupby(["Comp", "Squad"])["Att"].sum()
    versus_average = club / (club + club.groupby("Comp").transform("mean"))
    pass_share = (0.5 + PASS_SHARE_SLOPE * (versus_average - 0.5)).clip(0.2, 0.8)
    share = pd.Series(pd.MultiIndex.from_frame(fb[["Comp", "Squad"]]).map(pass_share), index=fb.index, dtype=float)
    padj = share.map(lambda s: _possession_factor(1 - s))

    shots = fb["Sh"] - fb["PKatt"]
    goals = fb["Gls"] - fb["PK"]
    turnovers = fb["Mis"] + fb["Dis"]
    counts = pd.DataFrame({
        "np_xg": fb["npxG"], "np_shots": shots, "np_goals": goals, "np_goals_minus_xg": goals - fb["npxG"],
        "box_receipts": fb["Att Pen"], "xa": fb["xAG"], "key_passes": fb["KP"],
        "passes_into_box": fb["PPA"], "prog_passes": fb["PrgP"], "through_balls": fb["TB"],
        "prog_carries": fb["PrgC"], "carries_into_box": fb["CPA"],
        "dribbles_att": fb["Att_stats_possession"], "dribbles_won": fb["Succ"], "turnovers": turnovers,
        "on_ball_actions": fb["Att"] + fb["Carries"] + fb["Att_stats_possession"] + fb["Sh"] + turnovers,
        "recoveries_padj": fb["Recov"] * padj, "tackles_interceptions_padj": (fb["TklW"] + fb["Int"]) * padj,
        "dribbled_past": fb["Lost"], "prog_receptions": fb["PrgR"],
        "team_passes": fb["Att"].groupby([fb["Comp"], fb["Squad"]]).transform("sum"),
        "np_xg_plus_xa": fb["npxG"] + fb["xAG"], "team_np_xg_on_pitch": fb["onxG"],  # includes penalties
    }).reindex(columns=COUNT_COLUMNS)
    counts["match_passes"] = counts["team_passes"] / share

    rows = pd.concat([fb[["Player", "Born", "Squad", "Pos"]], counts], axis=1).assign(
        minutes=fb["Min"].astype(float), matches=fb["MP"], starts=fb["Starts"])
    rows["born"] = rows["Born"].fillna(-1)
    rows["nation"] = fb["Nation"].str[-3:] if "Nation" in fb else None  # "fr FRA"
    totals = [*COUNT_COLUMNS, "minutes", "matches", "starts"]
    # A player who changed clubs has one row per club: add them up, keep the main club.
    clubs = rows.sort_values("minutes", ascending=False).groupby(["Player", "born"], sort=False)
    agg = clubs[["Born", "Squad", "Pos", "nation"]].first().join(clubs[totals].sum(min_count=1)).reset_index()
    agg["primary_role"] = match_roles(agg, tm)
    # Transfermarkt files many wing-backs under "midfield"; FBref lists them as defenders.
    agg.loc[agg["primary_role"].eq("W") & agg["Pos"].str.startswith("DF", na=False), "primary_role"] = "FB"
    agg["player_id"] = np.arange(len(agg))
    return agg.rename(columns={"Player": "player", "Squad": "team"}).drop(columns=["born", "Born", "Pos"])


def load_season() -> pd.DataFrame:
    folder = data_root() / "raw" / "league" / SEASON
    for name, (url, licence) in FILES.items():
        if not (folder / name).exists():
            download(url, folder / name, folder / "provenance.jsonl", source="league-season", ref=SEASON, licence=licence)
    return season_counts(pd.read_csv(folder / "fbref.csv"), pd.read_csv(folder / "transfermarkt.csv"))


def team_adjusted(agg: pd.DataFrame, result: dict, method: Methodology, role: str) -> pd.Series:
    """Headline of each peer-pool player in ``role`` after removing what team dominance predicts.

    Every metric is regressed on the team's pass share across the pool, and the
    residuals are ranked instead of the rates. Players at dominant clubs are
    also better on average, so this over-corrects somewhat: read it as the
    lower end for them, and the plain headline as the upper end.
    """
    scores = result["scores"].set_index("player_id")
    pool = scores.index[scores["in_peer_pool"] & scores["primary_role"].eq(role)]
    rates = result["metrics"].pivot(index="player_id", columns="metric", values="shrunk").loc[pool].dropna(axis=1, how="all")
    a = agg.set_index("player_id").loc[pool]
    x = np.column_stack([np.ones(len(a)), a["team_passes"] / a["match_passes"]])
    residual = rates - x @ np.linalg.lstsq(x, rates.to_numpy(), rcond=None)[0]
    if method.uses_size:  # same units as the plain score
        size = result["metrics"].pivot(index="player_id", columns="metric", values="size").loc[pool, rates.columns]
        adjusted = residual * size.std() / rates.std()
    else:
        adjusted = residual.rank(pct=True) * 100
    for m in adjusted:
        if not METRICS[m].higher_is_better:
            adjusted[m] = -adjusted[m] if method.uses_size else 100 - adjusted[m]
    categories = adjusted.T.groupby(lambda m: METRICS[m].category).mean().T
    headline = headline_from_categories(categories.assign(primary_role=role), method.category_weights)[0]
    return headline.rank(pct=True) * 100 if method.uses_size else headline


def season_method(version: str = DEFAULT_VERSION, min_minutes: float = 900.0) -> Methodology:
    """Season totals have no locations, so the counts that possession value replaced stand in for it."""
    raw = Methodology.load(version).raw
    return Methodology.from_dict({**raw, "min_minutes_peer": min_minutes, "metrics": raw["season_total_metrics"]})


def compare(agg: pd.DataFrame, names: list[str], min_minutes: float = 900.0, draws: int = 200,
            version: str = DEFAULT_VERSION) -> dict:
    """Score the named players against one shared pool: everyone in any of their roles.

    A shared pool puts, say, a winger and an attacking midfielder on the same
    yardstick; the weights are those of the most common role among them.
    ``own_role`` holds each player's headline against their own role only,
    ``team_adjusted`` the headline with their team's dominance removed.
    """
    chosen = []
    for name in names:
        hit = agg[agg["player"].map(name_key).str.contains(name_key(name), regex=False)]
        if hit.empty:
            raise ValueError(f"No player matching {name!r} in {SEASON}")
        chosen.append(hit.sort_values("minutes").iloc[-1])
    chosen = pd.DataFrame(chosen)
    if chosen["primary_role"].isna().any():
        raise ValueError(f"No position found for {chosen.loc[chosen['primary_role'].isna(), 'player'].tolist()}")

    short = chosen[chosen["minutes"] < min_minutes]
    if len(short):
        raise ValueError(f"Below {min_minutes:.0f} minutes: " + ", ".join(
            f"{p.player} ({p.minutes:.0f})" for p in short.itertuples()) + ". Lower --min-minutes to include them.")

    method = season_method(version, min_minutes)
    ids, roles = chosen["player_id"].tolist(), sorted(chosen["primary_role"].unique())
    known = agg[agg["primary_role"].notna()]
    own = score_players(known, method)["scores"].set_index("player_id")
    role = chosen["primary_role"].mode()[0]
    shared = known.assign(primary_role=known["primary_role"].where(~known["primary_role"].isin(roles), role))
    result = score_players(shared, method)
    ranks = weight_sensitivity(shared, method, draws=draws).set_index("player_id")
    scores = result["scores"].set_index("player_id").loc[ids]
    adjusted = team_adjusted(shared, result, method, role)
    scores = scores.join(ranks[["rank_p05", "rank_p95"]]).assign(
        team_adjusted=adjusted, team_adjusted_rank=adjusted.rank(ascending=False),
        role=chosen["primary_role"].tolist(), own_role=own.loc[ids, "indice_bleu"], own_pool=own.loc[ids, "peer_pool"])
    metrics = result["metrics"]
    metrics = metrics[metrics["player_id"].isin(ids)].dropna(subset=["percentile"])
    wide = metrics.pivot(index="metric", columns="player_id", values=["raw", "percentile"]).loc[
        metrics["metric"].drop_duplicates()]
    return {"scores": scores, "metrics": wide, "roles": roles, "ids": ids}
