"""Playing time and on-pitch intervals.

Source of truth for *when* a player is on the pitch is the event stream:
``Starting XI`` (on at kick-off), ``Substitution`` (off / replacement on),
``Player Off`` / ``Player On`` (leaving without being replaced, e.g. injured
or receiving treatment, and returning) and red cards (off). Lineup position spells are used only to label *which
position* the player occupied, because they proved unreliable for timing:
in Euro 2024 extra-time matches StatsBomb spells run backwards in time
("116:53" P4 -> "64:39" P2) and contain open-ended duplicates, which made one
team appear to field 16 players.

Clock handling: StatsBomb uses a cumulative clock and each period restarts at
a fixed value (P2 45:00, ET1 90:00, ET2 105:00) regardless of stoppage time.
Real period windows come from ``Half End`` events. Penalty shoot-outs
(period 5) never count as playing time.
"""

from __future__ import annotations

import pandas as pd

from .positions import role_group

PERIOD_START_CLOCK = {1: 0.0, 2: 45.0, 3: 90.0, 4: 105.0}
RED_CARDS = {"Red Card", "Second Yellow"}

_SPELL_COLUMNS = [
    "match_id", "team_id", "team", "player_id", "player", "position", "role_group",
    "period", "start_clock", "end_clock", "minutes", "started",
]


def _clock(s: str | None) -> float | None:
    if s is None:
        return None
    m, sec = s.split(":")
    return int(m) + int(sec) / 60.0


def period_windows(events: pd.DataFrame) -> dict[int, tuple[float, float]]:
    """Real (start, end) clock window per played period, excluding shoot-outs."""
    windows = {}
    for period, grp in events.groupby("period"):
        if period not in PERIOD_START_CLOCK:
            continue
        ends = grp.loc[grp["type"].eq("Half End"), "clock"]
        end = float(ends.max()) if len(ends) else float(grp["clock"].max())
        windows[int(period)] = (PERIOD_START_CLOCK[int(period)], end)
    return windows


def _on_off(events: pd.DataFrame) -> dict[int, list[list]]:
    """player_id -> list of [on_period, on_clock, off_period|None, off_clock|None, started]."""
    stints: dict[int, list[list]] = {}
    for r in events.sort_values(["period", "index"]).to_dict("records"):
        if r["type"] == "Starting XI":
            for pid in r["xi_player_ids"]:
                stints.setdefault(pid, []).append([1, 0.0, None, None, True])
        elif r["type"] == "Substitution":
            off = stints.get(r["player_id"])
            if off and off[-1][2] is None:
                off[-1][2:4] = [r["period"], r["clock"]]
            if r["sub_replacement_id"] is not None:
                stints.setdefault(r["sub_replacement_id"], []).append([r["period"], r["clock"], None, None, False])
        elif r["type"] == "Player Off":
            off = stints.get(r["player_id"])
            if off and off[-1][2] is None:
                off[-1][2:4] = [r["period"], r["clock"]]
        elif r["type"] == "Player On":
            prev = stints.get(r["player_id"])
            if prev and prev[-1][2] is not None:
                prev.append([r["period"], r["clock"], None, None, False])
        elif r["card"] in RED_CARDS and r["player_id"] in stints:
            if stints[r["player_id"]][-1][2] is None:
                stints[r["player_id"]][-1][2:4] = [r["period"], r["clock"]]
    return stints


def _valid_lineup_spells(lineups: list[dict]) -> dict[int, list[tuple]]:
    """player_id -> [(period, start, end|None, position)] for spells that run forwards."""
    out: dict[int, list[tuple]] = {}
    for team in lineups:
        for p in team["lineup"]:
            for sp in p.get("positions", []):
                fp, tp = sp.get("from_period") or 1, sp.get("to_period")
                start, end = _clock(sp["from"]), _clock(sp["to"])
                if tp is not None and (tp < fp or (tp == fp and end is not None and end < start)):
                    continue  # provider spell runs backwards in time
                for period in range(fp, (tp or 4) + 1):
                    s = start if period == fp else PERIOD_START_CLOCK.get(period, 0.0)
                    e = end if period == tp else None
                    out.setdefault(p["player_id"], []).append((period, s, e, sp["position"]))
    return out


def _position_for(spells: list[tuple], period: int, s: float, e: float) -> str | None:
    best, best_overlap = None, 0.0
    for p, a, b, pos in spells:
        if p != period:
            continue
        overlap = min(e, b if b is not None else e) - max(s, a)
        if overlap > best_overlap:
            best, best_overlap = pos, overlap
    if best is None and spells:
        best = max(spells, key=lambda t: (t[2] or 999) - t[1])[3]
    return best


def player_spells(lineups: list[dict], events: pd.DataFrame, match_id: int) -> pd.DataFrame:
    """One row per (player, period) on the pitch, with real minutes and position."""
    windows = period_windows(events)
    if not windows:
        return pd.DataFrame(columns=_SPELL_COLUMNS)
    last_period = max(windows)
    meta = {p["player_id"]: (t["team_id"], t["team_name"], p["player_name"])
            for t in lineups for p in t["lineup"]}
    pos_spells = _valid_lineup_spells(lineups)
    rows = []
    for pid, stints in _on_off(events).items():
        team_id, team, name = meta.get(pid, (None, None, str(pid)))
        for on_p, on_c, off_p, off_c, started in stints:
            off_p = off_p or last_period
            for period in range(on_p, min(off_p, last_period) + 1):
                if period not in windows:
                    continue
                w0, w1 = windows[period]
                s = max(on_c, w0) if period == on_p else w0
                e = min(off_c, w1) if (period == off_p and off_c is not None) else w1
                if e <= s:
                    continue
                pos = _position_for(pos_spells.get(pid, []), period, s, e)
                rows.append({"match_id": match_id, "team_id": team_id, "team": team, "player_id": pid,
                             "player": name, "position": pos, "role_group": role_group(pos),
                             "period": period, "start_clock": s, "end_clock": e, "minutes": e - s,
                             "started": started})
    return pd.DataFrame(rows, columns=_SPELL_COLUMNS)


def team_minutes_check(spells: pd.DataFrame, events: pd.DataFrame, tolerance: float = 1.0) -> pd.DataFrame:
    """Team-matches whose summed player minutes exceed 11 x match length."""
    length = sum(e - s for s, e in period_windows(events).values())
    tot = spells.groupby(["match_id", "team"])["minutes"].sum().reset_index()
    tot["max_allowed"] = 11 * length + tolerance
    return tot[tot["minutes"] > tot["max_allowed"]]


def on_pitch_mask(events: pd.DataFrame, spells: pd.DataFrame, player_id: int) -> pd.Series:
    """Boolean mask over ``events`` (one match) for moments the player was on the pitch."""
    mask = pd.Series(False, index=events.index)
    for sp in spells.loc[spells["player_id"].eq(player_id)].itertuples():
        mask |= (
            events["period"].eq(sp.period)
            & (events["clock"] >= sp.start_clock)
            & (events["clock"] <= sp.end_clock)
        )
    return mask
