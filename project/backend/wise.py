"""Thread-safe WISE response cache shared by course and room endpoints."""

import time
from concurrent.futures import Future
from datetime import datetime, timezone
from threading import RLock
from urllib.error import URLError

from project.uos_api import UosApiClient, UosApiError
from .errors import ApiError


class WiseService:
    def __init__(self, key, timeout, ttl, client=None):
        self.client = client or (UosApiClient(key, timeout=timeout) if key else None)
        self.ttl = ttl
        self.cache = {}
        self.inflight = {}
        self.lock = RLock()
        self.reachable = None

    def _get(self, key, fetch, *, fresh=False):
        # Only requests for the same cache key share a refresh. Never hold the
        # metadata lock during a network call or while waiting on another one.
        with self.lock:
            cached = self.cache.get(key)
            if not fresh and cached and time.monotonic() < cached[0]:
                return cached[1], cached[2]
            pending = self.inflight.get(key)
            owner = pending is None
            if owner:
                pending = self.inflight[key] = Future()
        if not owner:
            return pending.result()
        try:
            rows = self._fetch(fetch)
            fetched_at = datetime.now(timezone.utc).isoformat()
            with self.lock:
                self.reachable = True
                self.cache[key] = (time.monotonic() + self.ttl, rows, fetched_at)
                pending.set_result((rows, fetched_at))
                del self.inflight[key]
            return rows, fetched_at
        except BaseException as exc:
            # Release all waiters even if the owner fails, and allow retries.
            with self.lock:
                pending.set_exception(exc)
                del self.inflight[key]
            raise

    def _fetch(self, fetch):
        if self.client is None:
            raise ApiError(502, "UPSTREAM_ERROR", "학교 API 키가 설정되지 않았습니다.")
        try:
            rows = fetch()
            if not isinstance(rows, list) or any(not isinstance(r, dict) for r in rows):
                raise UosApiError("Invalid response")
            return rows
        except (TimeoutError, UosApiError, OSError) as exc:
            with self.lock:
                self.reachable = False
            cause = exc
            timed_out = False
            while cause is not None:
                timed_out |= isinstance(cause, TimeoutError)
                if isinstance(cause, URLError):
                    timed_out |= isinstance(cause.reason, TimeoutError)
                cause = cause.__cause__
            if timed_out:
                raise ApiError(504, "UPSTREAM_TIMEOUT", "학교 API 응답이 지연되고 있습니다. 잠시 후 다시 시도해 주세요.") from None
            raise ApiError(502, "UPSTREAM_ERROR", "학교 API를 조회할 수 없습니다. 잠시 후 다시 시도해 주세요.") from None

    def timetable(self, year, term, *, fresh=False):
        return self._get(("timetable", year, term), lambda: self.client.timetable_rows(year, term), fresh=fresh)

    def rooms(self, *, fresh=False):
        return self._get(("rooms",), lambda: self.client._building_rows(), fresh=fresh)

    def subjects(self, year, term, name):
        return self._get(("subjects", year, term, name), lambda: self.client._subject_rows(year, term, name))
