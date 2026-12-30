"""Tests of whether the score means anything (see docs/methodology.md).

* ``split_half_reliability`` – is a metric a stable player trait or noise?
* ``redundancy`` – are two scored metrics measuring the same thing?
* ``weight_sensitivity`` – do conclusions survive plausible weight changes?
* ``predictive_validity`` – do the ratings say anything about matches not yet seen?

``learn_category_weights`` is how the optional v0.3 weights were obtained; v0.4 weighs categories equally.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .metrics import METRICS, aggregate, metric_num_den
from .scoring import Methodology, headline_from_categories, peer_percentile, score_players


def split_half_reliability(counts: pd.DataFrame, min_minutes_half: float = 180.0,
                           method: Methodology | None = None) -> pd.DataFrame:
    """Odd vs even matches per player; Spearman-Brown corrected correlation.

    Correlations are taken *within* roles (each role's mean removed), because
    scores compare players with role peers. Pooling roles would credit a
    metric for merely telling centre-backs from wingers. ``prior_strength`` is
    the shrinkage this implies, in minutes or denominator units.
    """
    scored = {m.id for m in (method or Methodology.load()).scored_metrics()}
    counts = counts.sort_values(["player_id", "match_id"]).copy()
    counts["half"] = counts.groupby("player_id").cumcount() % 2
    a = aggregate(counts[counts["half"] == 0]).set_index("player_id")
    b = aggregate(counts[counts["half"] == 1]).set_index("player_id")
    role = aggregate(counts).set_index("player_id")["primary_role"]
    ids = a.index.intersection(b.index)
    ids = ids[(a.loc[ids, "minutes"] >= min_minutes_half) & (b.loc[ids, "minutes"] >= min_minutes_half)
              & role[ids].ne("GK")]
    rows = []
    for m in METRICS.values():
        if m.status != "measured":
            continue
        (na, da), (nb, db) = metric_num_den(a.loc[ids], m), metric_num_den(b.loc[ids], m)
        rates = pd.DataFrame({"a": na / da, "b": nb / db}).replace([np.inf, -np.inf], np.nan).dropna()
        r = np.nan
        if len(rates) >= 10:
            within = rates - rates.groupby(role[rates.index]).transform("mean")
            r = within["a"].corr(within["b"])
        size = pd.concat([da, db]).mean() * (90 if m.denominator == "p90" else 1)
        rows.append({"metric": m.id, "scored": m.id in scored, "players": len(rates), "r_half": r,
                     "reliability": 2 * r / (1 + r) if r > -1 else np.nan,
                     "prior_strength": size * (1 - r) / r if r > 0 else np.nan})
    return pd.DataFrame(rows).sort_values("reliability", ascending=False)


def redundancy(result: dict, role: str | None = None, threshold: float = 0.8,
               min_players: int = 20) -> pd.DataFrame:
    """Pairwise Spearman correlation of shrunk scored metrics among pool players.

    With fewer than ``min_players`` the correlations are not interpretable
    and an empty frame is returned (``attrs['n']`` holds the pool size).
    Pass ``role=None`` to pool all outfield roles (note: role differences
    then inflate correlations between e.g. attacking and defending metrics).
    """
    scores = result["scores"]
    sel = scores["in_peer_pool"] & scores["primary_role"].ne("GK")
    if role:
        sel &= scores["primary_role"].eq(role)
    pool = scores.loc[sel, "player_id"]
    if len(pool) < min_players:
        out = pd.DataFrame(columns=["a", "b", "rho", "flag"])
        out.attrs["n"] = len(pool)
        return out
    wide = (result["metrics"].loc[lambda d: d["player_id"].isin(pool)]
            .pivot(index="player_id", columns="metric", values="shrunk"))
    corr = wide.rank().corr()
    rows = []
    cols = list(corr.columns)
    for i, x in enumerate(cols):
        for y in cols[i + 1:]:
            rows.append({"a": x, "b": y, "rho": corr.loc[x, y], "flag": abs(corr.loc[x, y]) >= threshold})
    out = pd.DataFrame(rows).sort_values("rho", key=np.abs, ascending=False)
    out.attrs["n"] = len(pool)
    return out


def weight_sensitivity(agg: pd.DataFrame, method: Methodology | None = None, draws: int = 200,
                       concentration: float = 20.0, seed: int = 0) -> pd.DataFrame:
    """Re-score under Dirichlet-perturbed category weights.

    Category scores do not depend on category weights, so they are computed
    once and only the headline is re-weighted. Returns, per player, the
    5th-95th percentile of the headline and of the within-role rank among
    peer-pool players across draws. Wide intervals mean the conclusion
    depends on our weighting opinion rather than on the data.
    """
    method = method or Methodology.load()
    rng = np.random.default_rng(seed)
    result = score_players(agg, method)
    base = result["scores"].set_index("player_id")
    role, pool = base["primary_role"], base["in_peer_pool"]
    headlines, ranks = [], []
    for _ in range(draws):
        cw = {}
        for r, w in method.category_weights.items():
            alpha = np.array(list(w.values())) / sum(w.values()) * concentration
            cw[r] = dict(zip(w, rng.dirichlet(alpha)))
        h, _ = headline_from_categories(result["categories"], cw)
        ranks.append(h.where(pool).groupby(role).rank(ascending=False))
        headlines.append(peer_percentile(h.to_frame("h"), role, pool)["h"] if method.uses_size else h)
    H, R = pd.concat(headlines, axis=1), pd.concat(ranks, axis=1)
    out = base[["player", "primary_role", "minutes", "in_peer_pool", "indice_bleu"]].copy()
    out["score_p05"], out["score_p95"] = H.quantile(0.05, axis=1), H.quantile(0.95, axis=1)
    out["rank_p05"], out["rank_p95"] = R.quantile(0.05, axis=1), R.quantile(0.95, axis=1)
    return out.reset_index()


def _match_halves(counts: pd.DataFrame):
    ids = counts.drop_duplicates("match_id").sort_values(["match_date", "match_id"])["match_id"]
    return [(set(ids[::2]), set(ids[1::2])), (set(ids[1::2]), set(ids[::2]))]


def match_differences(counts: pd.DataFrame, rate) -> pd.DataFrame:
    """Per match: actual npxG and goal difference, and that of the line-ups' ratings.

    ``rate(aggregated counts)`` returns a frame of ratings per 90 by player_id.
    It only sees the half of the matches that is not being predicted.
    """
    out = []
    for known, unseen in _match_halves(counts):
        ratings = rate(aggregate(counts[counts["match_id"].isin(known)])).fillna(0.0)
        rows = counts[counts["match_id"].isin(unseen)].merge(ratings, left_on="player_id", right_index=True, how="left")
        rows[ratings.columns] = rows[ratings.columns].fillna(0.0).mul(rows["minutes"] / 90.0, axis=0)
        teams = rows.groupby(["match_id", "team_id"])[["np_xg", "np_goals", *ratings.columns]].sum().groupby("match_id")
        out.append(teams.first() - teams.last())
    return pd.concat(out)


def _categories(method: Methodology):
    return lambda agg: score_players(agg, method)["categories"][["attacking", "creativity", "progression", "defending"]]


def _headline(method: Methodology):
    def rate(agg):
        s = score_players(agg, method)["scores"].set_index("player_id")
        return (s["value"] if method.uses_size else s["indice_bleu"] - 50).to_frame("rating")
    return rate


def _xg_xa(agg: pd.DataFrame) -> pd.DataFrame:
    a = agg.set_index("player_id")
    return (90 * a["np_xg_plus_xa"] / (a["minutes"] + 270)).to_frame("rating")


def predictive_validity(counts: pd.DataFrame, versions=("v0.1", "v0.2", "v0.3", "v0.4"), draws: int = 1000,
                        seed: int = 0) -> pd.DataFrame:
    """Do ratings from half of the matches predict the other half? Compared with plain npxG + xA.

    Correlations with the actual difference, and the 90 % bootstrap interval
    of each rating's npxG correlation minus that of the last version listed.
    """
    raters = {v: _headline(Methodology.load(v)) for v in versions} | {"npxG + xA / 90": _xg_xa}
    d = {name: match_differences(counts, rate) for name, rate in raters.items()}
    rng = np.random.default_rng(seed)
    n = len(d[versions[-1]])
    samples = [rng.integers(0, n, n) for _ in range(draws)]
    def boot(x):
        a, b = x["rating"].to_numpy(), x["np_xg"].to_numpy()
        return np.array([np.corrcoef(a[i], b[i])[0, 1] for i in samples])
    reference = boot(d[versions[-1]])
    rows = []
    for name, x in d.items():
        gap = boot(x) - reference
        rows.append({"rating": name, "r_npxg": x["rating"].corr(x["np_xg"]), "r_goals": x["rating"].corr(x["np_goals"]),
                     f"vs_{versions[-1]}_p05": np.quantile(gap, 0.05), f"vs_{versions[-1]}_p95": np.quantile(gap, 0.95)})
    return pd.DataFrame(rows)


def learn_category_weights(seasons: list[pd.DataFrame], method: Methodology) -> dict[str, float]:
    """Category weights that best predict npxG difference in unseen halves of ``seasons``.

    Non-negative ridge regression, pulled toward equal weights because
    weights learned on a single league transfer poorly to another.
    """
    x = pd.concat([match_differences(c, _categories(method)) for c in seasons])
    y = x.pop("np_xg").to_numpy()
    x = x.drop(columns="np_goals")
    spread = np.sqrt((x**2).mean()).replace(0, 1)  # a category with nothing measured stays at zero
    z = (x / spread).to_numpy()
    even = z.sum(axis=1)
    prior = np.full(z.shape[1], (even @ y) / (even @ even))
    strength = 0.27 * len(y)
    gram, target = z.T @ z + strength * np.eye(z.shape[1]), z.T @ y + strength * prior
    w, step = prior.clip(min=0), 1 / np.linalg.eigvalsh(gram)[-1]
    for _ in range(5000):  # projected gradient descent
        w = np.maximum(w - step * (gram @ w - target), 0)
    return dict(zip(x.columns, w / spread))
