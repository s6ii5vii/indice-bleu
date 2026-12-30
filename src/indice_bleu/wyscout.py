"""Wyscout open events (top five leagues 2017/18) mapped onto the canonical event table.

Pappalardo et al., "A public data set of spatio-temporal match events in soccer
competitions", Scientific Data 6:236 (2019). Everything after ``match_events``
(possession value, counts, scoring) is the code StatsBomb data goes through.

Differences that remain, so never mix the two providers in one peer pool:

* No pressures and next to no carries: those metrics stay missing.
* No xG: ``shot_xg`` is a small model fitted on StatsBomb shots (``XG``).
* Receptions, recoveries and shot assists are inferred from who plays the ball
  next (Wyscout's own "key pass" tag covers well under half of shot assists).
* One role per player, from Transfermarkt. It is the main position today, which
  for some players is not where they played in 2017/18.
"""

from __future__ import annotations

import json
import zipfile
from concurrent.futures import ProcessPoolExecutor
from itertools import repeat
from multiprocessing import get_context
from pathlib import Path

import numpy as np
import pandas as pd

from .events import add_derived_flags
from .ingest import data_root, download, file_sha256
from .league import FILES, ROLES, SEASON, match_roles, name_key
from .metrics import player_match_counts
from .minutes import team_minutes_check

LEAGUES = ("England", "France", "Germany", "Italy", "Spain")
ARTICLES = {"events.zip": 14464685, "matches.zip": 14464622, "players.json": 15073721, "teams.json": 15073697}
NOT_RECORDED = ["pressured_passes", "pressured_passes_complete", "pressures", "pressures_padj",
                "final_third_pressures_padj", "counterpressures", "prog_carries", "carries_into_box", "carry_value"]
LICENCE = "Wyscout / Pappalardo et al. 2019, open data; cite Scientific Data 6:236."

# Logistic model: intercept, distance (yd), goal angle (rad), header, header x distance, direct free kick.
# Fitted on the 2015/16 non-penalty shots of four leagues in StatsBomb Open Data.
XG = np.array([-0.8852, -0.1127, 1.3628, -0.9891, -0.0385, 1.0162])

SET_PIECES = {"Corner": "Corner", "Throw in": "Throw-in", "Goal kick": "Goal Kick",
              "Free Kick": "Free Kick", "Free kick cross": "Free Kick"}
GOAL, ASSIST, HEAD, MISSED_BALL, INTERCEPTION, THROUGH = 101, 301, 403, 1302, 1401, 901
TAKE_ON, LOST, WON, ACCURATE = {503, 504}, 701, 703, 1801
ON_BALL = {"Pass", "Shot", "Others on the ball"}
STOPPED = {"Free Kick", "Interruption", "Foul", "Offside"}


def shot_xg(x, y, header, free_kick) -> np.ndarray:
    dx, dy = np.maximum(120 - np.asarray(x, float), 0.1), np.abs(np.asarray(y, float) - 40)
    distance, angle = np.hypot(dx, dy), np.arctan2(8 * dx, dx**2 + dy**2 - 16)
    z = XG[0] + XG[1] * distance + XG[2] * angle + XG[3] * header + XG[4] * header * distance + XG[5] * free_kick
    return 1 / (1 + np.exp(-z))


def _points(e: dict) -> tuple[float, float, float, float]:
    """Start and end in yards; Wyscout writes a pitch corner when the end is unknown."""
    p = [(q["x"], q["y"]) for q in e["positions"]]
    end = p[1] if len(p) > 1 and p[1] not in ((0, 0), (100, 100)) else (np.nan, np.nan)
    return p[0][0] * 1.2, p[0][1] * 0.8, end[0] * 1.2, end[1] * 0.8


