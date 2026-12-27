"""Raw data acquisition with provenance.

Only *legally accessible* sources live here. Each downloaded file is cached
on disk and recorded in ``provenance.jsonl`` (URL, git ref, SHA-256, time,
licence note) so any derived result can be traced back to exact inputs.

StatsBomb Open Data terms: free for research / genuine interest; anything
published must credit StatsBomb as the source (and use their logo). Review
the terms in https://github.com/statsbomb/open-data before commercial use.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

STATSBOMB_LICENCE_NOTE = (
    "StatsBomb Open Data - research/non-commercial use; attribution to StatsBomb required "
    "when publishing (see github.com/statsbomb/open-data)."
)


def data_root() -> Path:
    """Root for raw and derived data: ``INDICE_BLEU_DATA`` or ``./data``."""
    return Path(os.environ.get("INDICE_BLEU_DATA", "data"))


def _default_cache() -> Path:
    return data_root() / "raw"


@dataclass
class StatsBombOpenData:
    """Read-through cache over the StatsBomb open-data GitHub repository.

    ``ref`` should be pinned to a commit SHA for reproducible studies; the
    default ``master`` is convenient for exploration only.
    """

    cache_dir: Path = field(default_factory=_default_cache)
    ref: str = "master"
    offline: bool = False
    base_url: str = "https://raw.githubusercontent.com/statsbomb/open-data"

    def __post_init__(self):
        self.cache_dir = Path(self.cache_dir) / "statsbomb" / self.ref
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    # -- public API ---------------------------------------------------
    def competitions(self) -> list[dict]:
        return self._get("competitions.json")

    def matches(self, competition_id: int, season_id: int) -> list[dict]:
        return self._get(f"matches/{competition_id}/{season_id}.json")

    def events(self, match_id: int) -> list[dict]:
        return self._get(f"events/{match_id}.json")

    def lineups(self, match_id: int) -> list[dict]:
        return self._get(f"lineups/{match_id}.json")

    def three_sixty(self, match_id: int) -> list[dict] | None:
        """360 freeze frames, or None if the match has no 360 release."""
        try:
            return self._get(f"three-sixty/{match_id}.json")
        except FileNotFoundError:
            return None

    # -- internals ----------------------------------------------------
    def _get(self, rel: str):
        path = self.cache_dir / rel
        if not path.exists():
            if self.offline:
                raise FileNotFoundError(f"{rel} not cached and offline=True")
            self._download(rel, path)
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)

    def _download(self, rel: str, path: Path, retries: int = 4) -> None:
        url = f"{self.base_url}/{self.ref}/data/{rel}"
        delay = 2.0
        for attempt in range(retries + 1):
            try:
                with urllib.request.urlopen(url, timeout=60) as resp:
                    body = resp.read()
                break
            except urllib.error.HTTPError as exc:
                if exc.code == 404:
                    raise FileNotFoundError(url) from exc
                if attempt == retries:
                    raise
            except urllib.error.URLError:
                if attempt == retries:
                    raise
            time.sleep(delay)
            delay *= 2
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".part")
        tmp.write_bytes(body)
        tmp.replace(path)
        record = {
            "source": "statsbomb-open-data",
            "url": url,
            "ref": self.ref,
            "path": str(path),
            "sha256": hashlib.sha256(body).hexdigest(),
            "bytes": len(body),
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "licence": STATSBOMB_LICENCE_NOTE,
        }
        with open(self.cache_dir / "provenance.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps(record) + "\n")


def file_sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
