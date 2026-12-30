"""Command line interface.

    indice-bleu coverage Barcola Olise Cherki
    indice-bleu build 55 282                 # UEFA Euro 2024
    indice-bleu profile 55 282 "Barcola"
    indice-bleu evaluate 55 282 --role W
    indice-bleu compare Barcola Olise Cherki # league season 2024/25
    indice-bleu pages --open                 # the same season as a web page
"""

from __future__ import annotations

import argparse
import json
import webbrowser

import pandas as pd

from .coverage import find_player_appearances
from .evaluation import predictive_validity, redundancy, split_half_reliability, weight_sensitivity
from .ingest import StatsBombOpenData, data_root
from .league import SEASON, compare, load_season, season_method
from .metrics import METRICS, aggregate
from .pages import page_data, write_page
from .pipeline import build, load_counts
from .scoring import DEFAULT_VERSION, Methodology, explain, score_players
from .wyscout import nations

# Competitions where the case-study players could plausibly appear.
DEFAULT_AUDIT = [(55, 282), (7, 235), (7, 108), (9, 281), (43, 106), (55, 43), (16, 4)]


WYSCOUT_TITLES = {"England": "Premier League", "France": "Ligue 1", "Germany": "Bundesliga", "Italy": "Serie A", "Spain": "La Liga"}


def _find(scores: pd.DataFrame, q: str) -> pd.Series:
    hit = scores.loc[scores["player"].str.contains(q, case=False, regex=False)]
    if hit.empty:
        raise SystemExit(f"No player matching {q!r} in this dataset.")
    return hit.sort_values("minutes", ascending=False).iloc[0]


def _load_counts(args) -> pd.DataFrame:
    try:
        return load_counts(args.competition_id, args.season_id)
    except FileNotFoundError as exc:
        raise SystemExit(str(exc)) from None


def _id(text):
    return int(text) if text.isdigit() else text


