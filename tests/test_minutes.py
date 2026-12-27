import pytest

from helpers import TEAM_A, TEAM_B, ev, lineup, spell
from indice_bleu.events import flatten_events
from indice_bleu.minutes import player_spells, team_minutes_check


def _xi(team, ids):
    return ev("Starting XI", team, period=1, idx=0, tactics={"lineup": [{"player": {"id": i}} for i in ids]})


def _match(extra=(), extra_time=False):
    raw = [_xi(TEAM_A, [10, 12]), ev("Half End", period=1, minute=47, second=0),
           ev("Half End", period=2, minute=94, second=0)]
    if extra_time:
        raw += [ev("Half End", period=3, minute=106), ev("Half End", period=4, minute=121),
                ev("Shot", period=5, minute=121)]
    return flatten_events(raw + list(extra), 1)


def _sub(off, on, period, minute, team=TEAM_A):
    return ev("Substitution", team, off, period=period, minute=minute,
              sub={"replacement": {"id": on, "name": f"P{on}"}})


LINEUP = [lineup(TEAM_A, [(10, [spell("Left Wing", "00:00", "60:00", 1, 2)]),
                          (11, [spell("Center Forward", "60:00", None, 2, None, start="Substitution - On")]),
                          (12, [spell("Left Back", "00:00", None, 1, None)])])]


def test_spell_across_half_time_counts_first_half_stoppage():
    sp = player_spells(LINEUP, _match([_sub(10, 11, 2, 60)]), 1).groupby("player_id")["minutes"].sum()
    # 47 (full first half incl. 2 min stoppage) + 15 (45:00 -> 60:00)
    assert sp[10] == pytest.approx(62.0)
    assert sp[11] == pytest.approx(34.0)
    assert sp[12] == pytest.approx(47 + 49)


def test_position_comes_from_lineup_spell():
    sp = player_spells(LINEUP, _match([_sub(10, 11, 2, 60)]), 1)
    assert set(sp.loc[sp.player_id == 11, "role_group"]) == {"ST"}
    assert set(sp.loc[sp.player_id == 12, "role_group"]) == {"FB"}


def test_red_card_ends_playing_time():
    red = ev("Foul Committed", TEAM_A, 12, period=1, minute=30, sub={"card": {"name": "Red Card"}})
    sp = player_spells(LINEUP, _match([red]), 1).groupby("player_id")["minutes"].sum()
    assert sp[12] == pytest.approx(30.0)


def test_shootout_is_not_playing_time():
    sp = player_spells(LINEUP, _match(extra_time=True), 1)
    assert set(sp["period"]) == {1, 2, 3, 4}
    assert sp.loc[sp.player_id == 12, "minutes"].sum() == pytest.approx(47 + 49 + 16 + 16)


def test_unused_substitute_has_no_rows():
    lu = [lineup(TEAM_B, [(20, [])])]
    assert player_spells(lu, _match(), 1).query("player_id == 20").empty


def test_corrupt_provider_spells_do_not_inflate_minutes():
    # Pattern observed in StatsBomb Euro 2024 extra-time lineups: a backwards
    # spell and an open-ended duplicate after the player was substituted.
    spells = [spell("Right Back", "00:00", "116:53", 1, 4),
              spell("Right Back", "116:53", "64:39", 4, 2),
              spell("Right Back", "64:39", None, 2, None)]
    lu = [lineup(TEAM_A, [(10, spells), (12, [])])]
    events = _match([_sub(10, 13, 4, 116)], extra_time=True)
    sp = player_spells(lu, events, 1)
    assert sp.loc[sp.player_id == 10, "minutes"].sum() == pytest.approx(47 + 49 + 16 + 11)
    assert set(sp.loc[sp.player_id == 10, "position"]) == {"Right Back"}
    assert team_minutes_check(sp, events).empty


def test_player_off_without_replacement_stops_the_clock():
    off = ev("Player Off", TEAM_A, 12, period=2, minute=80)
    sp = player_spells(LINEUP, _match([off]), 1)
    assert sp.loc[sp.player_id == 12, "minutes"].sum() == pytest.approx(47 + 35)


def test_player_returning_after_treatment_resumes():
    events = _match([ev("Player Off", TEAM_A, 12, period=1, minute=30),
                     ev("Player On", TEAM_A, 12, period=1, minute=34)])
    sp = player_spells(LINEUP, events, 1)
    assert sp.loc[sp.player_id == 12, "minutes"].sum() == pytest.approx(47 + 49 - 4)
    assert set(sp.loc[sp.player_id == 12, "position"]) == {"Left Back"}
