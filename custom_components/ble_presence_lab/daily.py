"""Read the GATT Battery Level on compatible BLE trackers."""
import asyncio
from time import monotonic

from bleak_retry_connector import BleakClientWithServiceCache, establish_connection
from homeassistant.components import bluetooth
from homeassistant.helpers.event import async_track_time_change
from homeassistant.util import dt as dt_util

from .battery import BATTERY_SERVICE, matches_profile, schedule_time
from .const import DOMAIN

LEVEL = "00002a19-0000-1000-8000-00805f9b34fb"


class BatteryReader:
    def __init__(self, monitor):
        self.monitor = monitor
        self.hass = monitor.hass
        self._address = monitor.address.upper()
        self._title = monitor.entry.title
        self.supported = bool(monitor.entry.data.get("battery_profile"))
        self._callbacks = []
        self.hour = self.minute = None
        self._cancel_timer = None
        self.lock = self.hass.data.setdefault(DOMAIN + "_battery_lock", asyncio.Lock())
        self.publish = None
        self.last_day = None
        self.busy = False
        self.active = True

    def start(self):
        self.monitor.entry.async_on_unload(self.stop)
        if self.supported:
            self._schedule()

    def _schedule(self):
        entries = self.hass.config_entries.async_entries(DOMAIN)
        order = [entry.entry_id for entry in entries]
        self.hour, self.minute = schedule_time(order.index(self.monitor.entry.entry_id))
        self._cancel_timer = async_track_time_change(
            self.hass, self.daily, hour=self.hour, minute=self.minute, second=0
        )

    def when_supported(self, add_entities):
        if self.supported:
            add_entities()
        else:
            self._callbacks.append(add_entities)

    def observe(self, info):
        """Detect the protocol without any predefined tracker or scanner addresses."""
        if self.supported or not self.active or not matches_profile(info):
            return
        if info.address.upper() != self._address:
            return
        self.supported = True
        entry = self.monitor.entry
        self.hass.config_entries.async_update_entry(
            entry, data={**entry.data, "battery_profile": True}
        )
        self._schedule()
        for add_entities in self._callbacks:
            add_entities()
        self._callbacks.clear()

    def stop(self):
        self.active = False
        self.publish = None
        self._callbacks.clear()
        if self._cancel_timer is not None:
            self._cancel_timer()
            self._cancel_timer = None

    async def daily(self, now):
        day = dt_util.as_local(now).date()
        if not self.supported or day == self.last_day or not self.active:
            return
        self.last_day = day
        await self.read("Zeitplan")

    async def read(self, trigger):
        report = {"status": "Suche", "gatt_prozent": None, "ausloeser": trigger}
        if self.busy or not self.active or not self.supported:
            report["status"] = "Nicht verfügbar oder bereits aktiv"
            return report
        self.busy = True
        try:
            async with self.lock:
                if not self.active:
                    return report
                if self.monitor.window.present is not True:
                    report["status"] = "Übersprungen – Anwesenheit nicht bestätigt"
                else:
                    await self._probe(report)
        except Exception as exc:
            report["fehler"] = type(exc).__name__
            report["status"] = "Fehler bei " + report["status"]
        finally:
            self.busy = False
        if self.active and self.publish is not None:
            self.publish(report)
        return report

    async def _probe(self, report):
        info = bluetooth.async_last_service_info(self.hass, self._address, connectable=True)
        if not info or not 0 <= monotonic() - info.time <= 90:
            report["status"] = "Kein aktuelles Signal eines verbindungsfähigen Empfängers"
            return
        if info.address.upper() != self._address or info.device.address.upper() != self._address:
            report["status"] = "Geräteadresse stimmt nicht überein"
            return
        report.update(rssi_dbm=info.rssi)
        report["status"] = "Verbindungsaufbau"
        client = None
        try:
            async with asyncio.timeout(55):
                client = await establish_connection(
                    BleakClientWithServiceCache, info.device, self._title,
                    max_attempts=2,
                )
                report["status"] = "Diensterkennung"
                report["dienste"] = [s.uuid for s in client.services]
                report["merkmale"] = [
                    f"{c.uuid} ({', '.join(c.properties)})"
                    for s in client.services for c in s.characteristics
                ]
                report["status"] = "Kein Battery Level gefunden"
                for service in client.services:
                    if service.uuid.lower() != BATTERY_SERVICE:
                        continue
                    for char in service.characteristics:
                        if char.uuid.lower() != LEVEL:
                            continue
                        if "read" not in char.properties:
                            report["status"] = "Battery Level nicht lesbar"
                            continue
                        report["status"] = "Akkustand lesen"
                        raw = await client.read_gatt_char(char)
                        report["gatt_hex"] = raw.hex()
                        if len(raw) == 1 and raw[0] <= 100:
                            report.update(status="Gelesen", gatt_prozent=raw[0])
                        else:
                            report["status"] = "Ungültiger Messwert"
                        return
        finally:
            if client is not None:
                try:
                    async with asyncio.timeout(8):
                        await client.disconnect()
                except Exception as exc:
                    report["trennfehler"] = type(exc).__name__
                report["getrennt"] = not client.is_connected