def match_events(raw: list[dict], teams: dict[int, str]) -> pd.DataFrame:
    """Canonical events (see ``events.flatten_events``) of one match."""
    raw = sorted((e for e in raw if e["matchPeriod"] in ("1H", "2H") and e["positions"]),
                 key=lambda e: (e["matchPeriod"], e["eventSec"]))
    tags = [{t["id"] for t in e["tags"]} for e in raw]
    points = [_points(e) for e in raw]
    is_pass = [e["eventName"] == "Pass" or e["subEventName"] in SET_PIECES for e in raw]
    rows, assisted = [], {}
    for n, e in enumerate(raw):  # shot assist: completed pass by a team-mate, no one else on the ball in between
        if e["eventName"] == "Shot":
            for k in range(n - 1, max(n - 6, -1), -1):
                if is_pass[k] or raw[k]["eventName"] in ON_BALL | STOPPED:
                    if is_pass[k] and ACCURATE in tags[k] and raw[k]["teamId"] == e["teamId"] and raw[k]["playerId"] != e["playerId"]:
                        assisted[k] = f"{e['id']}-Shot"
                    if raw[k]["playerId"] != e["playerId"]:
                        break

    def add(n, kind, at=None, **extra):
        e, (x, y, ex, ey) = raw[n], at or points[n]
        period = 1 if e["matchPeriod"] == "1H" else 2
        rows.append({
            "match_id": e["matchId"], "event_id": f"{e['id']}-{kind}", "index": len(rows), "period": period,
            "clock": 45 * (period - 1) + e["eventSec"] / 60, "type": kind, "team_id": e["teamId"],
            "team": teams.get(e["teamId"]), "player_id": e["playerId"], "x": x, "y": y, "end_x": ex, "end_y": ey,
            "outcome": None, "subtype": None, "shot_xg": np.nan, "pass_assisted_shot_id": None,
            "pass_shot_assist": False, "pass_goal_assist": False, "pass_through_ball": False, **extra})

    for n, e in enumerate(raw):
        t, name, sub = tags[n], e["eventName"], e["subEventName"]
        before, after = raw[n - 1] if n else e, raw[n + 1] if n + 1 < len(raw) else {}
        won_from = (before["teamId"] != e["teamId"] and before["eventName"] not in STOPPED
                    and before["matchPeriod"] == e["matchPeriod"] and GOAL not in tags[n - 1])  # not a kick-off
        kept = after.get("teamId") == e["teamId"]
        if INTERCEPTION in t:
            add(n, "Interception", outcome="Success" if kept else "Lost")
        elif won_from and kept and name in ON_BALL and sub != "Clearance":
            add(n, "Ball Recovery")

        if is_pass[n]:
            add(n, "Pass", outcome=None if ACCURATE in t else "Incomplete", subtype=SET_PIECES.get(sub),
                pass_assisted_shot_id=assisted.get(n), pass_shot_assist=n in assisted and ASSIST not in t,
                pass_goal_assist=n in assisted and ASSIST in t, pass_through_ball=THROUGH in t)
            if ACCURATE in t:
                for k in range(n + 1, min(n + 4, len(raw))):
                    if raw[k]["teamId"] == e["teamId"] and raw[k]["playerId"] != e["playerId"]:
                        add(k, "Ball Receipt*", at=(*points[n][2:], np.nan, np.nan))
                        break
        elif name == "Shot" or sub in ("Free kick shot", "Penalty"):
            x, y = points[n][:2]
            add(n, "Shot", outcome="Goal" if GOAL in t else "No Goal", subtype="Penalty" if sub == "Penalty" else None,
                shot_xg=float(shot_xg(x, y, HEAD in t, sub == "Free kick shot")))
        elif sub == "Touch" and MISSED_BALL in t:
            add(n, "Miscontrol")
        elif sub == "Ground attacking duel":
            if t & TAKE_ON:
                add(n, "Dribble", outcome="Complete" if WON in t else "Incomplete")
            elif LOST in t:
                add(n, "Dispossessed")
        elif sub == "Ground defending duel":
            if WON in t:
                add(n, "Duel", subtype="Tackle", outcome="Won")
            elif t & TAKE_ON and LOST in t:
                add(n, "Dribbled Past")

    ev = pd.DataFrame(rows).assign(play_pattern=None, under_pressure=False, counterpress=False, pass_cut_back=False,
                                   recovery_failure=False, related_events=[()] * len(rows))
    return add_derived_flags(ev)


