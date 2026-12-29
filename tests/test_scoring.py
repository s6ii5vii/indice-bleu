import numpy as np
import pandas as pd
import pytest

from indice_bleu.evaluation import learn_category_weights, predictive_validity, split_half_reliability
from indice_bleu.league import compare, match_roles, season_counts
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


def test_every_methodology_is_valid_and_published_ones_are_frozen():
    for version in ("v0.1", "v0.2", "v0.3", "v0.4"):
        method = Methodology.load(version)
        for names in (method.raw.get("metrics"), method.raw.get("season_total_metrics")):
            metrics = Methodology.from_dict({**method.raw, "metrics": names}).scored_metrics()
            _check_no_double_counting(metrics)
            assert all(m.status == "measured" and m.category != "context" for m in metrics)
    prints = {v: Methodology.load(v).fingerprint for v in ("v0.1", "v0.2", "v0.3", "v0.4")}
    assert prints == {"v0.1": "cb4c89565c83", "v0.2": "a6855f518c53", "v0.3": "5c819a038bee", "v0.4": "2363be2b9367"}
    v01 = Methodology.load("v0.1")
    assert len(v01.scored_metrics()) == 17
    xg = next(m for m in Methodology.load("v0.2").scored_metrics() if m.id == "np_xg_p90")
    assert xg.prior_strength == 690  # the config overrides the registry default


def test_double_counting_guard():
    with pytest.raises(ValueError):
        _check_no_double_counting([METRICS["np_xg_p90"], METRICS["np_shots_p90"]])


def test_scores_bounded_and_coverage_excludes_off_ball():
    res = score_players(_agg())
    s = res["scores"]
    assert s["indice_bleu"].between(0, 100).all()
    # winger weights: off_ball 0.15 is unmeasured -> coverage 0.85
    assert np.allclose(s["coverage"], 0.85, atol=1e-3)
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
    v02 = Methodology.load("v0.2")  # from v0.3 on, a metric's units also depend on its spread in other roles
    alone = score_players(a, v02)["scores"].set_index("player_id")["indice_bleu"]
    mixed = score_players(pd.concat([a, b], ignore_index=True), v02)["scores"].set_index("player_id")
    assert np.allclose(alone, mixed.loc[alone.index, "indice_bleu"])


def test_methodology_fingerprint_changes_with_weights():
    m1 = Methodology.load()
    raw = {**m1.raw, "min_minutes_peer": 999}
    assert Methodology.from_dict(raw).fingerprint != m1.fingerprint
    assert Methodology.load().fingerprint == m1.fingerprint


FBREF = ["Att", "Sh", "PKatt", "Gls", "PK", "Mis", "Dis", "npxG", "Att Pen", "xAG", "KP", "PPA", "PrgP", "TB", "PrgC",
         "CPA", "Att_stats_possession", "Succ", "Carries", "Recov", "TklW", "Int", "Lost", "PrgR", "onxG", "MP", "Starts"]


def _fbref(rows):
    return pd.DataFrame([{**dict.fromkeys(FBREF, 10.0), "PKatt": 0.0, "PK": 0.0, "Comp": "L", "Born": 2000.0, "Pos": "FW", "Min": 1000, **r}
                         for r in rows])


def _tm(*rows):
    return pd.DataFrame(rows, columns=["name", "sub_position", "date_of_birth"])


def test_role_match_needs_name_and_birth_year():
    tm = _tm(("Heung-min Son", "Left Winger", "1992-07-08"), ("Fabián Ruiz", "Central Midfield", "1996-04-03"),
             ("Vitinha", "Central Midfield", "2000-02-13"), ("Vitinha", "Centre-Forward", "2000-03-15"))
    players = pd.DataFrame({"Player": ["Son Heung-min", "Fabián Ruiz Peña", "Vitinha", "Fabian Ruiz"],
                            "Born": [1992, 1996, 2000, 1990]})
    # two Vitinhas born in 2000 are ambiguous; the last player has the wrong birth year
    assert match_roles(players, tm).tolist() == ["W", "CM", None, None]


