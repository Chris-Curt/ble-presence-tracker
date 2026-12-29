"""Simulate the Bluetooth backend, including reconnects and failed reads."""
import asyncio
from datetime import datetime, timezone
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys
from time import monotonic
from types import ModuleType, SimpleNamespace as Obj
from unittest.mock import patch

ROOT = Path(__file__).parents[1] / "custom_components/ble_presence_lab"


def module(name, **kwargs):
    obj = ModuleType(name)
    vars(obj).update(kwargs)
    return obj


def load(name):
    spec = spec_from_file_location("testpkg." + name, ROOT / (name + ".py"))
    mod = module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


async def scenario(mode):
    calls, times, updates, entities, reports = [], [], [], [], []
    address = "02:00:00:00:00:01"
    info = Obj(address=address, device=Obj(address=address), rssi=-50,
               time=monotonic(), source="receiver", service_uuids=[])
    if mode == "stale":
        info.time -= 120
    if mode == "other_address":
        info.device.address = "02:00:00:00:00:02"

    async def connect(*args, **kwargs):
        calls.append("connect")
        async def disconnect():
            calls.append("disconnect")
            client.is_connected = False
        async def read(char):
            if mode == "timeout":
                raise TimeoutError
            return bytes([255 if mode == "invalid" else 60])
        char = Obj(uuid=reader.LEVEL, properties=["read"])
        service = Obj(uuid=battery.BATTERY_SERVICE, characteristics=[char])
        client = Obj(services=[] if mode == "missing" else [service],
                     disconnect=disconnect, read_gatt_char=read, is_connected=True)
        return client

    def track(hass, fn, **kw):
        times.append(kw)
        return times.clear

    modules = {
        "testpkg": module("testpkg"),
        "bleak_retry_connector": module("connector", BleakClientWithServiceCache=object,
                                        establish_connection=connect),
        "homeassistant": module("homeassistant"),
        "homeassistant.components": module("components", bluetooth=Obj(
            async_last_service_info=lambda *a, **k: info)),
        "homeassistant.helpers": module("helpers"),
        "homeassistant.helpers.event": module("event", async_track_time_change=track),
        "homeassistant.util": module("util", dt=Obj(as_local=lambda value: value)),
    }
    with patch.dict(sys.modules, modules):
        load("const")
        battery = load("battery")
        reader = load("daily")
        entry = Obj(entry_id="tag", data={}, title="Tag", async_on_unload=lambda fn: None)
        config = Obj(async_entries=lambda domain: [entry],
                     async_update_entry=lambda e, data: updates.append(data))
        monitor = Obj(hass=Obj(config_entries=config, data={}), entry=entry,
                      address=address, window=Obj(present=mode != "away"))
        probe = reader.BatteryReader(monitor)
        probe.start()
        probe.when_supported(lambda: entities.append("battery"))
        probe.observe(info)
        assert not times and not entities
        info.service_uuids = [battery.BATTERY_SERVICE]
        probe.observe(info)
        probe.observe(info)
        assert times == [dict(hour=1, minute=0, second=0)]
        assert updates == [{"battery_profile": True}] and entities == ["battery"]
        probe.publish = reports.append
        now = datetime.now(timezone.utc)
        await probe.daily(now)
        await probe.daily(now)
        assert len(reports) == 1
        assert reports[0]["gatt_prozent"] == (60 if mode == "success" else None)
        if mode in ("away", "stale", "other_address"):
            assert calls == []
        else:
            assert calls == ["connect", "disconnect"]
        probe.stop()
        assert not times


def test_reader():
    for mode in ("success", "away", "stale", "other_address", "timeout", "invalid", "missing"):
        asyncio.run(scenario(mode))
