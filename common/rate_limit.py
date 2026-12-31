"""Pace every physical request, including redirects and connection retries."""

from collections import deque
import contextlib
import contextvars
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import math
import re
import time

_COLLECTION_SECONDS = 5 * 3600
_window = contextvars.ContextVar("collection_window", default=None)


class CollectionStopped(RuntimeError):
    """Collection ran out of time. Keep verified progress for publication."""


class _Window:
    def __init__(self, seconds):
        if not (0 <= seconds <= _COLLECTION_SECONDS):
            raise ValueError("Invalid remaining collection time")
        self.deadline = time.monotonic() + seconds

    def remaining(self):
        """Seconds to pass to the next serialized worker, including zero."""
        return max(0.0, self.deadline - time.monotonic())

    def check(self, seconds=0):
        """Check before work, including any wait and request timeout."""
        if not math.isfinite(seconds) or seconds < 0:
            raise ValueError("Invalid collection duration")
        if self.remaining() <= seconds:
            raise CollectionStopped("Insufficient collection time remaining")


@contextlib.contextmanager
def collection_window(remaining=_COLLECTION_SECONDS):
    """Wrap access, robots and collection, starting before creating clients.

    Keep verified records in a caller-owned accumulator. On interruption,
    retain those records and the failure state. Save window.remaining() in
    the existing handoff alongside publisher timing. Resume with that value
    on the next worker. Format and publish outside this scope.
    """
    if _window.get() is not None:
        raise RuntimeError("Collection window already active")
    window = _Window(remaining)
    token = _window.set(window)
    try:
        yield window
    finally:
        _window.reset(token)


def _integer(value):
    if value and re.fullmatch(r"[0-9]{1,11}", value.strip()):
        return int(value)
    return None


def _retry_delay(value):
    if not value:
        return None
    seconds = _integer(value)
    if seconds is not None:
        return seconds
    try:
        until = parsedate_to_datetime(value)
        if until.tzinfo and until.timestamp() > time.time():
            return until.timestamp() - time.time()
    except (TypeError, ValueError, OverflowError, OSError):
        pass
    return None


class RateLimit:
    """One serialized publisher budget. No persisted request ledger is required."""

    def __init__(self, retry_at=None, strikes=0):
        self.starts = deque(maxlen=5)
        self.last = self.last_page = -math.inf
        self.robots_delay = 0.0
        self.inventory_pause = None
        self.explicit_delay = False
        self.quota_interval = None
        self.quota_until = 0
        self._window = _window.get()
        self._collect_until = (
            self._window.deadline if self._window is not None
            else time.monotonic() + 160 * 60
        )
        self.retry_at = retry_at if isinstance(retry_at, (int, float)) and (
            math.isfinite(retry_at) and 0 <= retry_at < 253402300799) else 0
        self.strikes = strikes if isinstance(strikes, int) and strikes > 0 else 0

    @property
    def collect_until(self):
        """A shorter worker deadline can never extend the source window."""
        if self._window is None:
            return self._collect_until
        return min(self._collect_until, self._window.deadline)

    @collect_until.setter
    def collect_until(self, deadline):
        self._collect_until = deadline

    def _delay(self, inventory, now, wall):
        if wall >= self.quota_until:
            self.quota_interval = None
        default = not self.explicit_delay and not self.quota_interval
        gap = max(self.robots_delay, self.quota_interval or (12.2 if default else 0))
        delay = max(0, self.retry_at - wall, self.last + gap - now)
        if default and len(self.starts) == 5:
            delay = max(delay, self.starts[0] + 60 - now)
        if inventory and default:
            delay = max(delay, self.last_page + 30 - now)
        return delay

    def next_request_at(self, inventory=False):
        """UTC epoch for handoff, including pacing on the monotonic clock."""
        wall = time.time()
        delay = self._delay(inventory, time.monotonic(), wall)
        return max(self.retry_at, wall + delay) if delay else self.retry_at

    def wait(self, inventory, timeout=90):
        """Reserve the request timeout before sleeping or starting a request."""
        if not math.isfinite(timeout) or timeout < 0:
            raise ValueError("Invalid request timeout")
        while True:
            now = time.monotonic()
            wall = time.time()
            delay = self._delay(inventory, now, wall)
            finish = now + delay + timeout
            deadline = self.collect_until
            if finish > deadline or (
                self._window is not None and finish == deadline
            ):
                # Existing collectors use this prefix to stop the whole scan.
                resume = "the next run (insufficient collection time)"
                if delay:
                    self.retry_at = max(self.retry_at, wall + delay)
                    if self.retry_at < 253402300799:
                        resume = datetime.fromtimestamp(
                            self.retry_at, timezone.utc
                        ).isoformat()
                raise CollectionStopped(
                    f"Publisher requests deferred until {resume}"
                )
            if not delay:
                break
            time.sleep(delay)
        self.starts.append(now)
        self.explicit_delay = False

    def complete(self, inventory, transport_error=False):
        self.last = time.monotonic()
        if inventory:
            self.last_page = self.last
            has_timing = self.explicit_delay or self.quota_until > time.time()
            if self.inventory_pause is not None and (transport_error or not has_timing):
                pause = self.inventory_pause(self.last - self.starts[-1])
                self.retry_at = max(self.retry_at, time.time() + pause)

    def observe(self, status, headers):
        """Use explicit windows when provided. A bare quota has no time unit."""
        now = time.time()
        retry = _retry_delay(headers.get("Retry-After"))
        if status == 429:
            if retry is None:
                retry = 1800 * 2 ** min(self.strikes, 6)
            self.strikes += 1
        if retry is not None:
            self.retry_at = max(self.retry_at, now + retry)
            self.explicit_delay = True

        windows = []
        policy = headers.get("RateLimit-Policy") or headers.get("RateLimit-Limit", "")
        for value in policy.split(","):
            match = re.fullmatch(r"\s*(\d{1,9})\s*;\s*w\s*=\s*(\d{1,9})\s*", value)
            if match and int(match[1]) and int(match[2]):
                seconds = int(match[2])
                windows.append((seconds / int(match[1]), now + seconds))
        for prefix in ("RateLimit-", "X-RateLimit-"):
            remaining = _integer(headers.get(prefix + "Remaining"))
            reset = _integer(headers.get(prefix + "Reset"))
            if remaining is None or reset is None:
                continue
            seconds = reset - now if reset >= 1_000_000_000 else reset
            if seconds <= 0:
                continue
            if not remaining:
                self.retry_at = max(self.retry_at, now + seconds)
                self.explicit_delay = True
            else:
                limit = _integer(headers.get(prefix + "Limit"))
                gap = seconds / remaining
                if (limit and remaining <= limit) or gap >= 30:
                    windows.append((gap, now + seconds))
        if self.quota_interval and self.quota_until > now:
            windows.append((self.quota_interval, self.quota_until))
        if windows:
            self.quota_interval, self.quota_until = max(windows)
