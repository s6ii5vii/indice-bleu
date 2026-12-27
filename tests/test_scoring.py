import numpy as np
import pandas as pd
import pytest

from indice_bleu.metrics import COUNT_COLUMNS, METRICS, REGISTRY
from indice_bleu.scoring import Methodology, _check_no_double_counting, score_players


def _agg(n=20, seed=1):
    rng = np.random.default_rng(seed)
    rows = []
    for i in range(n):
        minutes = 900.0
        row = {"player_id": i, "player": f"W{i}", "team": "T", "primary_role": "W",
               "minutes": minutes, "matches": 10}
        for c in COUNT_COLUMNS:
            row[c] = float(rng.poisson(20))
        rows.append(row)
    return pd.DataFrame(rows)


def test_registry_is_consistent():
    for m in REGISTRY:
        if m.status == "measured":
            assert m.numerator in COUNT_COLUMNS, m.id
            assert m.denominator == "p90" or m.denominator in COUNT_COLUMNS, m.id
        else:
            assert not m.scored, f"{m.id} is not measured and must not be scored"
    assert not any(m.scored for m in REGISTRY if m.category == "context")
    _check_no_double_counting([m for m in REGISTRY if m.scored])


def test_double_counting_guard():
    with pytest.raises(ValueError):
        _check_no_double_counting([METRICS["np_xg_p90"], METRICS["np_shots_p90"]])


def test_scores_bounded_and_coverage_excludes_off_ball():
    res = score_players(_agg())
    s = res["scores"]
    assert s["indice_bleu"].between(0, 100).all()
    # winger weights: off_ball 0.15 is unmeasured -> coverage 0.85
    assert np.allclose(s["coverage"], 0.85)
    assert s["off_ball"].isna().all()


def test_lower_is_better_metric_is_inverted():
    agg = _agg()
    agg.loc[0, "turnovers"] = 0.0
    agg.loc[1, "turnovers"] = 200.0
    m = score_players(agg)["metrics"].query("metric == 'turnover_rate'").set_index("player_id")
    assert m.loc[0, "percentile"] > 90 and m.loc[1, "percentile"] < 10


def test_small_sample_is_shrunk_toward_peer_mean():
    agg = _agg()
    agg["np_xg"] = 3.0  # realistic peers: 0.3 npxG/90
    cameo = {**agg.iloc[0].to_dict(), "player_id": 99, "player": "Cameo", "minutes": 60.0}
    cameo.update({c: 0.0 for c in COUNT_COLUMNS})
    cameo["np_xg"] = 2.0  # absurd 3.0 npxG/90 from one hour of football
    agg = pd.concat([agg, pd.DataFrame([cameo])], ignore_index=True)
    m = score_players(agg)["metrics"].query("metric == 'np_xg_p90' and player_id == 99").iloc[0]
    assert m["raw"] == pytest.approx(3.0)
    assert m["prior"] < m["shrunk"] < m["raw"]
    assert m["shrunk"] < 0.5 * m["raw"]
    s = score_players(agg)["scores"].set_index("player_id").loc[99]
    assert not s["in_peer_pool"] and s["reliability_label"] == "very low"


def test_peers_are_role_specific():
    a = _agg()
    b = _agg(seed=2).assign(primary_role="CB", player_id=lambda d: d["player_id"] + 100)
    b["pressures_padj"] *= 10  # centre-backs differ, must not affect winger percentiles
    alone = score_players(a)["scores"].set_index("player_id")["indice_bleu"]
    mixed = score_players(pd.concat([a, b], ignore_index=True))["scores"].set_index("player_id")
    assert np.allclose(alone, mixed.loc[alone.index, "indice_bleu"])


def test_methodology_fingerprint_changes_with_weights():
    m1 = Methodology.load()
    raw = {**m1.raw, "min_minutes_peer": 999}
    assert Methodology.from_dict(raw).fingerprint != m1.fingerprint
    assert Methodology.load().fingerprint == m1.fingerprint
