"""Configuration and BLE device scan for BLE Presence Tracker."""
import asyncio
import logging
import re
from time import monotonic
from typing import Any

import voluptuous as vol
from homeassistant.components import bluetooth
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import callback
from homeassistant.helpers.selector import NumberSelector, NumberSelectorConfig, NumberSelectorMode

from .const import (
    CONF_ADDRESS,
    CONF_AWAY_TIMEOUT,
    CONF_CONFIRM_PACKETS,
    CONF_MIN_RSSI,
    CONF_NAME,
    DEFAULT_AWAY_TIMEOUT,
    DEFAULT_CONFIRM_PACKETS,
    DEFAULT_MIN_RSSI,
    DOMAIN,
)
from .scan import ScanDevice, clean_name, collect_devices, describe_devices

_LOGGER = logging.getLogger(__name__)
MAC_PATTERN = re.compile(r"^(?:[0-9A-F]{2}:){5}[0-9A-F]{2}$")
SCAN_SECONDS = 8
SCAN_AGAIN = "__scan_again__"
SCAN_DONE = "__done__"
SELECTED = "choice"


def options_schema(options: dict[str, Any]) -> vol.Schema:
    """Show the selected number beside each slider."""
    fields = {}
    for key, default, low, high, unit in (
        (CONF_AWAY_TIMEOUT, DEFAULT_AWAY_TIMEOUT, 60, 3600, "s"),
        (CONF_MIN_RSSI, DEFAULT_MIN_RSSI, -110, -40, "dBm"),
        (CONF_CONFIRM_PACKETS, DEFAULT_CONFIRM_PACKETS, 1, 5, None),
    ):
        config = NumberSelectorConfig(
            min=low, max=high, step=1, mode=NumberSelectorMode.SLIDER
        )
        if unit:
            config["unit_of_measurement"] = unit
        fields[vol.Required(key, default=int(options.get(key, default)))] = NumberSelector(config)
    return vol.Schema(fields)


def registered_addresses(hass) -> set[str]:
    """Find own entries, independent of registry display names and entity IDs."""
    return {
        str(entry.data.get(CONF_ADDRESS, "")).upper()
        for entry in hass.config_entries.async_entries(DOMAIN)
    }


async def scan_devices(hass) -> list[ScanDevice]:
    """Request a brief scan, then inspect only packets from that period.

    Use HA's shared Bluetooth manager, never a separate Bleak scanner.
    """
    if bluetooth.async_scanner_count(hass, connectable=False) < 1:
        return []
    start = monotonic()
    try:
        # Introduced in newer HA Core versions. Fall back to passive listening
        # when the API isn't available, without opening a second BLE scanner.
        request_scan = getattr(bluetooth, "async_request_active_scan", None)
        if request_scan is not None:
            await request_scan(hass, duration=SCAN_SECONDS)
        else:
            await asyncio.sleep(SCAN_SECONDS)
    except (TimeoutError, RuntimeError, ValueError) as exc:
        _LOGGER.warning("Active Bluetooth scan unavailable: %s", exc)
        # Cached packets may still be fresh; no stale devices are accepted.
    return collect_devices(
        bluetooth.async_discovered_service_info(hass, connectable=False),
        scan_started=start,
        now=monotonic(),
        registered_addresses=registered_addresses(hass),
    )


def scan_choices(devices: list[ScanDevice], *, read_only: bool) -> dict[str, str]:
    choices = {SCAN_AGAIN: "🔄 Erneut scannen"}
    if not read_only:
        for item in devices:
            if not item.registered:
                choices[item.address] = f"{item.rssi} dBm · {item.name} · {item.address}"
    else:
        choices[SCAN_DONE] = "Fertig"
    return choices


