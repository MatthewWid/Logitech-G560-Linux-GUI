"""USB lighting control for the Logitech G560."""

from __future__ import annotations

from collections.abc import Mapping
from contextlib import suppress
from enum import IntEnum

import usb.core
import usb.util

VENDOR_ID = 0x046D
PRODUCT_ID = 0x0A78
HID_INTERFACE = 2
REPORT_LENGTH = 20
TRANSFER_TIMEOUT_MS = 1000

RGB = tuple[int, int, int]


class Light(IntEnum):
    """G560 lighting zones, in the order the speaker expects them."""

    FRONT_LEFT = 0x00
    FRONT_RIGHT = 0x01
    BACK_LEFT = 0x02
    BACK_RIGHT = 0x03


class DeviceError(RuntimeError):
    """Raised when the G560 cannot be found or controlled."""


def light_packet(light: Light, color: RGB) -> bytes:
    """Build the 20-byte HID report that sets one zone to a solid color."""
    red, green, blue = color
    if any(not 0 <= channel <= 255 for channel in color):
        raise ValueError(f"Color out of range: {color!r}")
    # 0x11 report ID, 0xff 0x04 0x3a lighting command, zone, solid mode, RGB,
    # then zero padding.
    packet = bytes(
        [
            0x11,
            0xFF,
            0x04,
            0x3A,
            int(light),
            0x01,
            red,
            green,
            blue,
        ]
    )
    return packet.ljust(REPORT_LENGTH, b"\x00")


class G560:
    """Sends lighting commands to a single connected G560."""

    def _find(self) -> usb.core.Device:
        device = usb.core.find(idVendor=VENDOR_ID, idProduct=PRODUCT_ID)
        if device is None:
            raise DeviceError("Logitech G560 not found — check the USB connection.")
        return device

    def apply(self, colors: Mapping[Light, RGB]) -> None:
        """Set each given zone to its color in one claim of the HID interface."""
        try:
            device = self._find()
        except usb.core.USBError as exc:
            raise DeviceError(f"Could not open the Logitech G560: {exc}") from exc

        detached = False
        claimed = False
        try:
            if device.is_kernel_driver_active(HID_INTERFACE):
                device.detach_kernel_driver(HID_INTERFACE)
                detached = True
            usb.util.claim_interface(device, HID_INTERFACE)
            claimed = True
            for light, color in colors.items():
                device.ctrl_transfer(
                    0x21,
                    0x09,
                    0x0211,
                    HID_INTERFACE,
                    light_packet(light, color),
                    timeout=TRANSFER_TIMEOUT_MS,
                )
        except usb.core.USBError as exc:
            raise DeviceError(self._message_for(exc)) from exc
        finally:
            with suppress(usb.core.USBError):
                if claimed:
                    usb.util.release_interface(device, HID_INTERFACE)
                if detached:
                    device.attach_kernel_driver(HID_INTERFACE)
                usb.util.dispose_resources(device)

    @staticmethod
    def _message_for(exc: usb.core.USBError) -> str:
        text = str(exc)
        if "Access" in text or "Permission" in text or "permission" in text:
            return "Permission denied — run scripts/install.sh to install the udev rule."
        return f"Logitech G560 communication failed: {text}"
