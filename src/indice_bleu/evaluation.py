"""Tests of whether the score means anything (see docs/methodology/evaluation.md).

* ``split_half_reliability`` – is a metric a stable player trait or noise?
* ``redundancy`` – are two scored metrics measuring the same thing?
* ``weight_sensitivity`` – do conclusions survive plausible weight changes?
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .metrics import METRICS, aggregate, metric_num_den
from .scoring import Methodology, headline_from_categories, score_players


def split_half_reliability(counts: pd.DataFrame, min_minutes_half: float = 180.0) -> pd.DataFrame:
    """Odd vs even matches per player; Spearman-Brown corrected correlation."""
    counts = counts.sort_values(["player_id", "match_id"]).copy()
    counts["half"] = counts.groupby("player_id").cumcount() % 2
    a = aggregate(counts[counts["half"] == 0]).set_index("player_id")
    b = aggregate(counts[counts["half"] == 1]).set_index("player_id")
    ids = a.index.intersection(b.index)
    ids = ids[(a.loc[ids, "minutes"] >= min_minutes_half) & (b.loc[ids, "minutes"] >= min_minutes_half)]
    rows = []
    for m in METRICS.values():
        if m.status != "measured":
            continue
        na, da = metric_num_den(a.loc[ids], m)
        nb, db = metric_num_den(b.loc[ids], m)
        ra, rb = (na / da).replace([np.inf, -np.inf], np.nan), (nb / db).replace([np.inf, -np.inf], np.nan)
        ok = ra.notna() & rb.notna()
        r = np.corrcoef(ra[ok], rb[ok])[0, 1] if ok.sum() >= 10 else np.nan
        sb = 2 * r / (1 + r) if not np.isnan(r) and r > -1 else np.nan
        rows.append({"metric": m.id, "scored": m.scored, "players": int(ok.sum()), "r_half": r, "reliability": sb})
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
    base = score_players(agg, method)["scores"].set_index("player_id")
    headlines, ranks = [], []
    for _ in range(draws):
        cw = {}
        for role, w in method.category_weights.items():
            keys = list(w)
            alpha = np.array([w[k] for k in keys]) * concentration
            cw[role] = dict(zip(keys, rng.dirichlet(alpha)))
        h, _ = headline_from_categories(base, cw)
        pool = base["in_peer_pool"]
        headlines.append(h)
        ranks.append(h.where(pool).groupby(base["primary_role"]).rank(ascending=False))
    H, R = pd.concat(headlines, axis=1), pd.concat(ranks, axis=1)
    out = base[["player", "primary_role", "minutes", "in_peer_pool", "indice_bleu"]].copy()
    out["score_p05"], out["score_p95"] = H.quantile(0.05, axis=1), H.quantile(0.95, axis=1)
    out["rank_p05"], out["rank_p95"] = R.quantile(0.05, axis=1), R.quantile(0.95, axis=1)
    return out.reset_index()