def test_league_season_merges_clubs_and_keeps_missing_metrics_missing():
    fb = _fbref([{"Player": "A", "Squad": "X", "npxG": 2.0}, {"Player": "A", "Squad": "Y", "npxG": 3.0, "Min": 1500},
                 {"Player": "B", "Squad": "X", "Pos": "DF"}])
    tm = _tm(("A", "Left Winger", "2000-01-01"), ("B", "Right Midfield", "2000-01-01"))
    agg = season_counts(fb, tm).set_index("player")
    assert agg.loc["A", ["team", "minutes", "np_xg", "primary_role"]].tolist() == ["Y", 2500, 5.0, "W"]
    assert agg.loc["B", "primary_role"] == "FB"  # a wing-back, not a winger
    assert agg["pressures"].isna().all()
    raw = Methodology.load("v0.2").raw
    totals = Methodology.from_dict({**raw, "metrics": raw["season_total_metrics"]})
    scores = score_players(agg.reset_index(), totals)["scores"].set_index("player")
    # 3 of 4 progression and 3 of 5 defending metrics are measured, off-ball none
    assert scores.loc["A", "coverage"] == pytest.approx(0.25 + 0.25 + 0.25 * 3 / 4 + 0.10 * 3 / 5)


def test_team_adjustment_removes_what_team_dominance_explains():
    agg = _agg(40).assign(match_passes=1000.0, starts=10)
    agg["team_passes"] = np.linspace(350, 650, 40)
    for m in REGISTRY:  # every scored count rises with team dominance, plus noise
        if m.scored:
            sign = 1 if m.higher_is_better else -1
            agg[m.numerator] = agg[m.numerator] + sign * agg["team_passes"] / 5 + 200
    agg.loc[39, "player"] = "Dominant"
    s = compare(agg, ["Dominant"], draws=5)["scores"].iloc[0]
    assert s["indice_bleu"] > 70 and s["team_adjusted"] < s["indice_bleu"] - 10
    with pytest.raises(ValueError, match="No player matching"):
        compare(agg, ["Nobody"])
    with pytest.raises(ValueError, match="Below 5000 minutes"):
        compare(agg, ["Dominant"], min_minutes=5000)


def test_reliability_ignores_differences_between_roles():
    rng = np.random.default_rng(0)
    rows = [{**dict.fromkeys(COUNT_COLUMNS, 1.0), "player_id": p, "player": str(p), "team": "T", "started": True,
             "role_group": "W" if p < 30 else "CB", "match_id": m, "minutes": 90.0,
             "np_xg": (0.5 if p < 30 else 0.0) + rng.normal(0, 0.05),  # role level + noise, no player skill
             "xa": p / 60 + rng.normal(0, 0.05)}  # a real, stable player trait
            for p in range(60) for m in range(10)]
    r = split_half_reliability(pd.DataFrame(rows)).set_index("metric")["reliability"]
    assert r["np_xg_p90"] < 0.5 and r["xa_p90"] > 0.9


def test_v03_keeps_the_size_of_a_difference():
    agg = _agg(40).assign(box_receipts=1.0)  # no spread: leaves npxG as the only attacking metric
    agg["np_xg"] = np.linspace(4, 6, 40)
    far = agg.assign(np_xg=agg["np_xg"].where(agg["player_id"] < 39, 12.0))
    v03 = Methodology.load("v0.3")
    near, away = (score_players(a, v03)["scores"].set_index("player_id") for a in (agg, far))
    assert away.loc[39, "attacking"] == near.loc[39, "attacking"]  # best at npxG either way...
    assert away.loc[39, "value"] > near.loc[39, "value"]  # ...but worth more when far ahead
    assert near["value"].mean() == pytest.approx(0, abs=1e-9) and near["indice_bleu"].between(0, 100).all()


def _season(rng, n_teams=12, rounds=16):
    """Synthetic season in which only passing skill (xA) creates npxG."""
    skill = rng.normal(0, 1, n_teams * 5)
    rows = []
    for m in range(rounds * n_teams // 2):
        for t in rng.choice(n_teams, 2, replace=False):
            squad = range(t * 5, t * 5 + 5)
            made = sum(skill[p] for p in squad)
            for p in squad:
                rows.append({**dict.fromkeys(COUNT_COLUMNS, 1.0), "match_id": m, "match_date": f"{m:04d}",
                             "player_id": p, "player": str(p), "team_id": t, "team": str(t), "role_group": "W",
                             "started": True, "minutes": 90.0, "xa": 5 + skill[p] + rng.normal(0, 0.3),
                             "dribbles_won": rng.poisson(3), "np_xg": 1 + (made + rng.normal()) / 25, "np_goals": 0})
    return pd.DataFrame(rows)


def test_learned_weights_and_validity_find_what_drives_results():
    season = _season(np.random.default_rng(0))
    w = learn_category_weights([season], Methodology.load("v0.3"))
    assert min(w.values()) >= 0 and w["creativity"] > 3 * w["progression"]
    r = predictive_validity(season, draws=50).set_index("rating")["r_npxg"]
    assert r["v0.3"] > 0.5