def main(argv=None):
    ap = argparse.ArgumentParser(prog="indice-bleu")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("coverage", help="audit data available for players")
    c.add_argument("names", nargs="+")
    b = sub.add_parser("build", help="download + compute a competition-season")
    b.add_argument("competition_id", type=_id, help="StatsBomb id, or wyscout")
    b.add_argument("season_id", type=_id, help="StatsBomb id, or England, France, Germany, Italy, Spain")
    b.add_argument("--ref", default="master", help="statsbomb/open-data git ref (pin a SHA for studies)")
    p = sub.add_parser("profile", help="explain one player's score")
    p.add_argument("competition_id", type=_id, help="StatsBomb id, or wyscout")
    p.add_argument("season_id", type=_id, help="StatsBomb id, or England, France, Germany, Italy, Spain")
    p.add_argument("name")
    e = sub.add_parser("evaluate", help="reliability, redundancy and weight sensitivity")
    e.add_argument("competition_id", type=_id, help="StatsBomb id, or wyscout")
    e.add_argument("season_id", type=_id, help="StatsBomb id, or England, France, Germany, Italy, Spain")
    e.add_argument("--role", default="W")
    e.add_argument("--draws", type=int, default=100)
    k = sub.add_parser("compare", help="compare players over a full league season")
    k.add_argument("names", nargs="+")
    k.add_argument("--min-minutes", type=float, default=900.0)
    for command in (p, e, k):
        command.add_argument("--methodology", default=DEFAULT_VERSION, choices=["v0.1", "v0.2", "v0.3", "v0.4"])
    w = sub.add_parser("pages", help="write rankings, profiles and comparisons as one HTML file")
    w.add_argument("competition_id", type=_id, nargs="?", help="a built competition; leave out for the 2024/25 league season")
    w.add_argument("season_id", type=_id, nargs="?")
    w.add_argument("--min-minutes", type=float, default=900.0)
    w.add_argument("--open", action="store_true", help="open the page in your browser")
    args = ap.parse_args(argv)
    pd.set_option("display.width", 160)

    if args.cmd == "coverage":
        src = StatsBombOpenData()
        for name in args.names:
            df = find_player_appearances(src, name, DEFAULT_AUDIT)
            print(f"\n== {name} ==")
            if df.empty:
                print("  no appearances in audited StatsBomb open-data competitions")
                continue
            print(df.to_string(index=False))
            print(f"  total minutes: {df['minutes'].sum():.0f}")
    elif args.cmd == "build":
        out = build(args.competition_id, args.season_id, ref=args.ref)
        print(f"wrote {out}")
    elif args.cmd == "profile":
        res = score_players(aggregate(_load_counts(args)), Methodology.load(args.methodology))
        row = _find(res["scores"], args.name)
        ex = explain(res, row["player_id"])
        def clean(v):
            if isinstance(v, dict):
                return {k: clean(x) for k, x in v.items()}
            if isinstance(v, (list, tuple)):
                return [clean(x) for x in v]
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                return None if pd.isna(v) else round(float(v), 2)
            return v
        print(json.dumps(clean(ex), indent=2, ensure_ascii=False))
    elif args.cmd == "evaluate":
        counts = _load_counts(args)
        agg, method = aggregate(counts), Methodology.load(args.methodology)
        res = score_players(agg, method)
        print("== split-half reliability (within roles) ==")
        print(split_half_reliability(counts, method=method).to_string(index=False))
        red = redundancy(res, args.role)
        scope = f"role {args.role}"
        if red.empty:
            print(f"\n(role {args.role} pool has {red.attrs['n']} players: too few; pooling outfield roles)")
            red, scope = redundancy(res, None), "all outfield roles"
        print(f"\n== redundant scored metrics, {scope}, n={red.attrs['n']} (|rho| >= 0.8) ==")
        flagged = red[red["flag"]] if not red.empty else red
        print(flagged.to_string(index=False) if len(flagged) else "  none")
        print(f"\n== weight sensitivity, role {args.role} (pool players) ==")
        ws = weight_sensitivity(agg, method, draws=args.draws)
        pool = res["scores"].loc[res["scores"]["in_peer_pool"], "player_id"]
        ws = ws[ws["player_id"].isin(pool) & ws["primary_role"].eq(args.role)]
        print(ws.sort_values("indice_bleu", ascending=False).head(15).round(1).to_string(index=False))
        print("\n== predicting the unseen half of the season (correlation with match difference) ==")
        if counts["match_id"].nunique() < 200:
            print("  needs a full league season")
        else:
            print(predictive_validity(counts).round(3).to_string(index=False))
    elif args.cmd == "pages":
        if args.competition_id is None:
            name, agg, method = "league_2024-25", load_season(), season_method(min_minutes=args.min_minutes)
            about = {"title": "Top five leagues, 2024/25", "private": True, "source": "FBref / Opta season totals. Positions: Transfermarkt."}
        elif args.season_id is None:
            ap.error("give a competition and a season, for example: pages wyscout France")
        else:
            name, agg = f"{args.competition_id}_{args.season_id}", aggregate(_load_counts(args))
            method = Methodology.from_dict({**Methodology.load().raw, "min_minutes_peer": args.min_minutes})
            if args.competition_id != "wyscout":
                title = next(f"{c['competition_name']}, {c['season_name']}" for c in StatsBombOpenData().competitions()
                             if (c["competition_id"], c["season_id"]) == (args.competition_id, args.season_id))
                about = {"title": title, "private": False, "source": "StatsBomb Open Data (Hudl).",
                         "links": [["StatsBomb Open Data", "https://github.com/statsbomb/open-data"]]}
            else:
                agg["nation"] = agg["player_id"].map(nations())
                about = {"title": f"{WYSCOUT_TITLES[args.season_id]}, 2017/18", "private": False,
                         "source": "Wyscout events, published by Pappalardo et al. (2019), Scientific Data 6:236. Positions: Transfermarkt.",
                         "note": "The data has no xG, so it comes from our own small model. Positions are the current ones, so a few players are ranked where they play now.",
                         "links": [["Read the paper", "https://doi.org/10.1038/s41597-019-0247-7"]],
                         "french": ["Born in France", "The ten strongest players born in France", "Players born elsewhere who play for France are included."]}
        try:
            data = page_data(agg, method, **about)
        except ValueError as problem:
            ap.error(str(problem))
        path = write_page(data, data_root() / "pages" / f"{name}.html").resolve()
        print(f"wrote {path}")
        if args.open:
            webbrowser.open(path.as_uri())
    elif args.cmd == "compare":
        try:
            res = compare(load_season(), args.names, args.min_minutes, version=args.methodology)
        except ValueError as exc:
            raise SystemExit(str(exc)) from None
        s, m = res["scores"], res["metrics"]
        pool = int(s["peer_pool"].iloc[0])
        print(f"Top five leagues {SEASON}, percentiles against {pool} players in roles "
              f"{'/'.join(res['roles'])} with {args.min_minutes:.0f}+ minutes\n")
        table = s[["team", "role", "minutes", "indice_bleu", "rank_p05", "rank_p95", "team_adjusted",
                   "team_adjusted_rank", "own_role", "own_pool", "attacking", "creativity",
                   "progression", "defending", "coverage"]].set_axis(s["player"])
        for col in ("minutes", "indice_bleu", "rank_p05", "rank_p95", "team_adjusted", "team_adjusted_rank",
                    "own_role", "attacking", "creativity", "progression", "defending"):
            table[col] = table[col].map("{:.0f}".format)
        table["coverage"] = table["coverage"].map("{:.0%}".format)
        if "value" in s:  # percentiles bunch near 100; the value behind them does not
            table.insert(4, "value", s["value"].map("{:+.2f}".format).to_numpy())
        print(table.T.to_string())
        print("\nPer 90 or rate (percentile, higher is always better)")
        lines = pd.DataFrame({s.loc[i, "player"]: [f"{r:.2f} ({p:.0f})" for r, p in zip(m["raw"][i], m["percentile"][i])]
                              for i in res["ids"]}, index=[METRICS[x].label for x in m.index])
        print(lines.to_string())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
