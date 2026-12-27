from helpers import TEAM_A, TEAM_B, ev
from indice_bleu.ball_state import annotate_ball_state, control_changes
from indice_bleu.events import flatten_events


def _df(raw):
    return annotate_ball_state(flatten_events(raw, 1))


def test_duel_resolved_to_team_that_next_controls_the_ball():
    raw = [
        ev("Pass", TEAM_A, 1, second=0, loc=[60, 40], sub={"end_location": [50, 40], "type": {"name": "Kick Off"}}),
        ev("Ball Receipt*", TEAM_A, 2, second=1, loc=[50, 40]),
        ev("Carry", TEAM_A, 2, second=2, loc=[50, 40], sub={"end_location": [55, 40]}),
        ev("Duel", TEAM_B, 5, second=3, loc=[65, 40]),
        ev("Carry", TEAM_B, 5, second=4, loc=[65, 40], sub={"end_location": [70, 40]}),
    ]
    df = _df(raw)
    duel = df.loc[df["type"].eq("Duel")].iloc[0]
    assert duel["control_state"] == "contested_resolved" and duel["control_team_id"] == 2
    ch = control_changes(df)
    assert len(ch) == 1 and ch.iloc[0]["to_team_id"] == 2 and ch.iloc[0]["via_contest"]


def test_ball_out_is_dead_until_restart():
    raw = [
        ev("Pass", TEAM_A, 1, second=0, loc=[60, 40], sub={"end_location": [50, 40], "type": {"name": "Kick Off"}}),
        ev("Pass", TEAM_A, 2, second=3, loc=[50, 40], sub={"end_location": [60, 80], "outcome": {"name": "Out"}}),
        ev("Pressure", TEAM_B, 6, second=4, loc=[60, 70]),
        ev("Pass", TEAM_B, 7, second=20, loc=[60, 0], sub={"end_location": [65, 10], "type": {"name": "Throw-in"}}),
    ]
    df = _df(raw)
    assert df.loc[df["type"].eq("Pressure"), "control_state"].item() == "dead"
    assert not df.loc[df["type"].eq("Pressure"), "in_play"].item()
    throw = df.loc[df["subtype"].eq("Throw-in")].iloc[0]
    assert throw["ball_class"] == "restart" and throw["in_play"]
    # a restart after a dead ball is not an open-play turnover
    assert control_changes(df).empty


def test_unresolved_contest_stays_unknown():
    raw = [
        ev("Pass", TEAM_A, 1, second=0, loc=[60, 40], sub={"end_location": [50, 40], "type": {"name": "Kick Off"}}),
        ev("50/50", TEAM_A, 2, second=2, loc=[60, 40]),
        ev("Carry", TEAM_B, 5, second=30, loc=[60, 40], sub={"end_location": [62, 40]}),  # 28 s later
    ]
    df = _df(raw)
    assert df.loc[df["type"].eq("50/50"), "control_state"].item() == "unknown"


def test_foul_with_advantage_keeps_play_live():
    raw = [
        ev("Pass", TEAM_A, 1, second=0, loc=[60, 40], sub={"end_location": [50, 40], "type": {"name": "Kick Off"}}),
        ev("Foul Committed", TEAM_B, 5, second=2, loc=[50, 40], sub={"advantage": True}),
        ev("Carry", TEAM_A, 1, second=3, loc=[50, 40], sub={"end_location": [55, 40]}),
    ]
    df = _df(raw)
    assert df["in_play"].all()


def test_events_logged_after_ball_goes_dead_do_not_revive_play():
    kick_off = {"end_location": [50, 40], "type": {"name": "Kick Off"}}
    raw = [
        ev("Pass", TEAM_A, 1, second=0, loc=[60, 40], sub=kick_off),
        ev("Pass", TEAM_A, 2, second=3, loc=[50, 40], sub={"end_location": [60, 80], "outcome": {"name": "Out"}}),
        ev("Ball Receipt*", TEAM_A, 3, second=4, loc=[60, 80], sub={"outcome": {"name": "Incomplete"}},
           subkey="ball_receipt"),
        ev("Pass", TEAM_A, 2, second=20, loc=[60, 0], sub={"end_location": [100, 40], "type": {"name": "Throw-in"}}),
        ev("Shot", TEAM_A, 3, second=22, loc=[105, 40], sub={"statsbomb_xg": 0.2, "outcome": {"name": "Goal"}}),
        ev("Goal Keeper", TEAM_B, 9, second=22, loc=[1, 40], sub={"type": {"name": "Goal Conceded"}},
           subkey="goalkeeper"),
        ev("Pressure", TEAM_B, 6, second=23, loc=[60, 70]),
        ev("Pass", TEAM_B, 7, second=60, loc=[60, 40], sub=kick_off),
    ]
    df = _df(raw)
    assert df["in_play"].tolist() == [True, True, False, True, True, False, False, True]
    assert (df.loc[~df["in_play"], "control_state"] == "dead").all()
    assert control_changes(df).empty


def test_failed_recovery_is_contested_not_controlled():
    raw = [ev("Ball Recovery", TEAM_A, 1, loc=[60, 40], sub={"recovery_failure": True}),
           ev("Ball Recovery", TEAM_A, 1, loc=[60, 40])]
    assert _df(raw)["ball_class"].tolist() == ["contested", "controlled"]
