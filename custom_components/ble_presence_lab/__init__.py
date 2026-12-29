"""BLE presence from the shared Home Assistant Bluetooth advertisement stream."""
from datetime import timedelta
from time import monotonic
from typing import Callable

from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_track_time_interval

from .const import (
    CONF_ADDRESS,
    CONF_AWAY_TIMEOUT,
    CONF_CONFIRM_PACKETS,
    CONF_MIN_RSSI,
    DEFAULT_AWAY_TIMEOUT,
    DEFAULT_CONFIRM_PACKETS,
    DEFAULT_MIN_RSSI,
    DOMAIN,
    UPDATE_INTERVAL_SECONDS,
)
from .logic import PresenceWindow
from .daily import BatteryReader

PLATFORMS = ["device_tracker", "sensor", "button"]


class BLEPresenceMonitor:
    """Track advertisements without opening GATT connections or a second scanner."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.address = entry.data[CONF_ADDRESS]
        opts = entry.options
        self.window = PresenceWindow(
            timeout=opts.get(CONF_AWAY_TIMEOUT, DEFAULT_AWAY_TIMEOUT),
            min_rssi=opts.get(CONF_MIN_RSSI, DEFAULT_MIN_RSSI),
            confirm_packets=opts.get(CONF_CONFIRM_PACKETS, DEFAULT_CONFIRM_PACKETS),
        )
        self._listeners: set[Callable[[], None]] = set()
        self._last_publish = 0.0
        self._last_emitted_state: bool | None = None
        self._last_emitted_online: bool = False
        self._last_info_time: float = 0.0

    @callback
    def subscribe(self, fn: Callable[[], None]) -> Callable[[], None]:
        self._listeners.add(fn)
        return lambda: self._listeners.discard(fn)

    @callback
    def _notify(self) -> None:
        self._last_emitted_state = self.window.present
        self._last_emitted_online = self.window.online
        for fn in tuple(self._listeners):
            fn()

    @callback
    def _advertisement(self, info: bluetooth.BluetoothServiceInfoBleak) -> None:
        if info.address.upper() != self.address:
            return
        self.battery_reader.observe(info)
        self._last_info_time = max(self._last_info_time, info.time)
        old_state = self.window.present
        old_online = self.window.online
        old_rssi = self.window.last_rssi
        if not self.window.record(info.rssi, info.source):
            return
        now = monotonic()
        if (
            old_state != self.window.present
            or old_online != self.window.online
            or old_rssi is None
            or abs(info.rssi - old_rssi) >= 5
            or now - self._last_publish > 30
        ):
            self._last_publish = now
            self._notify()

    @callback
    def _tick(self, _now=None) -> None:
        self.window.set_scanners_online(
            bluetooth.async_scanner_count(self.hass, connectable=False) > 0
        )
        # Recover from ESPHome scanner reconnects without treating stale cached
        # service info as new reception. The timestamp uses monotonic seconds.
        latest = bluetooth.async_last_service_info(
            self.hass, self.address, connectable=False
        )
        if self.window.online and latest is not None:
            seen_age = monotonic() - latest.time
            if 0 <= seen_age <= 20 and latest.time > self._last_info_time:
                self._advertisement(latest)
        self.window.expire()
        if (
            self._last_emitted_online != self.window.online
            or self._last_emitted_state != self.window.present
        ):
            self._notify()

    @callback
    def start(self) -> None:
        self._tick()
        # This subscriber receives repeats, not only changed advertisements.
        self.entry.async_on_unload(
            bluetooth.async_register_advertisement_callback(
                self.hass, self._advertisement, self.address
            )
        )
        self.entry.async_on_unload(
            async_track_time_interval(
                self.hass, self._tick, timedelta(seconds=UPDATE_INTERVAL_SECONDS)
            )
        )


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Load one individually configurable BLE beacon."""
    monitor = BLEPresenceMonitor(hass, entry)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = monitor
    monitor.battery_reader = BatteryReader(monitor)
    monitor.battery_reader.start()
    monitor.start()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload the tracker and cleanly release callbacks."""
    if result := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    return result
