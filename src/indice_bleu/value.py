"""Possession value: how much a location is worth to the team on the ball.

``GRID`` holds, for each zone, the average chance quality (non-penalty xG) a
possession goes on to create once the ball is played from that zone in open
play. Moving the ball is worth the change in value between start and end.

Fitted with ``fit_grid`` on StatsBomb Open Data, Ligue 1 2015/16 (377
matches). It ranks locations; absolute levels vary by competition (Euro 2024
possessions created 21 % more than it predicts).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

NX, NY = 16, 12  # zones along and across the pitch; left and right are mirrored


def fit_grid(events: pd.DataFrame) -> np.ndarray:
    """NX x NY/2 grid (goal line to goal line, touchline to centre) from flattened events."""
    ev = events.sort_values(["match_id", "period", "index"])
    own = ev["team_id"].eq(ev["possession_team_id"])
    xg = ev["shot_xg"].where(ev["type"].eq("Shot") & ~ev["is_penalty"] & own, 0.0).fillna(0.0)
    miss = np.log1p(-xg.clip(upper=0.99))
    keys = [ev["match_id"], ev["period"], ev["possession"]]
    still_to_come = miss.groupby(keys).transform("sum") - miss.groupby(keys).cumsum() + miss
    use = (own & ev["type"].isin(["Pass", "Carry", "Shot", "Dribble"]) & ev["x"].notna()
           & ~ev["is_set_piece_pass"] & ~ev["is_penalty"])
    i = np.clip((ev.loc[use, "x"] / 120 * NX).astype(int), 0, NX - 1)
    j = np.clip((np.minimum(ev.loc[use, "y"], 80 - ev.loc[use, "y"]) / 80 * NY).astype(int), 0, NY // 2 - 1)
    return ((1 - np.exp(still_to_come[use])).groupby([i.to_numpy(), j.to_numpy()]).mean()
            .unstack().reindex(index=range(NX), columns=range(NY // 2)).to_numpy())


GRID = np.array([
    [0.0041, 0.0045, 0.0067, 0.0071, 0.0079, 0.0063],
    [0.0056, 0.0076, 0.0096, 0.0078, 0.0077, 0.0079],
    [0.0073, 0.0063, 0.0088, 0.0076, 0.0086, 0.0097],
    [0.0054, 0.0055, 0.0089, 0.0088, 0.0082, 0.0112],
    [0.0062, 0.0075, 0.0084, 0.0099, 0.0100, 0.0088],
    [0.0076, 0.0080, 0.0083, 0.0097, 0.0093, 0.0091],
    [0.0084, 0.0079, 0.0100, 0.0106, 0.0116, 0.0101],
    [0.0084, 0.0097, 0.0102, 0.0120, 0.0127, 0.0114],
    [0.0095, 0.0105, 0.0109, 0.0113, 0.0133, 0.0138],
    [0.0093, 0.0109, 0.0126, 0.0132, 0.0136, 0.0170],
    [0.0102, 0.0127, 0.0151, 0.0177, 0.0178, 0.0210],
    [0.0134, 0.0143, 0.0155, 0.0194, 0.0210, 0.0245],
    [0.0146, 0.0168, 0.0196, 0.0250, 0.0308, 0.0346],
    [0.0139, 0.0187, 0.0212, 0.0371, 0.0561, 0.0722],
    [0.0152, 0.0206, 0.0275, 0.0511, 0.0999, 0.1319],
    [0.0136, 0.0194, 0.0300, 0.0417, 0.0898, 0.2754],
])
_FULL = np.hstack([GRID, GRID[:, ::-1]])


def location_value(x, y) -> np.ndarray:
    """Value at (x, y), interpolated between zone centres; NaN where the location is missing."""
    u = np.clip(np.asarray(x, float) / 120 * NX - 0.5, 0, NX - 1)
    v = np.clip(np.asarray(y, float) / 80 * NY - 0.5, 0, NY - 1)
    missing = np.isnan(u) | np.isnan(v)
    u, v = np.where(missing, 0.0, u), np.where(missing, 0.0, v)
    i, j = np.minimum(u.astype(int), NX - 2), np.minimum(v.astype(int), NY - 2)
    a, b = u - i, v - j
    value = (_FULL[i, j] * (1 - a) * (1 - b) + _FULL[i + 1, j] * a * (1 - b)
             + _FULL[i, j + 1] * (1 - a) * b + _FULL[i + 1, j + 1] * a * b)
    return np.where(missing, np.nan, value)
