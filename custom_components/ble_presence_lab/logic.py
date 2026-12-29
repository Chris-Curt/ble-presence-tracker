"""Pure Python presence state engine, independent of Home Assistant."""
from collections import deque
from datetime import datetime, timezone
from time import monotonic
from typing import Callable


class PresenceWindow:
    """Debounce reception; do not confuse receiver outage with absence."""

    def __init__(
        self,
        timeout: int = 300,
        min_rssi: int = -100,
        confirm_packets: int = 2,
        confirm_window: int = 30,
        clock: Callable[[], float] = monotonic,
    ) -> None:
        self.timeout = timeout
        self.min_rssi = min_rssi
        self.confirm_packets = confirm_packets
        self.confirm_window = confirm_window
        self._clock = clock
        self.online = False
        self._started = self._clock()
        self._last_good: float | None = None
        self._confirmed = False
        self._hits: deque[float] = deque(maxlen=20)
        self.last_seen: datetime | None = None
        self.last_rssi: int | None = None
        self.last_source: str | None = None

    def set_scanners_online(self, online: bool) -> bool:
        """Return whether scanner availability changed."""
        if online == self.online:
            return False
        self.online = online
        # A new scan epoch must not inherit a stale presence decision.
        self._started = self._clock()
        self._last_good = None
        self._confirmed = False
        self._hits.clear()
        return True

    def record(self, rssi: int, source: str | None = None) -> bool:
        """Record an advertisement and return True if accepted."""
        if rssi < self.min_rssi:
            return False
        if not self.online:
            self.set_scanners_online(True)
        now = self._clock()
        if self._last_good is not None and now - self._last_good >= self.timeout:
            self._confirmed = False
            self._hits.clear()
        self._last_good = now
        self.last_seen = datetime.now(timezone.utc)
        self.last_rssi = rssi
        self.last_source = source
        self._hits.append(now)
        while self._hits and now - self._hits[0] > self.confirm_window:
            self._hits.popleft()
        if len(self._hits) >= self.confirm_packets:
            self._confirmed = True
        return True

    @property
    def present(self) -> bool | None:
        """None during scanner outage or initial observation window."""
        if not self.online:
            return None
        now = self._clock()
        if self._last_good is not None and self._confirmed and now - self._last_good < self.timeout:
            return True
        if now - self._started >= self.timeout:
            return False
        if self._last_good is not None and now - self._last_good >= self.timeout:
            return False
        return None

    def expire(self) -> bool:
        """Expire stale packets; return whether the presence state changed."""
        was_present = self.present
        if self._last_good is not None and self._clock() - self._last_good >= self.timeout:
            self._confirmed = False
            self._hits.clear()
        return self.present != was_present
