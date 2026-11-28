"""TLE download and 24-hour caching module.

Handles fetching live orbital elements for the ISS from CelesTrak, caching
them locally with ETag / Last-Modified / timestamp validation, and falling
back gracefully to offline cache during connectivity drops.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json
import logging
import os
from pathlib import Path
import re
import time
from typing import List, Optional, Tuple
import requests

logger = logging.getLogger(__name__)

CELESTRAK_ISS_URL = (
    "https://celestrak.org/NORAD/elements/gp.php?CATNR=25544&FORMAT=tle"
)
DEFAULT_CACHE_TTL_SECONDS = 86400  # 24 hours
MAX_TLE_AGE_DAYS = 14
_CATALOG_ID = r"[0-9A-HJ-NP-Z][0-9]{4}"
_TLE_LINE_1 = re.compile(
    rf"1 {_CATALOG_ID}[A-Z] [0-9A-Z ]{{8}} [0-9]{{5}}\.[0-9]{{8}}"
    r" [ +\-]\.[0-9]{8}( [ +\-][0-9]{5}[+-][0-9]){2} [0-9] [ 0-9]{4}[0-9]"
)
_TLE_LINE_2 = re.compile(
    rf"2 {_CATALOG_ID}( {{1,3}}[0-9]{{1,3}}\.[0-9]{{4}}){{2}}"
    r" [0-9]{7}( {1,3}[0-9]{1,3}\.[0-9]{4}){2} [ 0-9][0-9]\.[0-9]{8}[ 0-9]{5}[0-9]"
)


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

    @property
    def epoch(self) -> datetime:
        """Return the UTC epoch encoded in the orbital elements."""
        return _tle_epoch(self.line1)

    def as_lines(self) -> Tuple[str, str, str]:
        """Return (name, line1, line2)."""
        return self.name, self.line1, self.line2


def _tle_epoch(line1: str) -> datetime:
    year = int(line1[18:20])
    year += 1900 if year >= 57 else 2000
    day = float(line1[20:32])
    start = datetime(year, 1, 1, tzinfo=timezone.utc)
    days_in_year = (datetime(year + 1, 1, 1, tzinfo=timezone.utc) - start).days
    if not 1 <= day < days_in_year + 1:
        raise TLEValidationError("Invalid TLE epoch day")
    return start + timedelta(days=day - 1)


def _valid_checksum(line: str) -> bool:
    return sum(int(c) if c.isdigit() else c == "-" for c in line[:-1]) % 10 == int(line[-1])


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
    elif len(lines) == 3:
        name = lines[0]
        line1, line2 = lines[1], lines[2]
    else:
        raise TLEValidationError(f"Invalid TLE format; expected 2 or 3 lines, got {len(lines)}")

    if (
        len(line1) != 69
        or len(line2) != 69
        or not _TLE_LINE_1.fullmatch(line1)
        or not _TLE_LINE_2.fullmatch(line2)
        or any(line2[start] != " " for start in (16, 25, 33, 42, 51))
    ):
        raise TLEValidationError("Invalid TLE line structure")
    if line1[2:7] != line2[2:7]:
        raise TLEValidationError("TLE lines have different catalog IDs")
    if not (_valid_checksum(line1) and _valid_checksum(line2)):
        raise TLEValidationError("Invalid TLE checksum")
    _tle_epoch(line1)

    return name, line1, line2


class TLECache:
    """Manages downloading, local caching, and offline-fallback for TLEs."""

    def __init__(
        self,
        cache_dir: Optional[Path] = None,
        ttl_seconds: int = DEFAULT_CACHE_TTL_SECONDS,
        url: str = CELESTRAK_ISS_URL,
    ):
        """Initialize TLE cache.

        Args:
            cache_dir: Directory where cached files are stored. Defaults to
                ~/.cache/skypass or $XDG_CACHE_HOME/skypass.
            ttl_seconds: Cache duration in seconds (default: 86400 / 24 hours).
            url: Remote URL to download TLE from.
        """
        if cache_dir is None:
            base_cache = os.environ.get("XDG_CACHE_HOME")
            if base_cache:
                self.cache_dir = Path(base_cache) / "skypass"
            else:
                self.cache_dir = Path.home() / ".cache" / "skypass"
        else:
            self.cache_dir = Path(cache_dir)

        self.ttl_seconds = ttl_seconds
        self.url = url
        self.tle_file = self.cache_dir / "iss_tle.txt"
        self.meta_file = self.cache_dir / "iss_tle_meta.json"

    def _ensure_dir(self) -> None:
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def read_meta(self) -> dict:
        """Read cache metadata."""
        if not self.meta_file.exists():
            return {}
        try:
            with open(self.meta_file, "r", encoding="utf-8") as f:
                meta = json.load(f)
            if not isinstance(meta, dict):
                raise ValueError("expected a JSON object")
            cached_at = meta.get("cached_at")
            if type(cached_at) not in (int, float) or not (0 <= cached_at <= time.time()):
                raise ValueError("invalid cache timestamp")
            if any(meta.get(key) is not None and not isinstance(meta[key], str)
                   for key in ("etag", "last_modified")):
                raise ValueError("invalid cache validators")
            return meta
        except (OSError, ValueError) as e:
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
        return bool(meta) and time.time() - meta["cached_at"] < self.ttl_seconds

    def get_tle(
        self, force_refresh: bool = False, timeout: float = 10.0, *, allow_stale: bool = False
    ) -> TLERecord:
        """Retrieve TLE, from cache if fresh, or from network if expired.

        Args:
            force_refresh: Force network request regardless of cache age.
            timeout: Network request timeout in seconds.
            allow_stale: Accept orbital elements older than the maximum epoch age.

        Returns:
            TLERecord containing validated TLE data.
        """
        record = self._get_tle(force_refresh, timeout)
        age = (time.time() - record.epoch.timestamp()) / 86400
        if age > MAX_TLE_AGE_DAYS:
            message = f"TLE epoch {record.epoch.isoformat()} is {age:.1f} days old (limit: {MAX_TLE_AGE_DAYS})"
            if not allow_stale:
                raise TLEValidationError(message)
            logger.warning(message)
            record.is_stale = True
        return record

    def _get_tle(self, force_refresh: bool, timeout: float) -> TLERecord:
        meta = self.read_meta()
        cache_exists = self.tle_file.exists()
        # 1. Cache hit within 24h
        if cache_exists and meta and time.time() - meta["cached_at"] < self.ttl_seconds and not force_refresh:
            try:
                content = self.tle_file.read_text(encoding="utf-8")
                name, l1, l2 = parse_tle_text(content)
                cached_at = meta["cached_at"]
                record = TLERecord(
                    name=name,
                    line1=l1,
                    line2=l2,
                    cached_at=cached_at,
                    is_stale=False,
                    source="cache",
                )
                if time.time() - record.epoch.timestamp() <= MAX_TLE_AGE_DAYS * 86400:
                    return record
            except (OSError, ValueError, TLEValidationError) as e:
                logger.warning(f"Failed to read existing cache: {e}. Refetching.")
                meta = {}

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
                try:
                    content = self.tle_file.read_text(encoding="utf-8")
                    cached_at = meta["cached_at"] if meta else self.tle_file.stat().st_mtime
                except (OSError, ValueError) as cache_err:
                    raise TLEDownloadError(f"Could not read fallback TLE cache: {cache_err}") from err
                name, l1, l2 = parse_tle_text(content)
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
