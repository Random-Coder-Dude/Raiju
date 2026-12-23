import os
import select
import struct
import threading
from typing import Callable

from .protocol import (
    DUALSENSE_PID,
    DUALSENSE_REPORT_DESCRIPTOR,
    SONY_VID,
    pack_input_report,
)

UHID_CREATE2 = 11
UHID_DESTROY = 1
UHID_OUTPUT = 6
UHID_INPUT2 = 12
UHID_GET_REPORT = 9
UHID_GET_REPORT_REPLY = 10
BUS_USB = 0x03

class VirtualDualSenseUHID:
    """Registers a virtual Sony DualSense USB HID device with the Linux kernel via /dev/uhid."""

    def __init__(self, on_output_report: Callable[[bytes], None]):
        self.on_output_report = on_output_report
        self.fd = os.open("/dev/uhid", os.O_RDWR | os.O_NONBLOCK)
        self.running = True
        self._create_device()
        self.thread = threading.Thread(target=self._read_loop, daemon=True)
        self.thread.start()

    def _create_device(self):
        name = b"Wireless Controller".ljust(128, b"\x00")
        phys = b"uhid/dualsense-sim".ljust(64, b"\x00")
        uniq = b"00:11:22:33:44:55".ljust(64, b"\x00")
        rd_len = len(DUALSENSE_REPORT_DESCRIPTOR)
        rd_padded = DUALSENSE_REPORT_DESCRIPTOR.ljust(4096, b"\x00")

        event = struct.pack(
            "<I128s64s64sHHIIII4096s",
            UHID_CREATE2,
            name,
            phys,
            uniq,
            rd_len,
            BUS_USB,
            SONY_VID,
            DUALSENSE_PID,
            0x0100,
            0,
            rd_padded,
        )
        os.write(self.fd, event)

    def send_input_state(
        self,
        lx: int,
        ly: int,
        rx: int,
        ry: int,
        l2: int,
        r2: int,
        hat: int,
        buttons_mask: int,
    ):
        pkt = pack_input_report(lx, ly, rx, ry, l2, r2, hat, buttons_mask)
        data_padded = pkt.ljust(4096, b"\x00")
        event = struct.pack("<IH4096s", UHID_INPUT2, len(pkt), data_padded)
        try:
            os.write(self.fd, event)
        except OSError:
            pass

    def _read_loop(self):
        while self.running:
            rlist, _, _ = select.select([self.fd], [], [], 0.05)
            if not rlist:
                continue
            try:
                raw = os.read(self.fd, 4380)
            except BlockingIOError:
                continue
            except OSError:
                break

            if len(raw) < 4:
                continue
            ev_type = struct.unpack("<I", raw[:4])[0]

            if ev_type == UHID_OUTPUT and len(raw) >= 4102:
                size = struct.unpack("<H", raw[4100:4102])[0]
                payload = raw[4 : 4 + size]
                if payload:
                    self.on_output_report(payload)
            elif ev_type == UHID_GET_REPORT and len(raw) >= 10:
                req_id, rnum, _rtype = struct.unpack("<IBB", raw[4:10])
                if rnum == 0x05:
                    cal = bytearray(41)
                    cal[0] = 0x05
                    for off in range(1, 37, 2):
                        cal[off : off + 2] = struct.pack("<h", 1024)
                    reply_data = bytes(cal)
                elif rnum == 0x20:
                    info = bytearray(64)
                    info[0] = 0x20
                    reply_data = bytes(info)
                else:
                    reply_data = bytes([rnum]) + bytes(63)

                reply = struct.pack(
                    "<IIHH4096s",
                    UHID_GET_REPORT_REPLY,
                    req_id,
                    0,
                    len(reply_data),
                    reply_data.ljust(4096, b"\x00"),
                )
                try:
                    os.write(self.fd, reply)
                except OSError:
                    pass

    def close(self):
        self.running = False
        try:
            os.write(self.fd, struct.pack("<I", UHID_DESTROY))
            os.close(self.fd)
        except OSError:
            pass
