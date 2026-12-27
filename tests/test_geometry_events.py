import numpy as np

from helpers import ev
from indice_bleu.events import flatten_events
from indice_bleu.geometry import in_box, is_progressive
from indice_bleu.value import fit_grid, location_value


def test_progressive_requires_closer_and_forward():
    # 60 -> 90 yards along the centre line: distance 60 -> 30, forward 30
    assert is_progressive(60, 40, 90, 40)
    # backwards pass is never progressive
    assert not is_progressive(60, 40, 50, 40)
    # tiny 3-yard touch near goal: 25% closer but < 5 yd forward
    assert not is_progressive(112, 40, 115, 40)
    # lateral switch: no closer to goal
    assert not is_progressive(60, 10, 62, 70)


def test_box_bounds():
    assert in_box(110, 40) and not in_box(101.9, 40) and not in_box(110, 17)


def test_flatten_pass_completion_xa_and_penalty_exclusion():
    raw = [
        ev("Pass", player=7, loc=[90, 30], sub={"end_location": [105, 40], "assisted_shot_id": "s1",
                                                 "shot_assist": True}, id="p1"),
        ev("Shot", player=9, loc=[105, 40], sub={"statsbomb_xg": 0.3, "outcome": {"name": "Saved"}}, id="s1"),
        ev("Pass", player=7, loc=[50, 40], sub={"end_location": [60, 40], "outcome": {"name": "Incomplete"}}),
        ev("Shot", player=9, loc=[108, 40], sub={"statsbomb_xg": 0.78, "type": {"name": "Penalty"},
                                                  "outcome": {"name": "Goal"}}, id="s2"),
    ]
    df = flatten_events(raw, match_id=1)
    p1 = df.loc[df["event_id"] == "p1"].iloc[0]
    assert p1["pass_complete"] and p1["end_in_box"] and np.isclose(p1["pass_xa"], 0.3)
    assert df.loc[df["type"].eq("Pass"), "pass_complete"].tolist() == [True, False]
    assert df.loc[df["event_id"] == "s2", "is_penalty"].item()


def test_set_piece_pass_is_not_progressive():
    raw = [ev("Pass", player=7, loc=[60, 40], sub={"end_location": [100, 40], "type": {"name": "Free Kick"}})]
    df = flatten_events(raw, 1)
    assert df["is_set_piece_pass"].item() and not df["is_progressive"].item()


def test_location_value_is_symmetric_and_peaks_at_goal():
    assert np.isclose(location_value(90, 20), location_value(90, 60))
    assert location_value(115, 40) > location_value(100, 40) > location_value(60, 40)
    assert np.isnan(location_value(np.nan, 40))


def test_value_added_credits_completed_open_play_moves_only():
    move = {"end_location": [105, 40]}
    df = flatten_events([
        ev("Pass", player=7, loc=[80, 40], sub=move),
        ev("Carry", player=7, loc=[105, 40], sub={"end_location": [80, 40]}),
        ev("Pass", player=7, loc=[80, 40], sub={**move, "outcome": {"name": "Incomplete"}}),
        ev("Pass", player=7, loc=[80, 40], sub={**move, "type": {"name": "Free Kick"}}),
    ], match_id=1)
    gain = float(location_value(105, 40) - location_value(80, 40))
    assert np.allclose(df["value_added"], [gain, -gain, 0, 0])


def test_grid_is_the_chance_quality_still_to_come_in_the_possession():
    df = flatten_events([
        ev("Pass", player=7, loc=[80, 40], sub={"end_location": [110, 40]}),
        ev("Shot", player=9, loc=[110, 40], sub={"statsbomb_xg": 0.3, "outcome": {"name": "Saved"}}),
        ev("Pass", player=9, loc=[80, 40], sub={"end_location": [70, 40]}),  # after the shot: nothing to come
    ], match_id=1)
    grid = fit_grid(df)
    assert np.isclose(grid[14, 5], 0.3) and np.isclose(grid[10, 5], 0.15)
