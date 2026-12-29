"""The Indice Bleu score.

For every metric the methodology lists:

1. **Rate**: summed numerator / denominator (per 90 or per attempt).
2. **Shrinkage**: ``(num + prior * k) / (den + k)`` where ``prior`` is the
   pooled rate of the player's peer group and ``k`` the metric's prior
   strength. Small samples are pulled toward the peer average instead of
   producing extreme results from 60 minutes of football.
3. **Percentile** of the shrunk rate within the peer group (same primary
   role, >= ``min_minutes_peer``). Lower-is-better metrics are inverted.
4. **Category score** = weighted mean of metric percentiles.
5. **Headline** = weighted mean of *measured* category scores using the
   role's category weights. Categories with no measured metric (off-ball in
   event-only data) are excluded and reported through ``coverage``.

The headline is an *average of percentiles*, not itself a percentile. It is
relative to the peer pool, never an absolute quality scale.

v0.3 (``"scale": "size"``) replaces steps 3-5: a metric's *size* is its
distance from the average role peer in units of its spread among outfield
players, a category is the mean size of its metrics, and ``value`` is their sum
under weights learned from match results (npxG difference per 90 above the
average peer). Its scores are percentiles of those within the peer group.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, replace
from importlib import resources

import numpy as np
import pandas as pd

from .metrics import CATEGORIES, METRICS, REGISTRY, Metric, metric_num_den

SCORED_CATEGORIES = [c for c in CATEGORIES if c != "context"]
DEFAULT_VERSION = "v0.2"  # v0.3 did not beat it clearly on unseen leagues (docs/methodology.md)
OUTFIELD = ["CB", "FB", "DM", "CM", "AM", "W", "ST"]


@dataclass
class Methodology:
    version: str
    min_minutes_peer: float
    reliability_k_minutes: float
    category_weights: dict[str, dict[str, float]]
    metric_weights: dict[str, float]
    raw: dict

    @classmethod
    def load(cls, version: str = DEFAULT_VERSION) -> "Methodology":
        text = resources.files("indice_bleu.methodology").joinpath(f"{version}.json").read_text()
        return cls.from_dict(json.loads(text))

    @classmethod
    def from_dict(cls, d: dict) -> "Methodology":
        weights = d["category_weights"]
        if "attacking" in weights:  # one set for every role
            weights = dict.fromkeys(OUTFIELD, weights)
        return cls(d["version"], d["min_minutes_peer"], d["reliability_k_minutes"],
                   weights, d.get("metric_weights", {}), d)

    @property
    def fingerprint(self) -> str:
        return hashlib.sha256(json.dumps(self.raw, sort_keys=True).encode()).hexdigest()[:12]

    @property
    def uses_size(self) -> bool:
        return self.raw.get("scale") == "size"

    def scored_metrics(self) -> list[Metric]:
        """Metrics listed in the config (v0.1 predates the list), with its prior strengths."""
        names = self.raw.get("metrics") or [m.id for m in REGISTRY if m.scored]
        prior = self.raw.get("prior_strength", {})
        return [replace(METRICS[n], prior_strength=prior.get(n, METRICS[n].prior_strength)) for n in names]


def _check_no_double_counting(metrics: list[Metric]) -> None:
    fams = [m.family for m in metrics if m.family]
    dupes = {f for f in fams if fams.count(f) > 1}
    if dupes:
        raise ValueError(f"Scored metrics share a family (double counting): {sorted(dupes)}")


def _midrank_percentile(values: np.ndarray, pool: np.ndarray) -> np.ndarray:
    pool = pool[~np.isnan(pool)]
    if len(pool) == 0:
        return np.full(len(values), np.nan)
    pool = np.sort(pool)
    lo = np.searchsorted(pool, values, side="left")
    hi = np.searchsorted(pool, values, side="right")
    pct = (lo + 0.5 * (hi - lo)) / len(pool) * 100.0
    return np.where(np.isnan(values), np.nan, pct)


def reliability(minutes, k: float):
    minutes = np.asarray(minutes, float)
    return minutes / (minutes + k)


def reliability_label(r: float) -> str:
    if r < 0.25:
        return "very low"
    if r < 0.5:
        return "low"
    if r < 0.7:
        return "moderate"
    return "good"


def score_players(agg: pd.DataFrame, method: Methodology | None = None,
                  category_weights: dict[str, dict[str, float]] | None = None) -> dict[str, pd.DataFrame]:
    """Score every player in ``agg`` against role peers.

    Returns a dict with ``metrics`` (long: one row per player x metric) and
    ``scores`` (wide: one row per player with category & headline scores),
    plus ``categories``, the numbers that the category weights apply to.
    """
    method = method or Methodology.load()
    cw_all = category_weights or method.category_weights
    metrics = method.scored_metrics()
    _check_no_double_counting(metrics)

    agg = agg.reset_index(drop=True)
    in_pool = agg["minutes"] >= method.min_minutes_peer
    outfield = (in_pool & agg["primary_role"].isin(OUTFIELD)).to_numpy()
    long_rows = []
    for m in metrics:
        num, den = metric_num_den(agg, m)
        k = m.prior_strength / 90.0 if m.denominator == "p90" else m.prior_strength
        shrunk = np.full(len(agg), np.nan)
        pct = np.full(len(agg), np.nan)
        size = np.full(len(agg), np.nan)
        prior = pd.Series(np.nan, index=agg.index)
        for role, idx in agg.groupby("primary_role").groups.items():
            idx = np.asarray(idx)
            pool_idx = idx[in_pool.values[idx]]
            if len(pool_idx) == 0:
                continue
            pden = den.iloc[pool_idx].sum()
            pr = num.iloc[pool_idx].sum() / pden if pden > 0 else np.nan
            prior.iloc[idx] = pr
            s = (num.iloc[idx].values + pr * k) / (den.iloc[idx].values + k)
            s = np.where(den.iloc[idx].values + k > 0, s, np.nan)
            shrunk[idx] = s
            pool_vals = shrunk[pool_idx]
            p = _midrank_percentile(s, pool_vals)
            pct[idx] = p if m.higher_is_better else 100.0 - p
            if np.isfinite(pool_vals).any():
                size[idx] = (s - np.nanmean(pool_vals)) * (1 if m.higher_is_better else -1)
        spread = np.nanstd(size[outfield]) if np.isfinite(size[outfield]).any() else 0.0
        size = size / spread if spread > 0 else np.full(len(agg), np.nan)
        with np.errstate(divide="ignore", invalid="ignore"):
            raw = np.where(den > 0, num / den, np.nan)
        long_rows.append(pd.DataFrame({
            "player_id": agg["player_id"].values, "metric": m.id, "category": m.category,
            "raw": raw, "num": num.values, "den": den.values, "prior": prior.values,
            "shrunk": shrunk, "percentile": pct, "size": size, "weight": method.metric_weights.get(m.id, 1.0),
        }))
    long = pd.concat(long_rows, ignore_index=True)

    basis = "size" if method.uses_size else "percentile"
    used = long["weight"].where(long[basis].notna(), 0.0)
    by = [long["player_id"], long["category"]]
    cat = ((long[basis] * used).groupby(by).sum() / used.groupby(by).sum().replace(0, np.nan)).unstack("category")
    scores = agg[["player_id", "player", "team", "primary_role", "minutes", "matches"]].set_index("player_id")
    categories = cat.reindex(index=scores.index, columns=SCORED_CATEGORIES)
    categories.insert(0, "primary_role", scores["primary_role"])
    headline, _ = headline_from_categories(categories, cw_all)
    if method.uses_size:
        pool = pd.Series(in_pool.to_numpy(), index=scores.index)
        scores = scores.join(peer_percentile(categories[SCORED_CATEGORIES], scores["primary_role"], pool))
        total = {r: sum(w for c, w in cw.items() if c != "off_ball") for r, cw in cw_all.items()}
        scores["value"] = headline * scores["primary_role"].map(total)
        headline = peer_percentile(headline.to_frame("h"), scores["primary_role"], pool)["h"]
    else:
        scores = scores.join(categories[SCORED_CATEGORIES])
    scores["indice_bleu"] = headline
    # A category scored on 3 of its 5 metrics only counts as 3/5 measured.
    share = (long["percentile"].notna().groupby([long["player_id"], long["category"]]).mean()
             .unstack("category").reindex(index=scores.index, columns=SCORED_CATEGORIES).fillna(0.0))
    weights = pd.DataFrame([cw_all.get(r, {}) for r in scores["primary_role"]], index=scores.index)
    weights = weights.reindex(columns=SCORED_CATEGORIES).fillna(0.0)
    scores["coverage"] = ((share * weights).sum(axis=1) / weights.sum(axis=1)).fillna(0.0)
    scores["peer_pool"] = scores["primary_role"].map(agg.loc[in_pool].groupby("primary_role").size()).fillna(0).astype(int)
    scores["in_peer_pool"] = scores["minutes"] >= method.min_minutes_peer
    scores["peer_min_minutes"] = method.min_minutes_peer
    scores["reliability"] = reliability(scores["minutes"], method.reliability_k_minutes)
    scores["reliability_label"] = scores["reliability"].map(reliability_label)
    scores["methodology"] = f"{method.version}+{method.fingerprint}"
    return {"metrics": long, "scores": scores.reset_index(), "categories": categories}


def peer_percentile(values: pd.DataFrame, role: pd.Series, in_pool: pd.Series) -> pd.DataFrame:
    """Percentile of each column among the pool players of the same role."""
    out = pd.DataFrame(np.nan, index=values.index, columns=values.columns)
    for ids in role.groupby(role).groups.values():
        for c in values:
            v = values.loc[ids, c].to_numpy(float)
            out.loc[ids, c] = _midrank_percentile(v, v[in_pool.loc[ids].to_numpy()])
    return out


def headline_from_categories(scores: pd.DataFrame, category_weights: dict[str, dict[str, float]]):
    """Weighted mean of *measured* category scores; returns (headline, coverage)."""
    num = pd.Series(0.0, index=scores.index)
    used = pd.Series(0.0, index=scores.index)
    total = pd.Series(0.0, index=scores.index)
    for c in SCORED_CATEGORIES:
        w = scores["primary_role"].map(lambda r: category_weights.get(r, {}).get(c, 0.0)).astype(float)
        vals = scores[c] if c in scores else pd.Series(np.nan, index=scores.index)
        measured = vals.notna()
        num += (vals.fillna(0.0) * w).where(measured, 0.0)
        used += w.where(measured, 0.0)
        total += w
    return (num / used).where(used > 0), (used / total).where(total > 0, 0.0)


def explain(result: dict[str, pd.DataFrame], player_id: int, top: int = 3) -> dict:
    """Structured, traceable explanation of one player's score."""
    s = result["scores"].set_index("player_id").loc[player_id]
    m = result["metrics"].loc[result["metrics"]["player_id"].eq(player_id)].dropna(subset=["percentile"])
    m = m.sort_values("percentile", ascending=False)
    label = {x.id: x.label for x in REGISTRY}
    strengths = [(label[r.metric], round(r.percentile)) for r in m.head(top).itertuples() if r.percentile >= 70]
    weaknesses = [(label[r.metric], round(r.percentile)) for r in m.tail(top).itertuples() if r.percentile <= 30]
    caveats = []
    if not s["in_peer_pool"]:
        caveats.append(f"Only {s['minutes']:.0f} minutes, below the {s['peer_min_minutes']:.0f}-minute "
                       "peer-pool threshold: rates are heavily shrunk toward the role average.")
    if s["coverage"] < 1:
        caveats.append(f"Score covers {s['coverage']:.0%} of the intended category weight; "
                       "off-ball influence is not measurable from event data.")
    if s["peer_pool"] < 15:
        caveats.append(f"Peer pool has only {s['peer_pool']} players; percentiles are coarse.")
    return {
        "player": s["player"], "team": s["team"], "role": s["primary_role"],
        "minutes": float(s["minutes"]), "indice_bleu": s["indice_bleu"],
        "categories": {c: s.get(c) for c in SCORED_CATEGORIES},
        "strengths": strengths, "weaknesses": weaknesses,
        "reliability": s["reliability_label"], "coverage": s["coverage"],
        "methodology": s["methodology"], "caveats": caveats,
    }
