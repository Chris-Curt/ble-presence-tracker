"""Recognition of iTrack-compatible advertising and GATT battery profiles."""

ITRACK_COMPANY_ID = 0x4D4B
BATTERY_SERVICE = "0000180f-0000-1000-8000-00805f9b34fb"


def matches_profile(info) -> bool:
    """Check the payload structure, never infer charge from the advertisement."""
    if BATTERY_SERVICE in {str(u).lower() for u in (getattr(info, "service_uuids", None) or ())}:
        return True
    payload = (getattr(info, "manufacturer_data", None) or {}).get(ITRACK_COMPANY_ID)
    if not isinstance(payload, (bytes, bytearray)) or len(payload) != 8:
        return False
    try:
        address = bytes.fromhex(info.address.replace(":", ""))
    except (AttributeError, ValueError, TypeError):
        return False
    return len(address) == 6 and payload[1:7] == address[::-1]


def schedule_time(index: int) -> tuple[int, int]:
    """Assign one local time per entry, starting at 01:00, two minutes apart."""
    return divmod((60 + index * 2) % 1440, 60)
