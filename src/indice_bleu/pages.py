"""One self-contained HTML file: rankings, player profiles, comparisons and how the score works.

``page_data`` scores every position, and every pair of positions as one shared
pool, so a winger and an attacking midfielder meet on the same yardstick as in
``league.compare``. ``page.html`` only displays these numbers; it calculates
nothing about football.
"""

from __future__ import annotations

import base64
import html
import json
from importlib import resources
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

from .evaluation import weight_sensitivity
from .league import team_adjusted
from .metrics import METRICS
from .scoring import OUTFIELD, SCORED_CATEGORIES, Methodology, score_players

CATEGORIES = [c for c in SCORED_CATEGORIES if c != "off_ball"]

# Mean split-half reliability of the v0.4 headline over nine league seasons (docs/methodology.md).
SCORE_RELIABILITY = 0.78

CODE = ["How it was made", "https://github.com/s6ii5vii/indice-bleu"]

# Shown on a profile to describe a style; not part of the score.
STYLE = ["team_xg_involvement", "np_shots_p90", "np_goals_minus_xg_p90", "key_passes_p90", "passes_into_box_p90", "dribbles_won_p90",
         "dribble_success", "pressures_padj_p90", "dribbled_past_p90"]

ADJUSTED = " Adjusted for how much of the ball the opponent has."
PLAIN = {  # metric: (label, definition)
    "np_xg_p90": ("Non-penalty xG", "Quality of the chances taken, without penalties."),
    "box_receipts_p90": ("Receiving in the box", "Times on the ball inside the opponent's penalty area."),
    "xa_p90": ("Expected assists", "Quality of the shots set up for team-mates."),
    "pass_value_p90": ("Value of passes", "How much completed passes raise the chance of a goal, in xG."),
    "prog_passes_p90": ("Progressive passes", "Completed passes that move the ball well towards goal."),
    "carry_value_p90": ("Value of carries", "How much running with the ball raises the chance of a goal, in xG."),
    "prog_carries_p90": ("Progressive carries", "Runs with the ball that move it well towards goal."),
    "pressured_pass_completion": ("Passing under pressure", "Share of passes completed while pressed."),
    "turnover_rate": ("Losing the ball", "Share of actions on the ball that lose it. Lower is better."),
    "recoveries_padj_p90": ("Ball recoveries", "Loose balls won back." + ADJUSTED),
    "tackles_interceptions_padj_p90": ("Tackles and interceptions", "Tackles won plus interceptions." + ADJUSTED),
    "team_xg_involvement": ("Share of the team's chances", "Own shots and shots set up, as a share of the team's xG while on the pitch."),
    "np_shots_p90": ("Shots", "Shots, without penalties."),
    "np_goals_minus_xg_p90": ("Finishing", "Goals above what the chances were worth. Mostly luck over one season."),
    "key_passes_p90": ("Shots set up", "Passes that lead straight to a shot."),
    "passes_into_box_p90": ("Passes into the box", "Completed passes into the penalty area."),
    "dribbles_won_p90": ("Dribbles completed", "Opponents beaten with the ball."),
    "dribble_success": ("Dribble success", "Share of dribbles completed. Barely repeats from month to month."),
    "pressures_padj_p90": ("Pressures", "Times closing down an opponent on the ball." + ADJUSTED),
    "dribbled_past_p90": ("Dribbled past", "Times beaten by a dribble. Lower is better."),
}


def _num(x, digits: int = 0):
    """JSON-safe rounded number; missing stays null."""
    return None if pd.isna(x) else int(round(x)) if digits == 0 else round(float(x), digits)


def _pool(agg: pd.DataFrame, method: Methodology, role: str, metric_ids: list[str]) -> dict:
    """Every number that depends on who the peers are, per player of ``role``."""
    result = score_players(agg, method)
    s = result["scores"].set_index("player_id")
    s = s[s["in_peer_pool"] & s["primary_role"].eq(role)]
    pct = result["metrics"].pivot(index="player_id", columns="metric", values="percentile").reindex(
        index=s.index, columns=metric_ids)
    adjusted = team_adjusted(agg, result, method, role).reindex(s.index)
    s = s.assign(rank=s["value"].rank(ascending=False, method="min"), adjusted=adjusted.rank(ascending=False, method="min"))
    rows = {int(i): [_num(r["value"], 4), _num(r["indice_bleu"]), _num(r["rank"]), _num(r["adjusted"]),
                     *(_num(r[c]) for c in CATEGORIES), *(_num(v) for v in pct.loc[i])] for i, r in s.iterrows()}
    # One standard error of the difference between two players' values.
    noise = s["value"].std() * np.sqrt(2 * (1 - SCORE_RELIABILITY)) if len(s) > 1 else np.nan
    return {"noise": _num(noise, 4), "rows": rows}


