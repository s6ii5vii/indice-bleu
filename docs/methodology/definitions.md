# Football definitions (methodology v0.1)

All definitions are implemented in code and unit-tested on hand-built
edge cases (`tests/`). Coordinates are StatsBomb's 120 × 80 pitch, with
every event normalised so the acting team attacks toward x = 120.

## Zones (`geometry.py`)
* **Penalty area:** x ≥ 102 and 18 ≤ y ≤ 62.
* **Final third:** x ≥ 80.

## Progressive action (`geometry.is_progressive`)
An open-play pass (completed) or carry is progressive if **both** hold:
* it ends at most **75 %** of its starting distance from the goal centre
  (120, 40), **and**
* it moves the ball at least **5 yards** toward the opponent's goal line.

Set-piece passes are excluded. The 5-yard minimum stops tiny touches near
goal from qualifying. Both thresholds are hypotheses to revisit, e.g. by
checking which threshold best separates actions by their subsequent
possession value.

## Passes and chance creation (`events.py`)
* **Completed pass:** StatsBomb pass with no outcome.
* **Set-piece pass:** corner, free kick, throw-in, goal kick, kick-off.
* **xA:** xG of the non-penalty shot that a pass directly assisted
  (`assisted_shot_id`). It measures the chance quality created, independent
  of the finish.
* **Set-piece vs open-play xA:** split by the possession's play pattern
  (from corner / free kick / throw-in).

## Playing time (`minutes.py`)
* On/off times come from **Starting XI, Substitution, Player Off /
  Player On and red-card events**. A player who leaves without being replaced
  stops accruing minutes until he returns.
  Lineup position spells are used only to label the position played.
* Real period lengths come from `Half End` events, so stoppage time counts.
* Penalty shoot-outs never count as playing time.
* **Integrity check:** each team-match must total ≤ 11 × match length.

## Role groups (`positions.py`)
GK, CB, FB (incl. wing-backs), DM, CM, AM, W (wingers *and* wide
midfielders), ST. A player's primary role in a scope is the group with the
most minutes. Grouping wide midfielders with wingers is a known
simplification.

## Ball state and control (`ball_state.py`)
Each event is classified as one of:

| Class | Examples |
|---|---|
| `restart` | corner, free kick, throw-in, goal kick, kick-off, penalty, dropped ball |
| `controlled` | open-play pass, carry, dribble, completed receipt, successful ball recovery, keeper collection |
| `contested` | duel, 50/50, block, clearance, interception, miscontrol, dispossession, failed receipt, failed recovery, parry |
| `stoppage` | foul without advantage, injury stoppage, end of period |
| `off_ball` | pressure, substitution, tactical shift |

Passes that go out and shots that go dead (goal, off target, wayward, saved
off target) also end live play. Play stays **dead** until the next restart, or
until a controlled action shows that a restart was not logged. Contested
events logged after the ball is dead never revive play.

A contested sequence is **resolved** to the team that next performs a
controlled action, but only within **3 seconds** and with no stoppage in
between. Otherwise its state is **unknown**. The system prefers *unknown*
to a forced attribution. `control_changes()` lists each change of
established control and whether it went through contested contact.

**Limitation:** event data only sees logged touches. Unlogged deflections
and loose-ball phases are invisible; tracking data is required to validate
these rules.

## Possession adjustment (`metrics.py`)
Defensive volumes are multiplied by 0.5 / (opponent pass share in the
match), clipped to [0.5, 2]. Pass share is a proxy for possession.
Defenders in teams that dominate the ball get fewer chances to defend, and
the adjustment compensates for that.
