"""TLE download and 24-hour caching module.

Handles fetching live orbital elements for the ISS from CelesTrak, caching
them locally with ETag / Last-Modified / timestamp validation, and falling
back gracefully to offline cache during connectivity drops.
"""

from dataclasses import dataclass
import json
import logging
import os
from pathlib import Path
import time
from typing import List, Optional, Tuple
import requests

logger = logging.getLogger(__name__)

CELESTRAK_ISS_URL = (
    "https://celestrak.org/NORAD/elements/gp.php?CATNR=25544&FORMAT=tle"
)
DEFAULT_CACHE_TTL_SECONDS = 86400  # 24 hours


class TLEError(Exception):
    """Base exception for TLE errors."""
    pass


class TLEDownloadError(TLEError):
    """Raised when TLE cannot be downloaded and no valid cache exists."""
    pass


class TLEValidationError(TLEError):
    """Raised when TLE format is invalid."""
    pass


@dataclass
class TLERecord:
    """Represents a validated Two-Line Element set."""
    name: str
    line1: str
    line2: str
    cached_at: float
    is_stale: bool = False
    source: str = "network"

    def as_lines(self) -> Tuple[str, str, str]:
        """Return (name, line1, line2)."""
        return self.name, self.line1, self.line2


def parse_tle_text(text: str) -> Tuple[str, str, str]:
    """Parse raw TLE text into name, line1, line2.

    Args:
        text: Raw text containing 2 or 3 lines of TLE data.

    Returns:
        Tuple of (name, line1, line2).
    """
    lines = [ln.strip() for ln in text.strip().splitlines() if ln.strip()]
    if len(lines) == 2:
        name = "ISS (ZARYA)"
        line1, line2 = lines[0], lines[1]
    elif len(lines) >= 3:
        name = lines[0]
        line1, line2 = lines[1], lines[2]
    else:
        raise TLEValidationError(f"Invalid TLE format; expected >= 2 lines, got {len(lines)}")

    if not line1.startswith("1 ") or not line2.startswith("2 "):
        raise TLEValidationError(
            f"Invalid TLE line structure: line1='{line1[:10]}...', line2='{line2[:10]}...'"
        )

    return name, line1, line2


