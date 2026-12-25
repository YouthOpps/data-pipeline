"""Pace every physical request, including redirects and connection retries."""

from collections import deque
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import math
import re
import time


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
        self.collect_until = time.monotonic() + 160 * 60
        self.retry_at = retry_at if isinstance(retry_at, (int, float)) and (
            math.isfinite(retry_at) and 0 <= retry_at < 253402300799) else 0
        self.strikes = strikes if isinstance(strikes, int) and strikes > 0 else 0

    def wait(self, inventory):
        now = time.monotonic()
        if time.time() >= self.quota_until:
            self.quota_interval = None
        default = not self.explicit_delay and not self.quota_interval
        gap = max(self.robots_delay, self.quota_interval or (12.2 if default else 0))
        delay = max(self.retry_at - time.time(), self.last + gap - now)
        if default and len(self.starts) == 5:
            delay = max(delay, self.starts[0] + 60 - now)
        if inventory and default:
            delay = max(delay, self.last_page + 30 - now)
        if now + delay + 90 > self.collect_until:
            resume = time.time() + delay
            self.retry_at = max(self.retry_at, resume)
            until = datetime.fromtimestamp(resume, timezone.utc).isoformat()
            raise RuntimeError(f"Publisher requests deferred until {until}")
        if delay > 0:
            time.sleep(delay)
        self.starts.append(time.monotonic())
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
