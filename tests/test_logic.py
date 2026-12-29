import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("logic", Path(__file__).parents[1] / "custom_components" / "ble_presence_lab" / "logic.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
PresenceWindow = module.PresenceWindow


def test_present_and_away_and_reconfirm():
    t = [0]
    w = PresenceWindow(timeout=100, confirm_packets=2, clock=lambda: t[0])
    assert w.present is None
    w.set_scanners_online(True)
    assert w.record(-80)
    assert w.present is None
    t[0] = 10
    assert w.record(-85)
    assert w.present is True
    t[0] = 111
    assert w.present is False
    w.expire()
    w.record(-70)
    assert w.present is False
    t[0] = 112
    w.record(-71)
    assert w.present is True


def test_receiver_outage_never_becomes_absence():
    t = [0]
    w = PresenceWindow(timeout=60, confirm_packets=1, clock=lambda: t[0])
    w.set_scanners_online(True)
    w.record(-75)
    assert w.present is True
    w.set_scanners_online(False)
    t[0] = 3600
    assert w.present is None
    w.set_scanners_online(True)
    assert w.present is None
    t[0] += 60
    assert w.present is False


def test_rssi_filter_and_initial_timeout():
    t = [0]
    w = PresenceWindow(timeout=60, min_rssi=-90, confirm_packets=2, clock=lambda: t[0])
    w.set_scanners_online(True)
    assert not w.record(-99)
    t[0] += 60
    assert w.present is False
    assert w.record(-80)
    assert w.present is False
    t[0] += 1
    assert w.record(-80)
    assert w.present is True
