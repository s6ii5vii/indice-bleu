import json

import pytest

from helpers import TEAM_A, TEAM_B, ev, lineup, spell
from indice_bleu.cli import main
from indice_bleu.events import flatten_events
from indice_bleu.metrics import player_match_counts
from indice_bleu.minutes import player_spells
from indice_bleu.pipeline import build, load_counts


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
