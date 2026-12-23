import glob
import os
import hid
from .hid_packet import DUALSENSE_PIDS, SONY_VID, build_hid_packet

class DualSenseHID:
    """Manages USB HID connection via hidapi or direct Linux /dev/hidraw* fallback."""

    def __init__(self):
        self.dev = None
        self.raw_fd: int | None = None
        self._warned = False

    def _find_linux_hidraw(self) -> str | None:
        for uevent_path in sorted(glob.glob("/sys/class/hidraw/hidraw*/device/uevent")):
            try:
                with open(uevent_path, "r", encoding="utf-8") as f:
                    content = f.read().upper()
                if "0000054C:00000CE6" in content or "0000054C:00000DF2" in content:
                    return "/dev/" + uevent_path.split("/")[4]
            except OSError:
                continue
        return None

    def ensure_connected(self) -> bool:
        if self.dev is not None or self.raw_fd is not None:
            return True

        for info in hid.enumerate(SONY_VID):
            if info.get("product_id") in DUALSENSE_PIDS:
                try:
                    d = hid.device()
                    d.open_path(info["path"])
                    self.dev = d
                    self._warned = False
                    print(f"[Raiju] Connected DualSense via hidapi ({info.get('product_string', 'DualSense')}).")
                    return True
                except Exception as e:
                    if not self._warned:
                        print(f"[Raiju] hidapi open failed ({e}), trying /dev/hidraw...")
                        self._warned = True

        node = self._find_linux_hidraw()
        if node is not None:
            try:
                self.raw_fd = os.open(node, os.O_RDWR | os.O_NONBLOCK)
                self._warned = False
                print(f"[Raiju] Connected DualSense via {node}.")
                return True
            except Exception as e:
                if not self._warned:
                    print(f"[Raiju] Found {node} but could not open ({e}). Run: sudo chmod 666 {node}")
                    self._warned = True

        return False

    def write(self, pkt: bytes):
        if not self.ensure_connected():
            return
        try:
            if self.dev is not None:
                self.dev.write(pkt)
            elif self.raw_fd is not None:
                os.write(self.raw_fd, pkt)
        except Exception:
            print("[Raiju] DualSense HID disconnected; waiting to reconnect...")
            self.close()

    def close(self):
        off_pkt = build_hid_packet((0, 0, 0, 0), (0, 0, 0, 0), (0, 0, 0), 0)
        if self.dev is not None:
            try:
                self.dev.write(off_pkt)
                self.dev.close()
            except Exception:
                pass
            self.dev = None
        if self.raw_fd is not None:
            try:
                os.write(self.raw_fd, off_pkt)
                os.close(self.raw_fd)
            except Exception:
                pass
            self.raw_fd = None
