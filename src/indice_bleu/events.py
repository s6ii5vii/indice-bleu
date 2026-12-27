"""Flatten StatsBomb event JSON into one canonical, typed table.

The canonical table is provider-neutral in naming so other event providers
can be mapped onto it later. Every column is a *measured* provider field or
a deterministic transformation of one; no values are imputed. Missing
provider data stays NaN/None.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .geometry import in_box, in_final_third, is_progressive


def _name(d, *keys):
    for k in keys:
        if not isinstance(d, dict):
            return None
        d = d.get(k)
    return d


def _xy(loc, i):
    if isinstance(loc, (list, tuple)) and len(loc) > i:
        return float(loc[i])
    return np.nan


SET_PIECE_PASS_TYPES = {"Corner", "Free Kick", "Throw-in", "Goal Kick", "Kick Off"}


def flatten_events(raw: list[dict], match_id: int) -> pd.DataFrame:
    rows = []
    for e in raw:
        etype = e["type"]["name"]
        sub = e.get(_SUBKEY.get(etype, ""), {}) or {}
        end_loc = sub.get("end_location")
        rows.append(
            {
                "match_id": match_id,
                "event_id": e["id"],
                "index": e["index"],
                "period": e["period"],
                "minute": e["minute"],
                "second": e["second"],
                "clock": e["minute"] + e["second"] / 60.0,
                "type": etype,
                "team_id": _name(e, "team", "id"),
                "team": _name(e, "team", "name"),
                "player_id": _name(e, "player", "id"),
                "player": _name(e, "player", "name"),
                "position": _name(e, "position", "name"),
                "possession": e.get("possession"),
                "possession_team_id": _name(e, "possession_team", "id"),
                "play_pattern": _name(e, "play_pattern", "name"),
                "x": _xy(e.get("location"), 0),
                "y": _xy(e.get("location"), 1),
                "end_x": _xy(end_loc, 0),
                "end_y": _xy(end_loc, 1),
                "under_pressure": bool(e.get("under_pressure", False)),
                "counterpress": bool(e.get("counterpress", False)),
                "outcome": _name(sub, "outcome", "name"),
                "subtype": _name(sub, "type", "name"),
                "duration": e.get("duration"),
                "related_events": tuple(e.get("related_events", ()) or ()),
                # pass details
                "pass_recipient_id": _name(sub, "recipient", "id") if etype == "Pass" else None,
                "pass_height": _name(sub, "height", "name") if etype == "Pass" else None,
                "pass_cross": bool(sub.get("cross", False)) if etype == "Pass" else False,
                "pass_cut_back": bool(sub.get("cut_back", False)) if etype == "Pass" else False,
                "pass_through_ball": bool(sub.get("through_ball", False)) if etype == "Pass" else False,
                "pass_switch": bool(sub.get("switch", False)) if etype == "Pass" else False,
                "pass_shot_assist": bool(sub.get("shot_assist", False)) if etype == "Pass" else False,
                "pass_goal_assist": bool(sub.get("goal_assist", False)) if etype == "Pass" else False,
                "pass_assisted_shot_id": sub.get("assisted_shot_id") if etype == "Pass" else None,
                # shot details
                "shot_xg": float(sub["statsbomb_xg"]) if etype == "Shot" and "statsbomb_xg" in sub else np.nan,
                "shot_key_pass_id": sub.get("key_pass_id") if etype == "Shot" else None,
                # playing-time events
                "xi_player_ids": tuple(p["player"]["id"] for p in e.get("tactics", {}).get("lineup", []))
                if etype == "Starting XI" else (),
                "sub_replacement_id": _name(sub, "replacement", "id") if etype == "Substitution" else None,
                "card": _name(sub, "card", "name") if etype in ("Foul Committed", "Bad Behaviour") else None,
                # StatsBomb logs unsuccessful recovery attempts as Ball Recovery too
                "recovery_failure": bool(sub.get("recovery_failure", False)) if etype == "Ball Recovery" else False,
                # foul details
                "foul_advantage": bool(sub.get("advantage", False)) if etype in ("Foul Committed", "Foul Won") else False,
            }
        )
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df = df.sort_values(["period", "index"]).reset_index(drop=True)
    return add_derived_flags(df)


# Provider sub-object key per event type (StatsBomb event spec).
_SUBKEY = {
    "Pass": "pass",
    "Carry": "carry",
    "Shot": "shot",
    "Dribble": "dribble",
    "Duel": "duel",
    "Interception": "interception",
    "Ball Receipt*": "ball_receipt",
    "Ball Recovery": "ball_recovery",
    "Clearance": "clearance",
    "Goal Keeper": "goalkeeper",
    "50/50": "50_50",
    "Foul Committed": "foul_committed",
    "Foul Won": "foul_won",
    "Substitution": "substitution",
    "Bad Behaviour": "bad_behaviour",
    "Block": "block",
    "Miscontrol": "miscontrol",
    "Dribbled Past": "dribbled_past",
}


def add_derived_flags(df: pd.DataFrame) -> pd.DataFrame:
    """Deterministic, documented derived columns (see geometry.py)."""
    df = df.copy()
    is_pass = df["type"].eq("Pass")
    is_carry = df["type"].eq("Carry")
    is_shot = df["type"].eq("Shot")

    df["is_set_piece_pass"] = is_pass & df["subtype"].isin(SET_PIECE_PASS_TYPES)
    df["is_open_play_pass"] = is_pass & ~df["is_set_piece_pass"]
    # StatsBomb: a pass with no outcome is complete.
    df["pass_complete"] = is_pass & df["outcome"].isna()
    df["is_penalty"] = is_shot & df["subtype"].eq("Penalty")
    df["is_set_piece_play"] = df["play_pattern"].isin(
        ["From Corner", "From Free Kick", "From Throw In"]
    )

    prog = is_progressive(df["x"], df["y"], df["end_x"], df["end_y"])
    df["is_progressive"] = (is_carry | df["is_open_play_pass"]) & prog
    df["end_in_box"] = in_box(df["end_x"], df["end_y"])
    df["start_in_box"] = in_box(df["x"], df["y"])
    df["in_final_third"] = in_final_third(df["x"])

    # Expected assists (xA): xG of the shot a pass directly set up.
    xg_by_shot = df.loc[is_shot & ~df["is_penalty"], ["event_id", "shot_xg"]].set_index("event_id")["shot_xg"]
    df["pass_xa"] = np.where(
        is_pass & df["pass_assisted_shot_id"].notna(),
        df["pass_assisted_shot_id"].map(xg_by_shot).astype(float),
        np.nan,
    )

    # Receipt of a progressive pass (an *opportunity* measure for the receiver).
    prog_pass_ids = set(df.loc[is_pass & df["is_progressive"] & df["pass_complete"], "event_id"])
    receipt = df["type"].eq("Ball Receipt*")
    df["receipt_of_progressive_pass"] = receipt & df["related_events"].map(
        lambda rel: any(r in prog_pass_ids for r in rel)
    )
    return df
