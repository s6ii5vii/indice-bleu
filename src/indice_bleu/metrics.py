"""Metric registry and computation.

Every metric is declared once with its definition, category, data
requirement and whether it feeds the score. Metrics needing data we do not
have (tracking, video, 360) are registered as ``status="not_measured"`` so
the product can show the gap honestly instead of simulating a value.

Computation happens in two steps:

1. ``player_match_counts`` – additive counts per player per match (sums are
   safe to aggregate across matches; rates are never averaged).
2. ``aggregate`` + ``metric_num_den`` – sum counts over a scope, then divide by the
   metric's denominator (minutes/90 or another count).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .minutes import on_pitch_mask

CATEGORIES = {
    "attacking": "Attacking contribution",
    "creativity": "Creativity",
    "progression": "Ball progression & security",
    "defending": "Defensive contribution & cost",
    "off_ball": "Off-ball intelligence & influence",
    "context": "Tactical & situational context (diagnostic, never scored)",
}


@dataclass(frozen=True)
class Metric:
    id: str
    label: str
    category: str
    description: str
    numerator: str | None
    denominator: str = "p90"  # "p90" or the name of a count column
    prior_strength: float = 270.0  # minutes (p90) or denominator units for ratios
    higher_is_better: bool = True
    scored: bool = True  # part of v0.1; later methodologies list their metrics
    requires: str = "events"  # events | events+360 | tracking | video
    status: str = "measured"  # measured | not_measured
    family: str | None = None  # metrics sharing a family must not both be scored


REGISTRY: list[Metric] = [
    # --- attacking --------------------------------------------------------
    Metric("np_xg_p90", "Non-penalty xG / 90", "attacking",
           "Sum of StatsBomb xG on non-penalty shots per 90 minutes.", "np_xg", family="shot_threat"),
    Metric("np_xg_per_shot", "npxG per shot", "attacking",
           "Average chance quality of non-penalty shots (shot selection).", "np_xg",
           denominator="np_shots", prior_strength=10.0),
    Metric("box_receipts_p90", "Receptions in the box / 90", "attacking",
           "Completed ball receipts inside the opposition penalty area.", "box_receipts"),
    Metric("np_shots_p90", "Non-penalty shots / 90", "attacking",
           "Shot volume. Diagnostic only: volume is already inside npxG.", "np_shots",
           scored=False, family="shot_threat"),
    Metric("np_goals_minus_xg_p90", "Goals minus npxG / 90", "attacking",
           "Finishing over/under-performance. Highly noisy; diagnostic only.", "np_goals_minus_xg",
           scored=False),
    # --- creativity -------------------------------------------------------
    Metric("xa_p90", "Expected assists (xA) / 90", "creativity",
           "Sum of xG of non-penalty shots the player's pass directly set up.", "xa",
           family="chance_creation"),
    Metric("passes_into_box_p90", "Completed passes into the box / 90", "creativity",
           "Open-play passes completed from outside into the penalty area.", "passes_into_box",
           family="pass_value"),
    Metric("pass_value_p90", "Value added by passing / 90", "creativity",
           "Rise in possession value from completed open-play passes, in xG (value.py).", "pass_value",
           scored=False, family="pass_value"),
    Metric("prog_passes_p90", "Progressive passes / 90", "creativity",
           "Completed open-play passes that end >=25% closer to goal and >=5 yd forward.", "prog_passes"),
    Metric("key_passes_p90", "Shot assists / 90", "creativity",
           "Passes directly leading to a shot. Diagnostic: overlaps with xA.", "key_passes",
           scored=False, family="chance_creation"),
    Metric("xa_open_play_p90", "Open-play xA / 90", "creativity",
           "xA from possessions not started by a set piece.", "xa_open_play", scored=False),
    Metric("xa_set_piece_p90", "Set-piece xA / 90", "creativity",
           "xA from corners, free kicks and throw-in phases.", "xa_set_piece", scored=False),
    Metric("through_balls_p90", "Completed through balls / 90", "creativity",
           "Completed passes flagged as through balls.", "through_balls", scored=False),
    Metric("cutbacks_p90", "Completed cut-backs / 90", "creativity",
           "Completed passes flagged as cut-backs.", "cutbacks", scored=False),
    # --- progression ------------------------------------------------------
    Metric("prog_carries_p90", "Progressive carries / 90", "progression",
           "Carries ending >=25% closer to goal and >=5 yd forward.", "prog_carries"),
    Metric("carry_value_p90", "Value added by carrying / 90", "progression",
           "Rise in possession value from carries, in xG (value.py).", "carry_value", scored=False),
    Metric("carries_into_box_p90", "Carries into the box / 90", "progression",
           "Carries starting outside and ending inside the penalty area.", "carries_into_box"),
    Metric("dribbles_won_p90", "Successful dribbles / 90", "progression",
           "Completed take-ons.", "dribbles_won"),
    Metric("dribble_success", "Dribble success rate", "progression",
           "Completed / attempted take-ons (shrunk toward peer rate).", "dribbles_won",
           denominator="dribbles_att", prior_strength=8.0),
    Metric("pressured_pass_completion", "Pass completion under pressure", "progression",
           "Share of passes made under pressure that were completed.", "pressured_passes_complete",
           denominator="pressured_passes", prior_strength=20.0),
    Metric("turnover_rate", "Turnovers per on-ball action", "progression",
           "(Dispossessions + miscontrols) / on-ball actions. A per-action rate: per-90 turnovers "
           "mostly measured ball volume (rho 0.86 with dribbles in Euro 2024 validation).",
           "turnovers", denominator="on_ball_actions", prior_strength=150.0, higher_is_better=False),
    Metric("turnovers_p90", "Turnovers / 90", "progression",
           "Dispossessions + miscontrols per 90. Diagnostic: confounded by ball volume.",
           "turnovers", higher_is_better=False, scored=False),
    # --- defending --------------------------------------------------------
    Metric("pressures_padj_p90", "Pressures / 90 (possession-adj.)", "defending",
           "Pressure events, scaled by 0.5 / opponent pass share (clipped 0.5-2).", "pressures_padj"),
    Metric("final_third_pressures_padj_p90", "Final-third pressures / 90 (padj)", "defending",
           "Pressures applied in the opponent's defensive third.", "final_third_pressures_padj"),
    Metric("recoveries_padj_p90", "Ball recoveries / 90 (padj)", "defending",
           "Successful ball recoveries; failed attempts excluded (possession-adjusted).", "recoveries_padj"),
    Metric("tackles_interceptions_padj_p90", "Tackles won + interceptions / 90 (padj)", "defending",
           "Successful tackles and interceptions (possession-adjusted).", "tackles_interceptions_padj"),
    Metric("dribbled_past_p90", "Dribbled past / 90", "defending",
           "Times the player was beaten by a take-on (defensive cost).", "dribbled_past",
           higher_is_better=False),
    Metric("counterpressures_p90", "Counter-pressures / 90", "defending",
           "Pressures within 5s of the team losing the ball. Diagnostic.", "counterpressures",
           scored=False),
    # --- context / opportunity (diagnostic) --------------------------------
    Metric("prog_receptions_p90", "Progressive passes received / 90", "context",
           "How often team-mates find the player with a progressive pass (opportunity).",
           "prog_receptions", scored=False),
    Metric("team_pass_share", "Team pass share in matches played", "context",
           "Proxy for team possession; explains volume-dependent metrics.", "team_passes",
           denominator="match_passes", prior_strength=0.0, scored=False),
    Metric("team_xg_involvement", "Share of team npxG while on pitch (shots + xA)", "context",
           "(player npxG + xA) / team npxG while the player was on the pitch.", "np_xg_plus_xa",
           denominator="team_np_xg_on_pitch", prior_strength=0.0, scored=False),
    # --- off-ball: not measurable from event data ---------------------------
    Metric("unreceived_runs_p90", "Dangerous runs not found / 90", "off_ball",
           "Runs into space that were not passed to. Needs tracking.", None,
           requires="tracking", status="not_measured", scored=False),
    Metric("defender_attraction", "Defenders drawn away from team-mates", "off_ball",
           "Needs tracking of all 22 players over time.", None,
           requires="tracking", status="not_measured", scored=False),
    Metric("space_at_reception", "Space at reception", "off_ball",
           "Distance to nearest defender when receiving. Partially possible with 360 freeze frames.",
           None, requires="events+360", status="not_measured", scored=False),
]

METRICS = {m.id: m for m in REGISTRY}

COUNT_COLUMNS = [
    "np_xg", "np_shots", "np_goals", "np_goals_minus_xg", "box_receipts",
    "xa", "xa_open_play", "xa_set_piece", "key_passes", "passes_into_box", "prog_passes",
    "through_balls", "cutbacks", "prog_carries", "carries_into_box", "dribbles_att",
    "dribbles_won", "on_ball_actions", "pressured_passes", "pressured_passes_complete", "turnovers",
    "pressures", "pressures_padj", "final_third_pressures_padj", "recoveries_padj",
    "tackles_interceptions_padj", "dribbled_past", "counterpressures", "prog_receptions",
    "team_passes", "match_passes", "np_xg_plus_xa", "team_np_xg_on_pitch", "pass_value", "carry_value",
]

DEF_SUCCESS = {"Won", "Success", "Success In Play", "Success Out"}


def _possession_factor(opp_share: float) -> float:
    if not opp_share or np.isnan(opp_share):
        return 1.0
    return float(np.clip(0.5 / opp_share, 0.5, 2.0))


def player_match_counts(events: pd.DataFrame, spells: pd.DataFrame) -> pd.DataFrame:
    """Additive counts for every player who appeared in one match."""
    ev = events
    match_id = int(ev["match_id"].iloc[0])
    passes_by_team = ev.loc[ev["type"].eq("Pass")].groupby("team_id").size()
    total_passes = float(passes_by_team.sum())
    shots = ev["type"].eq("Shot") & ~ev["is_penalty"]

    played = (
        spells.groupby(["player_id", "player", "team_id", "team"], as_index=False)
        .agg(minutes=("minutes", "sum"), started=("started", "max"))
    )
    # primary role in this match = role group with most minutes
    roles = (spells.groupby(["player_id", "role_group"])["minutes"].sum()
             .reset_index().sort_values("minutes").drop_duplicates("player_id", keep="last"))
    played = played.merge(roles[["player_id", "role_group"]], on="player_id", how="left")

    rows = []
    for p in played.itertuples():
        e = ev.loc[ev["player_id"].eq(p.player_id)]
        t = e["type"]
        is_pass, is_carry = t.eq("Pass"), t.eq("Carry")
        p_shots = e.loc[t.eq("Shot") & ~e["is_penalty"]]
        open_pass = e["is_open_play_pass"] & e["pass_complete"]
        team_share = passes_by_team.get(p.team_id, 0) / total_passes if total_passes else np.nan
        factor = _possession_factor(1 - team_share)
        duel_tackle_won = t.eq("Duel") & e["subtype"].eq("Tackle") & e["outcome"].isin(DEF_SUCCESS)
        interceptions = t.eq("Interception") & e["outcome"].isin(DEF_SUCCESS)
        pressures = t.eq("Pressure")
        xa_vals = e["pass_xa"].fillna(0.0)

        on_pitch = on_pitch_mask(ev, spells.loc[spells["match_id"].eq(match_id)], p.player_id)
        team_np_xg = ev.loc[on_pitch & shots & ev["team_id"].eq(p.team_id), "shot_xg"].sum()

        np_xg = p_shots["shot_xg"].sum()
        np_goals = int(p_shots["outcome"].eq("Goal").sum())
        xa = xa_vals.sum()
        rows.append({
            "match_id": match_id, "player_id": p.player_id, "player": p.player, "team_id": p.team_id,
            "team": p.team, "role_group": p.role_group, "minutes": p.minutes, "started": bool(p.started),
            "np_xg": np_xg, "np_shots": len(p_shots), "np_goals": np_goals,
            "np_goals_minus_xg": np_goals - np_xg,
            "box_receipts": int((t.eq("Ball Receipt*") & e["outcome"].isna() & e["start_in_box"]).sum()),
            "xa": xa,
            "xa_open_play": xa_vals[~e["is_set_piece_play"]].sum(),
            "xa_set_piece": xa_vals[e["is_set_piece_play"]].sum(),
            "key_passes": int(e["pass_shot_assist"].sum() + e["pass_goal_assist"].sum()),
            "passes_into_box": int((open_pass & e["end_in_box"] & ~e["start_in_box"]).sum()),
            "prog_passes": int((open_pass & e["is_progressive"]).sum()),
            "through_balls": int((open_pass & e["pass_through_ball"]).sum()),
            "cutbacks": int((open_pass & e["pass_cut_back"]).sum()),
            "prog_carries": int((is_carry & e["is_progressive"]).sum()),
            "carries_into_box": int((is_carry & e["end_in_box"] & ~e["start_in_box"]).sum()),
            "dribbles_att": int(t.eq("Dribble").sum()),
            "dribbles_won": int((t.eq("Dribble") & e["outcome"].eq("Complete")).sum()),
            "on_ball_actions": int(t.isin(["Pass", "Carry", "Dribble", "Shot", "Dispossessed", "Miscontrol"]).sum()),
            "pressured_passes": int((is_pass & e["under_pressure"]).sum()),
            "pressured_passes_complete": int((e["pass_complete"] & e["under_pressure"]).sum()),
            "turnovers": int((t.eq("Dispossessed") | t.eq("Miscontrol")).sum()),
            "pressures": int(pressures.sum()),
            "pressures_padj": pressures.sum() * factor,
            "final_third_pressures_padj": (pressures & e["in_final_third"]).sum() * factor,
            "recoveries_padj": (t.eq("Ball Recovery") & ~e["recovery_failure"]).sum() * factor,
            "tackles_interceptions_padj": (duel_tackle_won.sum() + interceptions.sum()) * factor,
            "dribbled_past": int(t.eq("Dribbled Past").sum()),
            "counterpressures": int((pressures & e["counterpress"]).sum()),
            "prog_receptions": int(e["receipt_of_progressive_pass"].sum()),
            "team_passes": float(passes_by_team.get(p.team_id, 0)),
            "match_passes": total_passes,
            "np_xg_plus_xa": np_xg + xa,
            "team_np_xg_on_pitch": team_np_xg,
            "pass_value": e.loc[is_pass, "value_added"].sum(),
            "carry_value": e.loc[is_carry, "value_added"].sum(),
        })
    return pd.DataFrame(rows)


def aggregate(counts: pd.DataFrame) -> pd.DataFrame:
    """Sum counts per player across matches; primary role = most minutes."""
    role = (counts.groupby(["player_id", "role_group"])["minutes"].sum().reset_index()
            .sort_values("minutes").drop_duplicates("player_id", keep="last")
            .rename(columns={"role_group": "primary_role"})[["player_id", "primary_role"]])
    team = (counts.groupby(["player_id", "team"])["minutes"].sum().reset_index()
            .sort_values("minutes").drop_duplicates("player_id", keep="last")[["player_id", "team"]])
    agg = counts.groupby(["player_id"], as_index=False).agg(
        player=("player", "last"), minutes=("minutes", "sum"), matches=("match_id", "nunique"),
        starts=("started", "sum"),
    )
    # A count the provider never records must stay missing, not become zero.
    agg = agg.merge(counts.groupby("player_id")[COUNT_COLUMNS].sum(min_count=1).reset_index(), on="player_id")
    return agg.merge(role, on="player_id").merge(team, on="player_id")


def metric_num_den(agg: pd.DataFrame, m: Metric) -> tuple[pd.Series, pd.Series]:
    num = agg[m.numerator].astype(float)
    den = agg["minutes"] / 90.0 if m.denominator == "p90" else agg[m.denominator].astype(float)
    return num, den
