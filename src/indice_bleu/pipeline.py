"""End-to-end, reproducible build for one competition-season.

Outputs (under ``<data root>/derived/<competition>_<season>/``, see
``ingest.data_root``):

* ``player_match_counts.csv`` – additive counts (the measured layer)
* ``scores.csv`` / ``metric_percentiles.csv`` – the scored layer
* ``manifest.json`` – inputs (with SHA-256), methodology fingerprint and code
  version, so any number can be regenerated exactly.
"""

from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from . import __version__
from .events import flatten_events
from .ingest import StatsBombOpenData, data_root, file_sha256
from .metrics import aggregate, player_match_counts
from .minutes import player_spells, team_minutes_check
from .scoring import Methodology, score_players


def derived_dir(competition_id: int, season_id: int, out_root: Path | None = None) -> Path:
    root = Path(out_root) if out_root is not None else data_root() / "derived"
    return root / f"{competition_id}_{season_id}"


def _git_sha() -> str | None:
    """Commit of the code itself, not of whatever directory the user runs from."""
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, cwd=Path(__file__).parent,
                                       stderr=subprocess.DEVNULL).strip()
    except Exception:
        return None


def build_counts(src: StatsBombOpenData, competition_id: int, season_id: int,
                 progress=print) -> tuple[pd.DataFrame, list[dict], list[str]]:
    matches = src.matches(competition_id, season_id)
    all_counts, inputs, quality = [], [], []
    for n, m in enumerate(matches, 1):
        mid = m["match_id"]
        ev = flatten_events(src.events(mid), mid)
        spells = player_spells(src.lineups(mid), ev, mid)
        bad = team_minutes_check(spells, ev)
        quality += [f"match {mid} {r.team}: {r.minutes:.0f} player-minutes > {r.max_allowed:.0f}"
                    for r in bad.itertuples()]
        c = player_match_counts(ev, spells)
        c["match_date"] = m["match_date"]
        all_counts.append(c)
        for kind in ("events", "lineups"):
            p = src.cache_dir / kind / f"{mid}.json"
            inputs.append({"file": f"{kind}/{mid}.json", "sha256": file_sha256(p)})
        if progress and n % 10 == 0:
            progress(f"  processed {n}/{len(matches)} matches")
    return pd.concat(all_counts, ignore_index=True), inputs, quality


def build(competition_id: int, season_id: int, out_root: Path | None = None,
          ref: str = "master", method: Methodology | None = None, progress=print) -> Path:
    method = method or Methodology.load()
    src = StatsBombOpenData(ref=ref)
    counts, inputs, quality = build_counts(src, competition_id, season_id, progress)
    for q in quality:
        progress(f"  DATA QUALITY: {q}")
    out = derived_dir(competition_id, season_id, out_root)
    out.mkdir(parents=True, exist_ok=True)
    counts.to_csv(out / "player_match_counts.csv", index=False)
    result = score_players(aggregate(counts), method)
    result["scores"].to_csv(out / "scores.csv", index=False)
    result["metrics"].to_csv(out / "metric_percentiles.csv", index=False)
    manifest = {
        "built_at": datetime.now(timezone.utc).isoformat(),
        "package_version": __version__,
        "git_sha": _git_sha(),
        "source": "statsbomb-open-data",
        "source_ref": ref,
        "competition_id": competition_id,
        "season_id": season_id,
        "matches": int(counts["match_id"].nunique()),
        "methodology": method.version,
        "methodology_fingerprint": method.fingerprint,
        "methodology_config": method.raw,
        "data_quality_warnings": quality,
        "inputs": inputs,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return out


def load_counts(competition_id: int, season_id: int, out_root: Path | None = None) -> pd.DataFrame:
    path = derived_dir(competition_id, season_id, out_root) / "player_match_counts.csv"
    if not path.exists():
        raise FileNotFoundError(f"{path} not found; run `indice-bleu build {competition_id} {season_id}` first")
    return pd.read_csv(path)
