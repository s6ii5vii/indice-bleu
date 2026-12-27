"""Map provider positions to Indice Bleu role groups (peer groups).

Peer groups are deliberately coarse in v0.1 so they contain enough players
to normalise against. They are hypotheses: e.g. a "Left Midfield" in a 4-4-2
is grouped with wingers, which may be wrong for very defensive wide players.
"""

from __future__ import annotations

ROLE_GROUPS = {
    "GK": ["Goalkeeper"],
    "CB": ["Center Back", "Left Center Back", "Right Center Back"],
    "FB": ["Left Back", "Right Back", "Left Wing Back", "Right Wing Back"],
    "DM": ["Center Defensive Midfield", "Left Defensive Midfield", "Right Defensive Midfield"],
    "CM": ["Center Midfield", "Left Center Midfield", "Right Center Midfield"],
    "AM": ["Center Attacking Midfield", "Left Attacking Midfield", "Right Attacking Midfield"],
    "W": ["Left Wing", "Right Wing", "Left Midfield", "Right Midfield"],
    "ST": ["Center Forward", "Left Center Forward", "Right Center Forward", "Secondary Striker"],
}

POSITION_TO_GROUP = {pos: grp for grp, positions in ROLE_GROUPS.items() for pos in positions}

ROLE_LABELS = {
    "GK": "Goalkeeper",
    "CB": "Centre-back",
    "FB": "Full-back / wing-back",
    "DM": "Defensive midfielder",
    "CM": "Central midfielder",
    "AM": "Attacking midfielder",
    "W": "Winger / wide midfielder",
    "ST": "Striker",
}


def role_group(position_name: str | None) -> str | None:
    if position_name is None:
        return None
    return POSITION_TO_GROUP.get(position_name)
