"""Tiny builders for synthetic StatsBomb-format events (no network in tests)."""

import itertools

_ids = itertools.count(1)

TEAM_A = {"id": 1, "name": "Alpha"}
TEAM_B = {"id": 2, "name": "Beta"}


def ev(type_, team=TEAM_A, player=None, period=1, minute=0, second=0, loc=None, sub=None,
       subkey=None, idx=None, **extra):
    n = next(_ids)
    e = {
        "id": extra.pop("id", f"e{n}"), "index": idx if idx is not None else n, "period": period,
        "minute": minute, "second": second, "type": {"name": type_}, "team": team,
        "possession_team": team, "possession": 1, "play_pattern": {"name": "Regular Play"},
    }
    if player:
        e["player"] = {"id": player, "name": f"P{player}"}
        e["position"] = {"name": "Left Wing"}
    if loc:
        e["location"] = loc
    if sub is not None:
        e[subkey or type_.lower().replace("*", "").replace(" ", "_")] = sub
    e.update(extra)
    return e


def lineup(team, players):
    """players: list of (player_id, [position spell dicts])."""
    return {"team_id": team["id"], "team_name": team["name"],
            "lineup": [{"player_id": pid, "player_name": f"P{pid}", "positions": spells}
                       for pid, spells in players]}


def spell(pos, frm, to, fp, tp, start="Starting XI"):
    return {"position": pos, "from": frm, "to": to, "from_period": fp, "to_period": tp,
            "start_reason": start}