class TLECache:
    """Manages downloading, local caching, and offline-fallback for TLEs."""

    def __init__(
        self,
        cache_dir: Optional[Path] = None,
        ttl_seconds: int = DEFAULT_CACHE_TTL_SECONDS,
        url: Optional[str] = None,
        norad_id: int = 25544,
    ):
        """Initialize TLE cache.

        Args:
            cache_dir: Directory where cached files are stored. Defaults to
                ~/.cache/skypass or $XDG_CACHE_HOME/skypass.
            ttl_seconds: Cache duration in seconds (default: 86400 / 24 hours).
            url: Remote URL to download TLE from. Defaults to the CelesTrak
                endpoint for ``norad_id``.
            norad_id: NORAD catalog number. The default 25544 (ISS) keeps the
                historical ``iss_tle.txt`` / ``iss_tle_meta.json`` filenames;
                any other ID uses ``tle_{norad_id}.txt`` /
                ``tle_{norad_id}_meta.json``.
        """
        if cache_dir is None:
            base_cache = os.environ.get("XDG_CACHE_HOME")
            if base_cache:
                self.cache_dir = Path(base_cache) / "skypass"
            else:
                self.cache_dir = Path.home() / ".cache" / "skypass"
        else:
            self.cache_dir = Path(cache_dir)

        self.norad_id = norad_id
        self.ttl_seconds = ttl_seconds
        if url is not None:
            self.url = url
        elif norad_id == 25544:
            self.url = CELESTRAK_ISS_URL
        else:
            self.url = (
                "https://celestrak.org/NORAD/elements/gp.php"
                f"?CATNR={norad_id}&FORMAT=tle"
            )

        if norad_id == 25544:
            self.tle_file = self.cache_dir / "iss_tle.txt"
            self.meta_file = self.cache_dir / "iss_tle_meta.json"
        else:
            self.tle_file = self.cache_dir / f"tle_{norad_id}.txt"
            self.meta_file = self.cache_dir / f"tle_{norad_id}_meta.json"

    def _ensure_dir(self) -> None:
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def read_meta(self) -> dict:
        """Read cache metadata."""
        if not self.meta_file.exists():
            return {}
        try:
            with open(self.meta_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.warning(f"Could not read metadata file: {e}")
            return {}

    def write_cache(self, text: str, etag: Optional[str] = None, last_modified: Optional[str] = None) -> None:
        """Write TLE text and metadata to cache."""
        self._ensure_dir()
        with open(self.tle_file, "w", encoding="utf-8") as f:
            f.write(text)

        meta = {
            "cached_at": time.time(),
            "etag": etag,
            "last_modified": last_modified,
            "url": self.url,
        }
        with open(self.meta_file, "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2)

    def is_cache_fresh(self) -> bool:
        """Check if cached TLE exists and is within TTL."""
        if not self.tle_file.exists():
            return False
        meta = self.read_meta()
        cached_at = meta.get("cached_at")
        if not cached_at:
            # Fall back to file mtime if metadata is missing
            cached_at = self.tle_file.stat().st_mtime
        age = time.time() - cached_at
        return age < self.ttl_seconds

    def get_tle(self, force_refresh: bool = False, timeout: float = 10.0) -> TLERecord:
        """Retrieve TLE, from cache if fresh, or from network if expired.

        Args:
            force_refresh: Force network request regardless of cache age.
            timeout: Network request timeout in seconds.

        Returns:
            TLERecord containing validated TLE data.
        """
        meta = self.read_meta()
        cache_exists = self.tle_file.exists()
        fresh = self.is_cache_fresh()

        # 1. Cache hit within 24h
        if cache_exists and fresh and not force_refresh:
            try:
                content = self.tle_file.read_text(encoding="utf-8")
                name, l1, l2 = parse_tle_text(content)
                cached_at = meta.get("cached_at", self.tle_file.stat().st_mtime)
                return TLERecord(
                    name=name,
                    line1=l1,
                    line2=l2,
                    cached_at=cached_at,
                    is_stale=False,
                    source="cache",
                )
            except Exception as e:
                logger.warning(f"Failed to read existing cache: {e}. Refetching.")

        # 2. Network request with conditional headers
        headers = {}
        if cache_exists and not force_refresh:
            if meta.get("etag"):
                headers["If-None-Match"] = meta["etag"]
            if meta.get("last_modified"):
                headers["If-Modified-Since"] = meta["last_modified"]

        try:
            resp = requests.get(self.url, headers=headers, timeout=timeout)

            # 304 Not Modified: Cache is still fresh on the server
            if resp.status_code == 304 and cache_exists:
                content = self.tle_file.read_text(encoding="utf-8")
                name, l1, l2 = parse_tle_text(content)
                # Refresh cached_at timestamp
                self.write_cache(content, etag=meta.get("etag"), last_modified=meta.get("last_modified"))
                return TLERecord(
                    name=name,
                    line1=l1,
                    line2=l2,
                    cached_at=time.time(),
                    is_stale=False,
                    source="revalidated_304",
                )

            resp.raise_for_status()

            new_content = resp.text.strip()
            name, l1, l2 = parse_tle_text(new_content)
            etag = resp.headers.get("ETag")
            last_modified = resp.headers.get("Last-Modified")
            self.write_cache(new_content, etag=etag, last_modified=last_modified)

            return TLERecord(
                name=name,
                line1=l1,
                line2=l2,
                cached_at=time.time(),
                is_stale=False,
                source="network",
            )

        except Exception as err:
            # 3. Offline fallback: If network fails but we have cached data, use it!
            if cache_exists:
                logger.warning(
                    f"Network fetch failed ({err}). Falling back to cached TLE data."
                )
                content = self.tle_file.read_text(encoding="utf-8")
                name, l1, l2 = parse_tle_text(content)
                cached_at = meta.get("cached_at", self.tle_file.stat().st_mtime)
                return TLERecord(
                    name=name,
                    line1=l1,
                    line2=l2,
                    cached_at=cached_at,
                    is_stale=True,
                    source="stale_cache_fallback",
                )

            raise TLEDownloadError(
                f"Failed to fetch TLE from {self.url} and no cached copy is available: {err}"
            ) from err
