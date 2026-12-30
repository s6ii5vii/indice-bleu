import json

import numpy as np
import pandas as pd
import pytest

from helpers import TEAM_A, TEAM_B, ev, lineup, spell
from indice_bleu.cli import main
from indice_bleu.events import flatten_events
from indice_bleu.metrics import COUNT_COLUMNS, aggregate, player_match_counts
from indice_bleu.minutes import player_spells
from indice_bleu.pipeline import build, load_counts
from indice_bleu.wyscout import add_positions, match_events, match_spells


def _raw_match():
    def xi(team, pid):
        return ev("Starting XI", team, idx=0, tactics={"lineup": [{"player": {"id": pid}}]})

    events = [
        xi(TEAM_A, 1), xi(TEAM_B, 2),
        ev("Pass", TEAM_A, 1, minute=1, loc=[60, 40], sub={"end_location": [70, 40]}),
        ev("Pass", TEAM_B, 2, minute=2, loc=[60, 40], sub={"end_location": [70, 40]}),
        ev("Ball Recovery", TEAM_A, 1, minute=3, loc=[60, 40]),
        ev("Ball Recovery", TEAM_A, 1, minute=4, loc=[60, 40], sub={"recovery_failure": True}),
        ev("Half End", minute=45), ev("Half End", period=2, minute=90),
    ]
    wing = [spell("Left Wing", "00:00", None, 1, None)]
    return events, [lineup(TEAM_A, [(1, wing)]), lineup(TEAM_B, [(2, wing)])]


def test_failed_recoveries_are_not_credited():
    raw, lineups = _raw_match()
    events = flatten_events(raw, 1)
    counts = player_match_counts(events, player_spells(lineups, events, 1)).set_index("player_id")
    assert counts.loc[1, "recoveries_padj"] == pytest.approx(1.0)  # equal pass share: factor 1


def test_build_reads_and_writes_under_data_root(tmp_path, monkeypatch):
    monkeypatch.setenv("INDICE_BLEU_DATA", str(tmp_path / "store"))
    monkeypatch.chdir(tmp_path)
    raw, lineups = _raw_match()
    files = {"matches/9/9.json": [{"match_id": 1, "match_date": "2024-01-01"}],
             "events/1.json": raw, "lineups/1.json": lineups}
    for rel, body in files.items():  # pre-filled cache: no network
        path = tmp_path / "store/raw/statsbomb/master" / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(body))
    out = build(9, 9, progress=None)
    assert out == tmp_path / "store/derived/9_9"
    assert not (tmp_path / "data").exists()
    assert len(load_counts(9, 9)) == 2
    manifest = json.loads((out / "manifest.json").read_text())
    assert manifest["matches"] == 1 and len(manifest["inputs"]) == 2


def test_missing_build_gives_actionable_error(tmp_path, monkeypatch):
    monkeypatch.setenv("INDICE_BLEU_DATA", str(tmp_path))
    with pytest.raises(SystemExit, match="indice-bleu build 1 2"):
        main(["profile", "1", "2", "Anyone"])


def _wy(n, team, player, name, sub, start, end, *tags, sec=None, period="1H"):
    return {"id": n, "matchId": 1, "teamId": team, "playerId": player, "eventName": name, "subEventName": sub,
            "matchPeriod": period, "eventSec": float(n if sec is None else sec), "tags": [{"id": t} for t in tags],
            "positions": [{"x": start[0], "y": start[1]}, {"x": end[0], "y": end[1]}]}


