"""Device trackers for BLE Presence Tracker."""
from homeassistant.components.device_tracker import BaseScannerEntity, SourceType
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import BLEPresenceMonitor
from .const import DOMAIN


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([BLEPresenceTracker(hass.data[DOMAIN][entry.entry_id])])


class BLEPresenceTracker(BaseScannerEntity):
    """True home/away only when evidence is sufficient."""

    _attr_has_entity_name = True
    _attr_name = "Anwesenheit"
    _attr_source_type = SourceType.BLUETOOTH_LE
    _attr_entity_registry_enabled_default = True
    _attr_should_poll = False

    def __init__(self, monitor: BLEPresenceMonitor) -> None:
        self.monitor = monitor
        self._attr_unique_id = f"{monitor.address.lower()}_presence"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, monitor.address.lower())},
            name=monitor.entry.title,
            manufacturer="BLE",
            model="Advertisement tracker",
        )

    @property
    def available(self) -> bool:
        # Unknown initial state must not be interpreted as absent.
        return self.monitor.window.online and self.monitor.window.present is not None

    @property
    def is_connected(self) -> bool | None:
        return self.monitor.window.present

    @property
    def extra_state_attributes(self) -> dict:
        window = self.monitor.window
        return {
            "ble_address": self.monitor.address,
            "last_seen": window.last_seen.isoformat() if window.last_seen else None,
            "last_rssi_dbm": window.last_rssi,
            "last_receiver": window.last_source,
            "away_timeout_seconds": window.timeout,
            "min_rssi_dbm": window.min_rssi,
        }

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self.monitor.subscribe(self.async_write_ha_state))
