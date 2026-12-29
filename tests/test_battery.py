"""Public tests use synthetic addresses and packets only."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from types import SimpleNamespace as Obj

spec = spec_from_file_location("battery", Path(__file__).parents[1] /
                               "custom_components/ble_presence_lab/battery.py")
battery = module_from_spec(spec)
spec.loader.exec_module(battery)


def test_matching_payload_independent_of_name_or_advertised_charge():
    address = bytes.fromhex("020000000001")
    data = b"\x82" + address[::-1] + bytes([100])
    packet = Obj(address=address.hex(":"), manufacturer_data={0x4D4B: data})
    assert battery.matches_profile(packet)
    packet.address = "02:00:00:00:00:02"
    assert not battery.matches_profile(packet)


def test_generic_battery_service():
    assert battery.matches_profile(Obj(service_uuids=[battery.BATTERY_SERVICE.upper()]))


def test_unrelated_or_incomplete_advertisements():
    assert not battery.matches_profile(Obj(service_uuids=["0000feed-0000-1000-8000-00805f9b34fb"]))
    assert not battery.matches_profile(Obj(manufacturer_data={0x4D4B: b"short"}))
    assert not battery.matches_profile(Obj())


def test_schedule():
    assert [battery.schedule_time(i) for i in [0, 1, 2, 30]] == [(1, 0), (1, 2), (1, 4), (2, 0)]