def test_wyscout_events_map_to_the_canonical_table():
    raw = [
        _wy(1, 1, 10, "Pass", "Simple pass", (50, 50), (60, 50), 1802),
        _wy(2, 2, 20, "Pass", "Simple pass", (40, 50), (70, 50), 1801),  # wins it and keeps it
        _wy(3, 2, 21, "Pass", "Smart pass", (70, 50), (90, 50), 1801, 901),
        _wy(4, 2, 22, "Shot", "Shot", (90, 50), (0, 0), 101, 1801),
        _wy(5, 1, 10, "Pass", "Simple pass", (50, 50), (55, 50), 1801, sec=1, period="2H"),
        _wy(6, 1, 11, "Shot", "Shot", (75, 50), (100, 100), 1802, sec=2, period="2H"),
        _wy(7, 2, 20, "Free Kick", "Penalty", (89, 50), (0, 0), 101, sec=3, period="2H"),
    ]
    ev = match_events(raw, {1: "Alpha", 2: "Beta"})
    assert ev.loc[ev["type"].eq("Ball Recovery"), "player_id"].tolist() == [20]
    receipts = ev[ev["type"].eq("Ball Receipt*")]
    assert receipts["player_id"].tolist() == [21, 22, 11] and receipts["start_in_box"].tolist() == [False, True, False]
    shots = ev[ev["type"].eq("Shot")].set_index("player_id")
    assert shots.loc[22, "shot_xg"] > shots.loc[11, "shot_xg"] > 0 and shots["is_penalty"].tolist() == [False, False, True]
    xa = ev.dropna(subset=["pass_xa"]).set_index("player_id")["pass_xa"]
    assert xa.to_dict() == {21: shots.loc[22, "shot_xg"], 10: shots.loc[11, "shot_xg"]}

    side = lambda xi, subs, red: {"formation": {"substitutions": subs, "bench": [{"playerId": 12, "redCards": "0"}],
                                                "lineup": [{"playerId": p, "redCards": red} for p in xi]}}
    match = {"wyId": 1, "teamsData": {"1": side([10, 11], [{"playerIn": 12, "playerOut": 10, "minute": 60}], "0"),
                                      "2": side([20], [], "70")}}
    players = pd.DataFrame({"Player": list("abcd"), "role": "W"}, index=[10, 11, 12, 20])
    clock = pd.DataFrame({"period": [1, 2], "clock": [46.0, 94.0]})
    minutes = match_spells(match, clock, players, {}).groupby("player_id")["minutes"].sum()
    assert minutes.to_dict() == {10: 61.0, 11: 95.0, 12: 34.0, 20: 71.0}


def test_counts_a_provider_never_records_stay_missing():
    counts = pd.DataFrame({**dict.fromkeys(COUNT_COLUMNS, 1.0), "pressures": np.nan, "player_id": [1, 1], "player": "A",
                           "team": "T", "role_group": "W", "minutes": 90.0, "match_id": [1, 2], "started": True})
    agg = aggregate(counts)
    assert np.isnan(agg.loc[0, "pressures"]) and agg.loc[0, "np_xg"] == 2


def test_wyscout_positions_come_from_the_player_born_that_day_not_a_namesake():
    tm = pd.DataFrame({"name": ["Rafael", "Rafael da Silva", "Kylian Mbappé", "Jonny Evans"],
                       "date_of_birth": ["1990-07-09 00:00:00", "1990-10-08 00:00:00", "1998-12-20 00:00:00", "1988-01-03 00:00:00"],
                       "sub_position": ["Right-Back", "Centre-Forward", "Centre-Forward", "Centre-Back"]})
    players = pd.DataFrame({"Player": ["Rafael Pereira da Silva", "Kylian Mbappé Lottin", "Jonny Evans", "Someone Else"],
                            "Known": ["Rafael", "K. Mbappé", "J. Evans", "S. Else"],
                            "Birthday": ["1990-07-09", "1998-12-20", "1988-01-02", "1998-12-20"]})
    out = add_positions(players.assign(Born=players["Birthday"].str[:4].astype(int)), tm)
    assert out["role"].fillna("-").tolist() == ["FB", "ST", "CB", "-"]  # Evans: a day apart, found by name and year
    assert out["Player"].tolist() == ["Rafael", "Kylian Mbappé", "Jonny Evans", "Someone Else"]
