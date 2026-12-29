"""Pure presentation and selection logic for an on-demand BLE scan.

No connection is opened to a beacon; only cached HA Bluetooth advertisement
metadata updated during the scan window is considered.
"""

from dataclasses import dataclass
from time import monotonic
import re
from typing import Iterable

# Display and memory caps: don't build huge config-flow responses in busy RF areas.
MAX_SCAN_DEVICES = 40
MAX_NAME_LENGTH = 42
MAC_PATTERN = re.compile(r"^(?:[0-9A-F]{2}:){5}[0-9A-F]{2}$")


@dataclass(frozen=True)
class ScanDevice:
    address: str
    name: str
    rssi: int
    source: str
    registered: bool


def clean_name(value: str | None) -> str:
    """Keep Bluetooth-controlled names safe inside a markdown description."""
    if not value:
        return "Unbenanntes BLE-Gerät"
    # Untrusted data must not introduce Markdown markup/links into the UI.
    txt = re.sub(r"[\\`*_{}\[\]()#+.!|<>~\r\n\t]", " ", str(value))
    txt = re.sub(r"\s+", " ", txt).strip()
    return (txt[:MAX_NAME_LENGTH].strip() or "Unbenanntes BLE-Gerät")


def collect_devices(
    infos: Iterable[object],
    *,
    scan_started: float,
    registered_addresses: set[str],
    source_filter: str | None = None,
    now: float | None = None,
) -> list[ScanDevice]:
    """Include only devices with fresh advertisement timestamps from this scan."""
    current = monotonic() if now is None else now
    existing = {a.upper() for a in registered_addresses}
    found: dict[str, ScanDevice] = {}
    for info in infos:
        address = str(getattr(info, "address", "")).upper()
        if not MAC_PATTERN.fullmatch(address):
            continue
        source = str(getattr(info, "source", ""))
        if source_filter and source.upper() != source_filter.upper():
            continue
        observed_at = getattr(info, "time", None)
        if not isinstance(observed_at, (float, int)):
            continue
        # +1 second tolerance for caller/start scheduling and floating clocks.
        if observed_at < scan_started - 1 or observed_at > current + 1:
            continue
        rssi = getattr(info, "rssi", None)
        if not isinstance(rssi, (float, int)) or isinstance(rssi, bool):
            continue
        item = ScanDevice(
            address=address,
            name=clean_name(getattr(info, "name", None)),
            rssi=int(rssi),
            source=source,
            registered=address in existing,
        )
        old = found.get(address)
        if old is None or item.rssi > old.rssi:
            found[address] = item
    return sorted(found.values(), key=lambda d: (-d.rssi, d.address))[:MAX_SCAN_DEVICES]


def describe_devices(devices: list[ScanDevice]) -> str:
    """Return a human-readable sortable results list; stronger signal first."""
    if not devices:
        return "Keine aktuellen Bluetooth-Werbepakete gefunden. Tag näher an den Empfänger legen und den Scan wiederholen."
    lines = []
    for item in devices:
        marker = "✅ Bereits integriert" if item.registered else "🆕 Neu"
        lines.append(
            f"- **{item.rssi} dBm** · {item.name} · `{item.address}` · {marker}"
        )
    return "\n".join(lines)
