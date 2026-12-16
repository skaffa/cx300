"""cx300 - Polycom CX300 (R2) USB phone on Linux: handset, keys, display and LEDs."""
from .device import CX300, CX300Error, DeviceDisconnected, DeviceNotFound, find_devices
from .protocol import ALL_EVENTS, Event
from . import audio, charset
from .languages import get_languages

__all__ = ["CX300", "CX300Error", "DeviceDisconnected", "DeviceNotFound",
           "find_devices", "Event", "ALL_EVENTS", "audio", "charset", "get_languages"]
__version__ = "0.1.0"
