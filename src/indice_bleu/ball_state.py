"""Ball state and team control from event data (methodology v0.1).

Touching the ball is not the same as controlling it. Each event is put into
one class:

* ``restart``    – the ball is put back into play (corner, free kick, throw-in,
                   goal kick, kick-off, penalty, dropped ball).
* ``controlled`` – a deliberate on-ball action by a team in control
                   (open-play pass, carry, open-play shot, dribble, completed
                   ball receipt, ball recovery, goalkeeper collection).
* ``contested``  – contact that does not by itself establish control
                   (duel, 50/50, block, clearance, interception, deflection,
                   miscontrol, dispossession, failed receipt or recovery,
                   parry/punch).
* ``stoppage``   – the ball goes dead (ball out, foul without advantage,
                   goal, injury stoppage, end of period).
* ``off_ball``   – not a ball event (pressure, substitution, tactical shift...).

Control is then segmented: a *contested* sequence is resolved retrospectively
to the team that next performs a controlled action, but only if that happens
within ``resolve_window_s`` seconds with no stoppage in between. Otherwise
the state is ``unknown``. This deliberately prefers "unknown" to a forced,
possibly false attribution. Event data cannot see touches the provider did
not log, so this is an approximation that tracking data should later verify.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

RESTART_PASS_TYPES = {"Corner", "Free Kick", "Throw-in", "Goal Kick", "Kick Off"}
RESTART_SHOT_TYPES = {"Penalty", "Free Kick"}
CONTESTED_TYPES = {
    "Duel", "50/50", "Block", "Clearance", "Interception", "Miscontrol",
    "Dispossessed", "Deflection", "Error", "Shield",
}
OFF_BALL_TYPES = {
    "Pressure", "Substitution", "Tactical Shift", "Starting XI", "Player On", "Player Off",
    "Bad Behaviour", "Half Start", "Camera On", "Camera off", "Own Goal For",
    "Dribbled Past", "Foul Won",
}
STOPPAGE_TYPES = {"Half End", "Injury Stoppage", "Own Goal Against"}
GK_CONTROLLED = {"Collected", "Keeper Sweeper", "Smother"}
# "Post" and "Saved" are not listed: the ball can stay in play after them.
SHOT_DEAD_OUTCOMES = {"Goal", "Off T", "Wayward", "Saved Off T"}


def classify_event(row) -> str:
    t, sub, out = row["type"], row["subtype"], row["outcome"]
    if t == "Pass":
        if sub in RESTART_PASS_TYPES:
            return "restart"
        return "controlled"
    if t == "Shot":
        return "restart" if sub in RESTART_SHOT_TYPES else "controlled"
    if t == "Referee Ball-Drop":
        return "restart"
    if t in ("Carry", "Dribble"):
        return "controlled"
    if t == "Ball Receipt*":
        return "contested" if out == "Incomplete" else "controlled"
    if t == "Ball Recovery":
        return "contested" if row.get("recovery_failure", False) else "controlled"
    if t == "Goal Keeper":
        return "controlled" if sub in GK_CONTROLLED and out not in ("Fail", "No Touch") else "contested"
    if t == "Foul Committed":
        return "off_ball" if row.get("foul_advantage", False) else "stoppage"
    if t in STOPPAGE_TYPES:
        return "stoppage"
    if t in CONTESTED_TYPES:
        return "contested"
    if t in OFF_BALL_TYPES:
        return "off_ball"
    return "off_ball"


def _ends_play(row) -> bool:
    """Does this (otherwise classified) event send the ball dead?"""
    if row["type"] == "Pass" and row["outcome"] in ("Out", "Pass Offside", "Injury Clearance"):
        return True
    if row["type"] == "Shot" and row["outcome"] in SHOT_DEAD_OUTCOMES:
        return True
    return False


def annotate_ball_state(events: pd.DataFrame, resolve_window_s: float = 3.0) -> pd.DataFrame:
    """Add ``ball_class``, ``in_play`` and ``control_team_id``/``control_state``.

    ``control_state`` is one of ``team`` (control_team_id set), ``contested_resolved``
    (contested contact later resolved to a team), ``unknown`` or ``dead``.
    """
    df = events.sort_values(["period", "index"]).reset_index(drop=True).copy()
    df["ball_class"] = df.apply(classify_event, axis=1)
    df["ends_play"] = df.apply(_ends_play, axis=1)
    t = df["period"] * 10_000 + df["clock"] * 60.0  # monotone seconds key within match

    in_play = np.ones(len(df), dtype=bool)
    state = np.empty(len(df), dtype=object)
    control = np.full(len(df), np.nan)

    dead = True  # every period begins dead until the kick-off restart
    pending: list[int] = []  # contested events awaiting resolution
    last_period = None

    def flush(team_id, now):
        nonlocal pending
        for j in pending:
            if team_id is not None and now - t.iloc[j] <= resolve_window_s:
                state[j] = "contested_resolved"
                control[j] = team_id
            else:
                state[j] = "unknown"
        pending = []

    for i, row in df.iterrows():
        if row["period"] != last_period:
            flush(None, t.iloc[i])
            dead = True
            last_period = row["period"]
        cls = row["ball_class"]
        if cls == "restart":
            flush(None, t.iloc[i])
            dead = False
            state[i] = "team"
            control[i] = row["team_id"]
        elif cls == "stoppage":
            flush(None, t.iloc[i])
            dead = True
            state[i] = "dead"
        elif dead and cls == "controlled":
            # A team is on the ball without a logged restart: treat play as
            # live again rather than discarding information. Contested events
            # must not do this: providers log the incomplete receipt of a pass
            # that went out, or the keeper conceding, *after* the ball is dead.
            dead = False
        if cls == "controlled":
            flush(row["team_id"], t.iloc[i])
            state[i] = "team"
            control[i] = row["team_id"]
        elif cls == "contested":
            if dead:
                state[i] = "dead"
            else:
                pending.append(i)
        elif cls == "off_ball":
            state[i] = "dead" if dead else "off_ball"
        in_play[i] = not dead or cls == "restart"
        if row["ends_play"]:
            flush(None, t.iloc[i])
            dead = True
    flush(None, np.inf)

    df["in_play"] = in_play
    df["control_state"] = state
    df["control_team_id"] = control
    return df


def control_changes(df: pd.DataFrame) -> pd.DataFrame:
    """Rows where established control passes from one team to the other.

    ``via_contest`` is True when the change went through contested contact
    (a duel, block, deflection...) rather than a clean, uncontested turnover.
    """
    rows = []
    prev_team, saw_contest = None, False
    for r in df.to_dict("records"):
        state, cls = r["control_state"], r["ball_class"]
        if state == "dead" or cls == "restart":
            prev_team = r["control_team_id"] if cls == "restart" else None
            saw_contest = False
            continue
        if state in ("contested_resolved", "unknown"):
            saw_contest = True
            continue
        if state == "team":
            if prev_team is not None and r["control_team_id"] != prev_team:
                rows.append({"index": r["index"], "period": r["period"], "clock": r["clock"],
                             "from_team_id": prev_team, "to_team_id": r["control_team_id"],
                             "via_contest": saw_contest})
            prev_team, saw_contest = r["control_team_id"], False
    return pd.DataFrame(rows, columns=["index", "period", "clock", "from_team_id", "to_team_id", "via_contest"])