def page_data(agg: pd.DataFrame, method: Methodology, draws: int = 100, **about) -> dict:
    """Everything the page shows. ``about`` (title, source, note, links, private) is passed through."""
    if not (agg["primary_role"].isin(OUTFIELD) & agg["minutes"].ge(method.min_minutes_peer)).any():
        raise ValueError(f"no outfield player has {method.min_minutes_peer:.0f}+ minutes; try a lower --min-minutes")
    known = agg[agg["primary_role"].isin(["GK", *OUTFIELD])].reset_index(drop=True)
    scored = [m.id for m in method.scored_metrics()]
    pools = {r: _pool(known, method, r, scored) for r in OUTFIELD if known["primary_role"].eq(r).any()}
    for a, b in combinations(pools, 2):
        merged = known.assign(primary_role=known["primary_role"].replace(b, a))
        pools[f"{a}|{b}"] = _pool(merged, method, a, scored)

    # The style metrics overlap with scored ones on purpose, so they get their own run.
    style = score_players(known, Methodology.from_dict({**method.raw, "metrics": STYLE}))["metrics"]
    main = score_players(known, method)
    raw = pd.concat([main["metrics"], style]).pivot(index="player_id", columns="metric", values="raw")
    style_pct = style.pivot(index="player_id", columns="metric", values="percentile")
    measured = [m for m in [*scored, *STYLE] if raw[m].notna().any()]
    ranks = weight_sensitivity(known, method, draws=draws).set_index("player_id")
    s = main["scores"].set_index("player_id")
    nation = known.set_index("player_id")["nation"] if "nation" in known else pd.Series(dtype=object)

    players = {}
    for i, r in s[s["in_peer_pool"] & s["primary_role"].isin(OUTFIELD)].iterrows():
        players[int(i)] = {
            "name": r["player"], "team": r["team"], "role": r["primary_role"], "minutes": _num(r["minutes"]),
            "french": bool(nation.get(i) == "FRA"), "reliability": r["reliability_label"], "coverage": _num(100 * r["coverage"]),
            "range": [_num(ranks.at[i, "rank_p05"]), _num(ranks.at[i, "rank_p95"])],
            "raw": [_num(raw.at[i, m], 4) for m in [*scored, *STYLE]], "style": [_num(style_pct.at[i, m]) for m in STYLE]}
    return {
        "french": ["French", "The ten strongest French players", ""], **about, "links": [*about.get("links", []), CODE], "minMinutes": _num(method.min_minutes_peer), "methodology": f"{method.version}+{method.fingerprint}",
        "hasNation": len(nation) > 0, "players": players, "pools": pools,
        "metrics": [{"id": m, "label": PLAIN[m][0], "text": PLAIN[m][1], "category": METRICS[m].category, "scored": m in scored,
                     "share": METRICS[m].denominator != "p90", "measured": m in measured} for m in [*scored, *STYLE]]}


def write_page(data: dict, path: Path) -> Path:
    package = resources.files("indice_bleu")
    template = package.joinpath("page.html").read_text(encoding="utf-8")
    for font in ("display", "text"):
        encoded = base64.b64encode(package.joinpath(f"page-{font}.woff2").read_bytes()).decode()
        template = template.replace(f"__{font.upper()}__", encoded)
    # "<" is escaped so that no player name can ever close the script element.
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    path.parent.mkdir(parents=True, exist_ok=True)
    title = html.escape(data["title"])
    summary = f"{len(data['players'])} footballers scored against others in the same position, with the reasons behind every score."
    path.write_text(template.replace("__TITLE__", title).replace("__SUMMARY__", summary).replace("__DATA__", text), encoding="utf-8")
    return path
