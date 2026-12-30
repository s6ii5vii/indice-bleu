"""Indice Bleu: context-aware football player evaluation.

Layers (kept as separate modules on purpose):

* ``ingest``      raw data acquisition + provenance (no football logic)
* ``geometry``    pitch zones and the progressive-action definition
* ``events``      flatten provider events into one canonical table
* ``minutes``     playing time and on-pitch intervals from lineups
* ``positions``   provider positions -> Indice Bleu role groups
* ``ball_state``  dead ball / restart / controlled / contested classification
* ``metrics``     documented metric registry + computation
* ``scoring``     peer-group normalisation and the 0-100 Indice Bleu score
* ``evaluation``  reliability, redundancy and weight-sensitivity tests
* ``coverage``    what data actually exists for a player
* ``value``       what each pitch location is worth to the team on the ball
* ``wyscout``     Wyscout open events (top five leagues 2017/18) in the canonical table
* ``league``      season totals for leagues without free event data + comparison
* ``pipeline``    reproducible competition build + manifest
* ``pages``       rankings, profiles and comparisons as one self-contained HTML file
* ``cli``         the ``indice-bleu`` command
"""

__version__ = "0.5.0"
