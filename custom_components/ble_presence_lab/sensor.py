"""RSSI and battery diagnostic sensors for BLE Presence Tracker."""
from datetime import datetime

from homeassistant.components.sensor import RestoreSensor, SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import BLEPresenceMonitor
from .const import DOMAIN
from homeassistant.util import dt as dt_util


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    monitor = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([BLEPresenceRSSI(monitor)])

    @callback
    def add_battery():
        battery = GattBattery(monitor)
        async_add_entities([battery, LastBatterySuccess(battery)])

    monitor.battery_reader.when_supported(add_battery)


class BLEPresenceRSSI(SensorEntity):
    _attr_has_entity_name = True
    _attr_name = "RSSI"
    _attr_native_unit_of_measurement = "dBm"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_should_poll = False

    def __init__(self, monitor: BLEPresenceMonitor) -> None:
        self.monitor = monitor
        self._attr_unique_id = f"{monitor.address.lower()}_rssi"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, monitor.address.lower())},
            "name": monitor.entry.title,
        }

    @property
    def native_value(self) -> int | None:
        return self.monitor.window.last_rssi

    @property
    def available(self) -> bool:
        return self.monitor.window.online and self.monitor.window.present is True

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self.monitor.subscribe(self.async_write_ha_state))


class BatteryBase(RestoreSensor):
    """Last valid battery value reported by a supported BLE tag."""

    _attr_has_entity_name = True
    _attr_name = "Batterie"
    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_native_unit_of_measurement = "%"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_should_poll = False
    _attr_native_value = None

    def __init__(self, monitor: BLEPresenceMonitor) -> None:
        self.monitor = monitor
        self._attr_unique_id = f"{monitor.address.lower()}_battery"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, monitor.address.lower())},
            "name": monitor.entry.title,
        }
        self._received_at: datetime | None = None


class GattBattery(BatteryBase):
    """Only direct readings are authoritative for compatible trackers."""

    def __init__(self, monitor):
        super().__init__(monitor)
        self.reader = monitor.battery_reader
        self._details = {}
        self.notify_success = None

    @property
    def extra_state_attributes(self):
        return {
            "scheduled_local": f"{self.reader.hour:02d}:{self.reader.minute:02d}",
            "battery_source": "gatt_2a19" if self._received_at else None,
            "last_success": self._received_at.isoformat() if self._received_at else None,
            **self._details,
        }

    @callback
    def _publish(self, report):
        now = dt_util.now()
        self._details = {
            "last_check": now.isoformat(),
            "last_result": report["status"],
            "trigger": report["ausloeser"],
        }
        if "fehler" in report:
            self._details["last_error"] = report["fehler"]
        if "getrennt" in report:
            self._details["disconnected"] = report["getrennt"]
        level = report.get("gatt_prozent")
        if report["status"] == "Gelesen" and type(level) is int and 0 <= level <= 100:
            self._attr_native_value = level
            self._received_at = now
            if self.notify_success is not None:
                self.notify_success()
        self.async_write_ha_state()

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        state = await self.async_get_last_state()
        if state and state.attributes.get("battery_source") == "gatt_2a19":
            try:
                value = int(state.state)
                stamp = datetime.fromisoformat(state.attributes["last_success"])
                if 0 <= value <= 100 and stamp.tzinfo and stamp <= dt_util.now():
                    self._attr_native_value = value
                    self._received_at = stamp
                    if self.notify_success is not None:
                        self.notify_success()
            except (KeyError, TypeError, ValueError, OverflowError):
                pass
        self.reader.publish = self._publish
        self.async_on_remove(self._detach)

    @callback
    def _detach(self):
        self.reader.publish = None



class LastBatterySuccess(SensorEntity):
    """Use the same validated timestamp for restored and fresh readings."""

    _attr_has_entity_name = True
    _attr_name = "Letzte erfolgreiche Akkuprüfung"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_should_poll = False

    def __init__(self, battery: GattBattery):
        self.battery = battery
        monitor = battery.monitor
        self._attr_unique_id = f"{monitor.address.lower()}_battery_last_success"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, monitor.address.lower())},
            "name": monitor.entry.title,
        }

    @property
    def native_value(self) -> datetime | None:
        return self.battery._received_at

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.battery.notify_success = self.async_write_ha_state
        self.async_on_remove(self._detach)

    @callback
    def _detach(self):
        self.battery.notify_success = None