class BLEPresenceConfigFlow(ConfigFlow, domain=DOMAIN):
    """New trackers: scan and pick, or enter their address manually."""
    VERSION = 1

    def __init__(self) -> None:
        self._scan_results: list[ScanDevice] = []
        self._selected: ScanDevice | None = None

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        # Preserve compatibility with tools that submit the old config directly.
        if user_input is not None and CONF_ADDRESS in user_input:
            return await self.async_step_manual(user_input)
        return self.async_show_menu(step_id="user", menu_options=["scan", "manual"])

    async def async_step_manual(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            address = str(user_input.get(CONF_ADDRESS, "")).strip().upper()
            name = str(user_input.get(CONF_NAME, "")).strip()
            if not MAC_PATTERN.fullmatch(address):
                errors[CONF_ADDRESS] = "invalid_address"
            elif not name:
                errors[CONF_NAME] = "invalid_name"
            else:
                await self.async_set_unique_id(address)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=name, data={CONF_ADDRESS: address, CONF_NAME: name})
        return self.async_show_form(
            step_id="manual",
            data_schema=vol.Schema({vol.Required(CONF_NAME): str, vol.Required(CONF_ADDRESS): str}),
            errors=errors,
        )

    async def async_step_scan(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            choice = user_input.get(SELECTED, SCAN_AGAIN)
            if choice != SCAN_AGAIN:
                self._selected = next((item for item in self._scan_results if item.address == choice and not item.registered), None)
                if self._selected is None or choice in registered_addresses(self.hass):
                    return self.async_abort(reason="already_configured")
                return await self.async_step_name()
        if bluetooth.async_scanner_count(self.hass, connectable=False) < 1:
            return self.async_abort(reason="no_scanner")
        self._scan_results = await scan_devices(self.hass)
        return self.async_show_form(
            step_id="scan",
            data_schema=vol.Schema({vol.Required(SELECTED, default=SCAN_AGAIN): vol.In(scan_choices(self._scan_results, read_only=False))}),
            description_placeholders={"devices": describe_devices(self._scan_results)},
        )

    async def async_step_name(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        device = self._selected
        if device is None:
            return self.async_abort(reason="no_device")
        errors: dict[str, str] = {}
        if user_input is not None:
            name = str(user_input.get(CONF_NAME, "")).strip()
            if not name:
                errors[CONF_NAME] = "invalid_name"
            elif device.address in registered_addresses(self.hass):
                return self.async_abort(reason="already_configured")
            else:
                await self.async_set_unique_id(device.address)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=name,
                    data={CONF_ADDRESS: device.address, CONF_NAME: name},
                )
        suggested = device.name if device.name != "Unbenanntes BLE-Gerät" else f"BLE Tag {device.address[-5:].replace(':', '')}"
        return self.async_show_form(
            step_id="name",
            data_schema=vol.Schema({vol.Required(CONF_NAME, default=suggested): str}),
            errors=errors,
            description_placeholders={"address": device.address, "rssi": str(device.rssi)},
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> "BLEPresenceOptionsFlow":
        return BLEPresenceOptionsFlow()


class BLEPresenceOptionsFlow(OptionsFlowWithReload):
    """Allow existing users to inspect live devices without adding a tag."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        # Compatibility with a previously opened options form from 0.1.3.
        if user_input is not None and CONF_AWAY_TIMEOUT in user_input:
            return self.async_create_entry(data={
                key: int(user_input[key])
                for key in (CONF_AWAY_TIMEOUT, CONF_MIN_RSSI, CONF_CONFIRM_PACKETS)
            })
        return self.async_show_menu(step_id="init", menu_options=["settings", "scan"])

    async def async_step_settings(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data={
                key: int(user_input[key])
                for key in (CONF_AWAY_TIMEOUT, CONF_MIN_RSSI, CONF_CONFIRM_PACKETS)
            })
        return self.async_show_form(
            step_id="settings",
            data_schema=options_schema(dict(self.config_entry.options)),
        )

    async def async_step_scan(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None and user_input.get(SELECTED) == SCAN_DONE:
            return self.async_abort(reason="scan_complete")
        if bluetooth.async_scanner_count(self.hass, connectable=False) < 1:
            return self.async_abort(reason="no_scanner")
        devices = await scan_devices(self.hass)
        return self.async_show_form(
            step_id="scan",
            data_schema=vol.Schema({vol.Required(SELECTED, default=SCAN_AGAIN): vol.In(scan_choices(devices, read_only=True))}),
            description_placeholders={"devices": describe_devices(devices)},
        )
