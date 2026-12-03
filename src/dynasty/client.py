"""HTTP access to Sleeper / FantasyCalc with a simple on-disk JSON cache."""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

import httpx


class DataError(Exception):
    """A data source returned something unusable."""


class Client:
    def __init__(self, cache_dir: Path = Path("data/cache"), refresh: bool = False):
        self.cache_dir = Path(cache_dir)
        self.refresh = refresh

    def _path(self, url: str) -> Path:
        return self.cache_dir / (hashlib.sha1(url.encode()).hexdigest() + ".json")

    def get_json(self, url: str, max_age_s: int = 3600) -> Any:
        path = self._path(url)
        if not self.refresh and path.exists() and time.time() - path.stat().st_mtime < max_age_s:
            return json.loads(path.read_text())
        try:
            resp = httpx.get(url, timeout=60, follow_redirects=True)
            resp.raise_for_status()
            data = resp.json()
        except httpx.HTTPError as e:
            raise DataError(f"{url}: request failed ({e})") from e
        except ValueError as e:
            raise DataError(f"{url}: response was not JSON") from e
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data))
        return data
