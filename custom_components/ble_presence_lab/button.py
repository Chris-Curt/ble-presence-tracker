"""Manual battery diagnostics and refresh."""
from homeassistant.components.button import ButtonEntity
from homeassistant.helpers.entity import EntityCategory

from .const import DOMAIN


async def async_setup_entry(hass, entry, async_add_entities):
    monitor = hass.data[DOMAIN][entry.entry_id]
    monitor.battery_reader.when_supported(
        lambda: async_add_entities([BatteryProbe(monitor)])
    )


class BatteryProbe(ButtonEntity):
    _attr_name = "Akku-Diagnose"
    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:battery-search"
    _attr_should_poll = False

    def __init__(self, monitor):
        self._address = monitor.address.upper()
        self.reader = monitor.battery_reader
        self._attr_unique_id = f"{self._address.lower()}_battery_probe"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, self._address.lower())},
            "name": monitor.entry.title,
        }
        self._busy = False
        self._attr_extra_state_attributes = {"status": "Bereit"}

    async def async_press(self):
        if self._busy:
            return
        self._busy = True
        self._attr_extra_state_attributes = {"status": "Suche"}
        try:
            self.async_write_ha_state()
            self._attr_extra_state_attributes = await self.reader.read("Manuell")
        finally:
            self._busy = False
            if self.hass is not None:
                self.async_write_ha_state()