def match_spells(match: dict, events: pd.DataFrame, players: pd.DataFrame, teams: dict[int, str]) -> pd.DataFrame:
    """Playing time from line-ups, substitutions and red cards (whole minutes)."""
    ends = events.groupby("period")["clock"].max()
    rows = []
    for team_id, side in ((int(k), v) for k, v in match["teamsData"].items()):
        f = side["formation"]
        on = {p["playerId"]: 0.0 for p in f["lineup"]}
        off = {p["playerId"]: float(p["redCards"]) for p in f["lineup"] + f["bench"] if int(p["redCards"] or 0)}
        for s in f["substitutions"] if isinstance(f["substitutions"], list) else []:
            on[s["playerIn"]] = float(s["minute"])
            off[s["playerOut"]] = float(s["minute"])
        for pid, start in on.items():
            for period, first in ((1, 0.0), (2, 45.0)):
                # A change in minute 45 or later belongs to the second half.
                a = max(start, first)
                b = min(off.get(pid, 999.0), ends[period]) if period == 2 or off.get(pid, 999.0) < 45 else ends[period]
                if pid in players.index and b > a and not (period == 1 and start >= 45):
                    rows.append({"match_id": match["wyId"], "team_id": team_id, "team": teams.get(team_id),
                                 "player_id": pid, "player": players.at[pid, "Player"], "role_group": players.at[pid, "role"],
                                 "period": period, "start_clock": a, "end_clock": b, "minutes": b - a, "started": start == 0})
    return pd.DataFrame(rows)


def add_positions(players: pd.DataFrame, tm: pd.DataFrame) -> pd.DataFrame:
    """Role and familiar name per player (Player, Known, Birthday, Born) from Transfermarkt.

    Same birthday and the most name parts in common; a tie is no match. Birth
    year and name alone once turned Lyon's right-back Rafael into a striker, so
    ``match_roles`` only fills in where no birthday fits.
    """
    def parts(name):
        return {w for w in name_key(name).split() if len(w) > 2}  # not "da", "el"

    born_on: dict[str, list[tuple[set, str, str]]] = {}
    for name, day, position in zip(tm["name"], tm["date_of_birth"].astype(str).str[:10], tm["sub_position"]):
        born_on.setdefault(day, []).append((parts(name), name, ROLES.get(position)))

    def find(row):
        mine = parts(f"{row.Player} {row.Known}")
        found = sorted(((len(mine & p), name, role) for p, name, role in born_on.get(row.Birthday, []) if mine & p), key=lambda f: -f[0])
        return found[0][1:] if found and (len(found) == 1 or found[0][0] > found[1][0]) else (row.Player, None)

    found = pd.DataFrame([find(r) for r in players.itertuples()], index=players.index, columns=["Player", "role"])
    backup = match_roles(players, tm).fillna(match_roles(players.assign(Player=players["Known"]), tm))
    return players.assign(Player=found["Player"], role=found["role"].fillna(backup))


