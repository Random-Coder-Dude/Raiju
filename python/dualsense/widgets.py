import math
import tkinter as tk

from .protocol import (
    FACE_AND_SHOULDER_BUTTONS,
    MODE_NAMES,
    evaluate_trigger_force,
)


def draw_controller_body(
    c: tk.Canvas,
    r: int,
    g: int,
    b: int,
    leds: int,
    lx: int,
    ly: int,
    rx: int,
    ry: int,
    buttons_mask: int,
):
    """Draws the center DualSense body, RGB lightbar, player LEDs, analog sticks, and buttons."""
    c.create_rectangle(305, 65, 615, 360, fill="#181825", outline="#313244", width=2)
    c.create_polygon(
        345, 125, 575, 125, 595, 300, 555, 325, 520, 250, 400, 250, 365, 325, 325, 300,
        fill="#24273A", outline="#45475A", width=2, smooth=True
    )

    hex_col = f"#{r:02x}{g:02x}{b:02x}"
    c.create_rectangle(395, 132, 525, 202, fill="#1E1E2E", outline=hex_col, width=4)
    c.create_line(397, 134, 523, 134, fill=hex_col, width=5)
    c.create_text(460, 165, text=f"RGB({r}, {g}, {b})", fill="#CDD6F4", font=("Sans", 9, "bold"))

    for i in range(5):
        led_x = 428 + i * 16
        on = bool(leds & (1 << i))
        c.create_oval(led_x - 3, 188, led_x + 3, 194, fill="#F5E0DC" if on else "#45475A", outline="")

    ls_dx = ((lx - 128) / 127.0) * 10
    ls_dy = ((ly - 128) / 127.0) * 10
    rs_dx = ((rx - 128) / 127.0) * 10
    rs_dy = ((ry - 128) / 127.0) * 10
    c.create_oval(392 + ls_dx, 212 + ls_dy, 432 + ls_dx, 252 + ls_dy, fill="#11111B", outline="#89B4FA", width=2)
    c.create_oval(488 + rs_dx, 212 + rs_dy, 528 + rs_dx, 252 + rs_dy, fill="#11111B", outline="#89B4FA", width=2)

    for name, bit, bx, by, _key in FACE_AND_SHOULDER_BUTTONS:
        pressed = bool(buttons_mask & (1 << bit))
        c.create_oval(bx - 13, by - 13, bx + 13, by + 13, fill="#89B4FA" if pressed else "#313244", outline="#585B70")
        c.create_text(bx, by, text=name, fill="#11111B" if pressed else "#CDD6F4", font=("Sans", 7, "bold"))

    c.create_text(
        460, 342,
        text="Keys 1-9: Buttons | 0/-: L2/R2 | Mouse: Drag Sticks/Triggers",
        fill="#6C7086", font=("Sans", 8)
    )


def draw_trigger_panel(
    c: tk.Canvas,
    x: int,
    y: int,
    title: str,
    block: bytes,
    pos: float,
    now: float,
):
    """Draws an interactive trigger track and its Sony firmware force profile curve."""
    w, h = 230, 295
    mode = block[0]
    mode_name = MODE_NAMES.get(mode, f"0x{mode:02X}")

    c.create_rectangle(x, y, x + w, y + h, fill="#181825", outline="#313244", width=2)
    c.create_text(x + 14, y + 20, anchor="w", text=title, fill="#CDD6F4", font=("Sans", 11, "bold"))
    c.create_text(x + w - 14, y + 20, anchor="e", text=mode_name, fill="#F9E2AF", font=("Sans", 10, "bold"))

    track_x = x + 34
    track_top = y + 65
    track_bot = y + 255
    track_h = track_bot - track_top

    vib = 0.0
    if mode == 0x06 and pos >= block[3]:
        freq = max(1, block[1])
        amp = (block[2] / 255.0) * 5.0
        vib = amp * math.sin(2.0 * math.pi * freq * now)

    c.create_rectangle(track_x - 14, track_top, track_x + 14, track_bot, fill="#11111B", outline="#45475A", width=2)
    knob_y = track_top + (pos / 255.0) * track_h
    c.create_rectangle(
        track_x - 18 + vib, knob_y - 10,
        track_x + 18 + vib, knob_y + 10,
        fill="#89B4FA", outline="#CDD6F4", width=2
    )
    c.create_text(track_x, track_bot + 16, text=f"{int(pos)}/255", fill="#A6ADC8", font=("Sans", 9, "bold"))

    gx0, gx1 = x + 78, x + w - 16
    gw = gx1 - gx0
    c.create_rectangle(gx0, track_top, gx1, track_bot, fill="#11111B", outline="#313244", width=1)
    c.create_text((gx0 + gx1) / 2, track_top - 12, text="Firmware Force Curve", fill="#6C7086", font=("Sans", 8))

    pts = []
    for step in range(52):
        p_val = (step / 51.0) * 255.0
        f_val = evaluate_trigger_force(block, p_val)
        pts.extend([gx0 + f_val * (gw - 6) + 3, track_top + (step / 51.0) * track_h])
    c.create_line(*pts, fill="#F38BA8", width=2.5)
    c.create_line(gx0, knob_y, gx1, knob_y, fill="#A6E3A1", width=1.5, dash=(4, 3))


def draw_hex_monitor(c: tk.Canvas, pkt: bytes, rx_count: int, rx_age: float):
    """Draws the bottom 48-byte USB HID Output Report (0x02) hex dump panel."""
    c.create_rectangle(45, 380, 875, 515, fill="#181825", outline="#313244", width=2)
    rx_badge = f"HID Output Reports Received: {rx_count}" + (
        f" (last {rx_age * 1000:.0f} ms ago)" if rx_age < 2.0 else " (idle)"
    )
    c.create_text(62, 400, anchor="w", text="RAW 48-BYTE USB HID OUTPUT REPORT (0x02) FROM RAIJŪ", fill="#CDD6F4", font=("Sans", 10, "bold"))
    c.create_text(858, 400, anchor="e", text=rx_badge, fill="#A6E3A1" if rx_age < 1.0 else "#A6ADC8", font=("Sans", 9, "bold"))

    row1 = " ".join(f"{b:02X}" for b in pkt[0:16])
    row2 = " ".join(f"{b:02X}" for b in pkt[16:32])
    row3 = " ".join(f"{b:02X}" for b in pkt[32:48])
    c.create_text(62, 430, anchor="w", text=f"00..15:  {row1}", fill="#89B4FA", font=("Monospace", 10))
    c.create_text(62, 456, anchor="w", text=f"16..31:  {row2}", fill="#F9E2AF", font=("Monospace", 10))
    c.create_text(62, 482, anchor="w", text=f"32..47:  {row3}", fill="#CBA6F7", font=("Monospace", 10))
