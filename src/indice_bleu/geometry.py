"""Pitch geometry in StatsBomb coordinates.

StatsBomb uses a 120 x 80 pitch (yards) and normalises every event so the
acting team attacks from x=0 towards x=120. All definitions below are
therefore expressed from the perspective of the team performing the action.
"""

from __future__ import annotations

import numpy as np

PITCH_LENGTH = 120.0
PITCH_WIDTH = 80.0
GOAL_CENTRE = (120.0, 40.0)

# Penalty area: 18 yards deep, 44 yards wide, centred on the goal.
BOX_X_MIN = 102.0
BOX_Y_MIN = 18.0
BOX_Y_MAX = 62.0

FINAL_THIRD_X_MIN = 80.0

# Progressive action (methodology v0.1, a hypothesis to be validated):
# the action must end at most PROGRESSIVE_RATIO x its starting distance from
# the goal centre AND move the ball at least PROGRESSIVE_MIN_FORWARD yards
# up the pitch. The forward minimum stops tiny touches near goal qualifying.
PROGRESSIVE_RATIO = 0.75
PROGRESSIVE_MIN_FORWARD = 5.0


def distance_to_goal(x, y):
    return np.hypot(GOAL_CENTRE[0] - np.asarray(x, float), GOAL_CENTRE[1] - np.asarray(y, float))


def in_box(x, y):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    return (x >= BOX_X_MIN) & (y >= BOX_Y_MIN) & (y <= BOX_Y_MAX)


def in_final_third(x):
    return np.asarray(x, float) >= FINAL_THIRD_X_MIN


def is_progressive(x, y, end_x, end_y):
    x, y, end_x, end_y = (np.asarray(v, float) for v in (x, y, end_x, end_y))
    with np.errstate(invalid="ignore"):
        closer = distance_to_goal(end_x, end_y) <= PROGRESSIVE_RATIO * distance_to_goal(x, y)
        forward = (end_x - x) >= PROGRESSIVE_MIN_FORWARD
    return closer & forward
