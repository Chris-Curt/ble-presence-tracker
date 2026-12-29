import importlib.util
from pathlib import Path
from types import SimpleNamespace

spec = importlib.util.spec_from_file_location("scan", Path(__file__).parents[1] / "custom_components" / "ble_presence_lab" / "scan.py")
module = importlib.util.module_from_spec(spec)
import sys
sys.modules['scan'] = module
spec.loader.exec_module(module)


def dev(address, name, rssi, t, src='proxy'):
    return SimpleNamespace(address=address, name=name, rssi=rssi, time=t, source=src)


def test_recent_sorted_and_integrated():
    mac1 = 'AA:BB:CC:00:00:01'
    mac2 = 'AA:BB:CC:00:00:02'
    mac3 = 'AA:BB:CC:00:00:03'
    devices = module.collect_devices([
        dev(mac1, 'Known', -80, 101),
        dev(mac2, 'New', -40, 107),
        dev(mac3, 'Stale', -10, 95),
    ], scan_started=100, now=108, registered_addresses={mac1})
    assert [d.address for d in devices] == [mac2, mac1]
    assert devices[1].registered is True
    assert devices[0].registered is False
    text = module.describe_devices(devices)
    assert 'Bereits integriert' in text and 'Neu' in text
    assert '-40 dBm' in text


def test_invalid_and_wrong_scanner_ignored():
    r=module.collect_devices([
        dev('random', 'Apple', -20, 110),
        dev('AA:BB:CC:00:00:01', 'Different proxy', -20, 110, 'other'),
        dev('AA:BB:CC:00:00:02', 'Good', -99, 106),
        dev('AA:BB:CC:00:00:03', 'Future', -10, 120),
        dev('AA:BB:CC:00:00:04', 'Old', -10, 95),
    ], scan_started=100, now=110, source_filter='proxy', registered_addresses=set())
    assert len(r) == 1 and r[0].rssi == -99


def test_name_sanitized_and_duplicate_strongest_wins():
    mac='AA:BB:CC:00:00:01'
    r=module.collect_devices([
        dev(mac, '<script>[evil](url)', -70, 104),
        dev(mac, None, -45, 106),
    ],scan_started=100,now=108,registered_addresses=set())
    assert len(r)==1 and r[0].rssi == -45
    assert not any(mark in module.clean_name('<test>[bad](url)') for mark in '<>[]()')


def test_empty_results():
    assert 'Keine aktuellen' in module.describe_devices([])
