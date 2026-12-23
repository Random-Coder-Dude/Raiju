import math
import threading
import time
import tkinter as tk

from .protocol import (
    FACE_AND_SHOULDER_BUTTONS,
    KEY_TO_BUTTON_BIT,
    step_trigger_physics,
)
from .uhid_device import VirtualDualSenseUHID
from .widgets import draw_controller_body, draw_hex_monitor, draw_trigger_panel

class DualSenseSimApp:
    """Interactive Tkinter GUI and input/physics loop for the virtual DualSense UHID device."""

    def __init__(self):
        self.lock = threading.Lock()
        self.last_output_pkt = bytearray(48)
        self.last_output_pkt[45:48] = bytes([137, 180, 250])
        self.packet_count = 0
        self.last_rx_time = 0.0

        self.lx = 128
        self.ly = 128
        self.rx = 128
        self.ry = 128
        self.l2_pos = 0.0
        self.r2_pos = 0.0
        self.l2_target = 0.0
        self.r2_target = 0.0
        self.hat = 8
        self.mouse_buttons_mask = 0
        self.key_buttons_mask = 0
        self.dragging: str | None = None
        self.last_tick = time.monotonic()

        try:
            self.uhid = VirtualDualSenseUHID(self._on_hid_output)
            self.uhid_status = "UHID ACTIVE (/dev/hidraw* & /dev/input/js*)"
            self.uhid_ok = True
        except PermissionError:
            self.uhid = None
            self.uhid_status = "PERMISSION DENIED ON /dev/uhid (see udev rule)"
            self.uhid_ok = False
        except FileNotFoundError:
            self.uhid = None
            self.uhid_status = "/dev/uhid NOT FOUND (run: sudo modprobe uhid)"
            self.uhid_ok = False

        self.root = tk.Tk()
        self.root.title("DualSense Virtual Hardware (UHID Kernel Device)")
        self.root.geometry("920x540")
        self.root.configure(bg="#11111B")
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self.canvas = tk.Canvas(self.root, width=920, height=540, bg="#11111B", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

        self.canvas.bind("<ButtonPress-1>", self._on_mouse_down)
        self.canvas.bind("<B1-Motion>", self._on_mouse_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_mouse_up)

        self.root.bind("<KeyPress>", self._on_key_down)
        self.root.bind("<KeyRelease>", self._on_key_up)

        self._loop()

    def _on_hid_output(self, payload: bytes):
        if not payload or payload[0] != 0x02:
            return
        with self.lock:
            buf = bytearray(48)
            n = min(48, len(payload))
            buf[:n] = payload[:n]
            self.last_output_pkt = buf
            self.packet_count += 1
            self.last_rx_time = time.monotonic()

    def _on_key_down(self, event):
        ch = event.char
        if ch in KEY_TO_BUTTON_BIT:
            self.key_buttons_mask |= 1 << KEY_TO_BUTTON_BIT[ch]
        elif ch == "0":
            self.l2_target = 255.0
        elif ch == "-":
            self.r2_target = 255.0

    def _on_key_up(self, event):
        ch = event.char
        if ch in KEY_TO_BUTTON_BIT:
            self.key_buttons_mask &= ~(1 << KEY_TO_BUTTON_BIT[ch])
        elif ch == "0":
            self.l2_target = 0.0
        elif ch == "-":
            self.r2_target = 0.0

    def _on_mouse_down(self, e):
        if 45 <= e.x <= 275 and 110 <= e.y <= 345:
            self.dragging = "L2"
            self._update_trigger_drag(e.y)
            return
        if 645 <= e.x <= 875 and 110 <= e.y <= 345:
            self.dragging = "R2"
            self._update_trigger_drag(e.y)
            return

        if math.hypot(e.x - 412, e.y - 232) <= 24:
            self.dragging = "LS"
            self._update_stick_drag(e.x, e.y)
            return
        if math.hypot(e.x - 508, e.y - 232) <= 24:
            self.dragging = "RS"
            self._update_stick_drag(e.x, e.y)
            return

        for _name, bit, bx, by, _key in FACE_AND_SHOULDER_BUTTONS:
            if math.hypot(e.x - bx, e.y - by) <= 14:
                self.mouse_buttons_mask |= 1 << bit
                return

    def _on_mouse_drag(self, e):
        if self.dragging in ("L2", "R2"):
            self._update_trigger_drag(e.y)
        elif self.dragging in ("LS", "RS"):
            self._update_stick_drag(e.x, e.y)

    def _on_mouse_up(self, _e):
        if self.dragging == "L2":
            self.l2_target = 0.0
        elif self.dragging == "R2":
            self.r2_target = 0.0
        elif self.dragging == "LS":
            self.lx, self.ly = 128, 128
        elif self.dragging == "RS":
            self.rx, self.ry = 128, 128
        self.dragging = None
        self.mouse_buttons_mask = 0

    def _update_trigger_drag(self, y: float):
        frac = max(0.0, min(1.0, (y - 135.0) / 185.0))
        if self.dragging == "L2":
            self.l2_target = frac * 255.0
        elif self.dragging == "R2":
            self.r2_target = frac * 255.0

    def _update_stick_drag(self, x: float, y: float):
        cx, cy = (412, 232) if self.dragging == "LS" else (508, 232)
        dx = max(-22.0, min(22.0, x - cx))
        dy = max(-22.0, min(22.0, y - cy))
        val_x = int(round(128 + (dx / 22.0) * 127))
        val_y = int(round(128 + (dy / 22.0) * 127))
        if self.dragging == "LS":
            self.lx, self.ly = val_x, val_y
        else:
            self.rx, self.ry = val_x, val_y

    def _loop(self):
        now = time.monotonic()
        dt = min(0.05, max(0.001, now - self.last_tick))
        self.last_tick = now

        with self.lock:
            pkt = bytes(self.last_output_pkt)
            rx_count = self.packet_count
            rx_age = now - self.last_rx_time if self.last_rx_time > 0 else 999.0

        r2_block = pkt[11:22]
        l2_block = pkt[22:33]
        leds = pkt[44]
        r, g, b = pkt[45], pkt[46], pkt[47]

        self.l2_pos = step_trigger_physics(self.l2_pos, self.l2_target, l2_block, dt)
        self.r2_pos = step_trigger_physics(self.r2_pos, self.r2_target, r2_block, dt)
        combined_buttons = self.mouse_buttons_mask | self.key_buttons_mask

        if self.uhid is not None:
            self.uhid.send_input_state(
                self.lx,
                self.ly,
                self.rx,
                self.ry,
                int(round(self.l2_pos)),
                int(round(self.r2_pos)),
                self.hat,
                combined_buttons,
            )

        self._render(pkt, r2_block, l2_block, leds, r, g, b, combined_buttons, rx_count, rx_age, now)
        self.root.after(16, self._loop)

    def _render(self, pkt, r2_block, l2_block, leds, r, g, b, combined_buttons, rx_count, rx_age, now):
        c = self.canvas
        c.delete("all")

        c.create_text(24, 24, anchor="w", text="VIRTUAL DUALSENSE (UHID Kernel HID Device)", fill="#CDD6F4", font=("Sans", 13, "bold"))
        st_col = "#A6E3A1" if self.uhid_ok else "#F38BA8"
        c.create_text(896, 24, anchor="e", text=f"● {self.uhid_status}", fill=st_col, font=("Sans", 10, "bold"))

        draw_controller_body(c, r, g, b, leds, self.lx, self.ly, self.rx, self.ry, combined_buttons)
        draw_trigger_panel(c, 45, 65, "L2 TRIGGER (LEFT)", l2_block, self.l2_pos, now)
        draw_trigger_panel(c, 645, 65, "R2 TRIGGER (RIGHT)", r2_block, self.r2_pos, now)
        draw_hex_monitor(c, pkt, rx_count, rx_age)

    def _on_close(self):
        if self.uhid is not None:
            self.uhid.close()
        self.root.destroy()

    def run(self):
        self.root.mainloop()