def load_league(country: str) -> tuple[list[tuple[dict, list[dict]]], pd.DataFrame, dict[int, str], list[Path]]:
    """(match, raw events) pairs, players with roles, team names and the files used."""
    folder = data_root() / "raw" / "wyscout"
    for name, article in ARTICLES.items():
        if not (folder / name).exists():
            download(f"https://ndownloader.figshare.com/files/{article}", folder / name, folder / "provenance.jsonl",
                     source="wyscout-open", ref="v1", licence=LICENCE)
    tm = data_root() / "raw" / "league" / SEASON / "transfermarkt.csv"
    if not tm.exists():
        download(FILES[tm.name][0], tm, tm.parent / "provenance.jsonl", source="league-season", ref=SEASON, licence=FILES[tm.name][1])

    def read(archive, kind):
        with zipfile.ZipFile(folder / archive) as z:
            return json.loads(z.read(f"{kind}_{country}.json"))

    def text(s):  # names are escaped twice in the source
        return s.encode("ascii", "backslashreplace").decode("unicode_escape")

    raw = json.loads((folder / "players.json").read_text())
    players = pd.DataFrame({"Player": [text(f"{p['firstName']} {p['lastName']}").strip() for p in raw],
                            "Known": [text(p["shortName"]) for p in raw],  # "Neymar", "Dante"
                            "Birthday": [p["birthDate"] for p in raw],
                            "Born": [int(p["birthDate"][:4]) if p["birthDate"] else np.nan for p in raw]},
                           index=[p["wyId"] for p in raw])
    players = add_positions(players, pd.read_csv(tm))
    players["role"] = players["role"].where([p["role"]["code2"] != "GK" for p in raw], "GK")
    teams = {t["wyId"]: text(t["name"]) for t in json.loads((folder / "teams.json").read_text())}
    by_match: dict[int, list[dict]] = {}
    for e in read("events.zip", "events"):
        by_match.setdefault(e["matchId"], []).append(e)
    matches = sorted(read("matches.zip", "matches"), key=lambda m: m["dateutc"])
    return [(m, by_match[m["wyId"]]) for m in matches], players, teams, [folder / n for n in ARTICLES] + [tm]


FRENCH_OVERSEAS = {"GLP", "GUF", "MTQ", "MYT", "NCL", "PYF", "REU"}


def nations() -> dict[int, str]:
    """Player id -> national team where Wyscout lists one, else country of birth.

    Neither is nationality: many players born in France play for another country
    that is not listed. The passport field is worse (Mbappé Cameroonian, Gradel French).
    """
    folder = data_root() / "raw" / "wyscout"
    teams = {t["wyId"]: t["area"]["alpha3code"] for t in json.loads((folder / "teams.json").read_text()) if t["type"] == "national"}
    found = {p["wyId"]: teams.get(p["currentNationalTeamId"]) or p["birthArea"].get("alpha3code")
             for p in json.loads((folder / "players.json").read_text())}
    return {i: "FRA" if code in FRENCH_OVERSEAS else code for i, code in found.items()}


def _match_counts(pair, players, teams) -> tuple[pd.DataFrame, list[str]]:
    match, raw = pair
    ev = match_events(raw, teams)
    spells = match_spells(match, ev, players, teams)
    windows = pd.DataFrame({"period": [1, 2], "type": "Half End", "clock": ev.groupby("period")["clock"].max().to_numpy()})
    quality = [f"match {match['wyId']} {r.team}: {r.minutes:.0f} player-minutes > {r.max_allowed:.0f}"
               for r in team_minutes_check(spells, windows, tolerance=5.0).itertuples()]
    counts = player_match_counts(ev, spells).assign(match_date=match["dateutc"][:10])
    counts[NOT_RECORDED] = np.nan
    return counts, quality


def build_counts(country: str, workers: int = 4) -> tuple[pd.DataFrame, list[dict], list[str]]:
    """Same output as ``pipeline.build_counts``."""
    if country not in LEAGUES:
        raise ValueError(f"Unknown Wyscout league {country!r}; choose from {', '.join(LEAGUES)}")
    pairs, players, teams, files = load_league(country)
    with ProcessPoolExecutor(workers, mp_context=get_context("spawn")) as pool:
        done = list(pool.map(_match_counts, pairs, repeat(players), repeat(teams), chunksize=10))
    return (pd.concat([c for c, _ in done], ignore_index=True),
            [{"file": f.name, "sha256": file_sha256(f)} for f in files], [w for _, q in done for w in q])
