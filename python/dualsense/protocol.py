import math

SONY_VID = 0x054C
DUALSENSE_PID = 0x0CE6

MODE_NAMES = {
    0x00: "OFF",
    0x01: "RIGID",
    0x02: "PULSE",
    0x06: "VIBRATION",
}

# (Display Label, HID bit index, canvas_x, canvas_y, key_char)
FACE_AND_SHOULDER_BUTTONS = [
    ("1:□", 0, 505, 195, "1"),   # Square (WPILib Button 1)
    ("2:✕", 1, 535, 222, "2"),   # Cross (WPILib Button 2)
    ("3:○", 2, 565, 195, "3"),   # Circle (WPILib Button 3)
    ("4:△", 3, 535, 168, "4"),   # Triangle (WPILib Button 4)
    ("5:L1", 4, 345, 96, "5"),   # L1 (WPILib Button 5)
    ("6:R1", 5, 575, 96, "6"),   # R1 (WPILib Button 6)
    ("7:CR", 8, 375, 145, "7"),  # Create (WPILib Button 9)
    ("8:OP", 9, 545, 145, "8"),  # Options (WPILib Button 10)
    ("9:PS", 12, 460, 265, "9"), # PS (WPILib Button 13)
]

KEY_TO_BUTTON_BIT = {btn[4]: btn[1] for btn in FACE_AND_SHOULDER_BUTTONS}

DUALSENSE_REPORT_DESCRIPTOR = bytes([
    0x05, 0x01,        # Usage Page (Generic Desktop Ctrls)
    0x09, 0x05,        # Usage (Game Pad)
    0xA1, 0x01,        # Collection (Application)
    0x85, 0x01,        #   Report ID (1)
    0x09, 0x30,        #   Usage (X) - Left Stick X
    0x09, 0x31,        #   Usage (Y) - Left Stick Y
    0x09, 0x32,        #   Usage (Z) - Right Stick X
    0x09, 0x35,        #   Usage (Rz) - Right Stick Y
    0x09, 0x33,        #   Usage (Rx) - L2 Trigger Axis
    0x09, 0x34,        #   Usage (Ry) - R2 Trigger Axis
    0x15, 0x00,        #   Logical Minimum (0)
    0x26, 0xFF, 0x00,  #   Logical Maximum (255)
    0x75, 0x08,        #   Report Size (8)
    0x95, 0x06,        #   Report Count (6)
    0x81, 0x02,        #   Input (Data,Var,Abs)
    0x75, 0x08,        #   Report Size (8) - Byte 7: Sequence counter
    0x95, 0x01,        #   Report Count (1)
    0x81, 0x03,        #   Input (Const,Var,Abs)
    0x09, 0x39,        #   Usage (Hat switch) - Byte 8 low nibble
    0x15, 0x00,        #   Logical Minimum (0)
    0x25, 0x07,        #   Logical Maximum (7)
    0x35, 0x00,        #   Physical Minimum (0)
    0x46, 0x3B, 0x01,  #   Physical Maximum (315)
    0x65, 0x14,        #   Unit (Eng Rot: Angular Pos)
    0x75, 0x04,        #   Report Size (4)
    0x95, 0x01,        #   Report Count (1)
    0x81, 0x42,        #   Input (Data,Var,Abs,Null)
    0x05, 0x09,        #   Usage Page (Button) - Byte 8 high nibble + Byte 9 + Byte 10
    0x19, 0x01,        #   Usage Minimum (0x01)
    0x29, 0x0E,        #   Usage Maximum (0x0E)
    0x15, 0x00,        #   Logical Minimum (0)
    0x25, 0x01,        #   Logical Maximum (1)
    0x75, 0x01,        #   Report Size (1)
    0x95, 0x0E,        #   Report Count (14)
    0x81, 0x02,        #   Input (Data,Var,Abs)
    0x75, 0x06,        #   Report Size (6)
    0x95, 0x01,        #   Report Count (1)
    0x81, 0x03,        #   Input (Const,Var,Abs)
    0x06, 0x00, 0xFF,  #   Usage Page (Vendor Defined 0xFF00)
    0x09, 0x20,        #   Usage (0x20)
    0x75, 0x08,        #   Report Size (8)
    0x95, 0x35,        #   Report Count (53) - Pad input report to 64 bytes total
    0x81, 0x02,        #   Input (Data,Var,Abs)
    0x85, 0x02,        #   Report ID (2) - Output Report (Triggers, LEDs, Rumble)
    0x09, 0x21,        #   Usage (0x21)
    0x75, 0x08,        #   Report Size (8)
    0x95, 0x2F,        #   Report Count (47)
    0x91, 0x02,        #   Output (Data,Var,Abs)
    0x85, 0x05,        #   Report ID (5) - IMU Calibration Feature Report
    0x09, 0x22,        #   Usage (0x22)
    0x75, 0x08,        #   Report Size (8)
    0x95, 0x28,        #   Report Count (40)
    0xB1, 0x02,        #   Feature (Data,Var,Abs)
    0x85, 0x20,        #   Report ID (32 / 0x20) - Firmware Info Feature Report
    0x09, 0x23,        #   Usage (0x23)
    0x75, 0x08,        #   Report Size (8)
    0x95, 0x3F,        #   Report Count (63)
    0xB1, 0x02,        #   Feature (Data,Var,Abs)
    0xC0,              # End Collection
])

_SEQ_COUNTER = 0

def pack_input_report(
    lx: int,
    ly: int,
    rx: int,
    ry: int,
    l2: int,
    r2: int,
    hat: int,
    buttons_mask: int,
) -> bytes:
    """Packs a 64-byte Sony DualSense USB HID Input Report (Report ID 0x01)."""
    global _SEQ_COUNTER
    _SEQ_COUNTER = (_SEQ_COUNTER + 1) & 0xFF

    mask = buttons_mask
    if l2 > 20:
        mask |= 1 << 6
    if r2 > 20:
        mask |= 1 << 7

    pkt = bytearray(64)
    pkt[0] = 0x01
    pkt[1] = max(0, min(255, lx))
    pkt[2] = max(0, min(255, ly))
    pkt[3] = max(0, min(255, rx))
    pkt[4] = max(0, min(255, ry))
    pkt[5] = max(0, min(255, l2))
    pkt[6] = max(0, min(255, r2))
    pkt[7] = _SEQ_COUNTER
    pkt[8] = (hat & 0x0F) | ((mask & 0x0F) << 4)
    pkt[9] = (mask >> 4) & 0xFF
    pkt[10] = (mask >> 12) & 0x03
    return bytes(pkt)

def evaluate_trigger_force(block: bytes, pos: float) -> float:
    """Returns normalized resistance [0.0..1.0] at travel position `pos` (0..255)."""
    mode = block[0]
    if mode == 0x01:
        return (block[2] / 255.0) if pos >= block[1] else 0.0
    if mode == 0x02:
        return (block[3] / 255.0) if (block[1] <= pos <= block[2]) else 0.0
    if mode == 0x06:
        return (block[2] / 255.0) * 0.45 if pos >= block[3] else 0.0
    return 0.0

def step_trigger_physics(pos: float, target: float, block: bytes, dt: float) -> float:
    """Advances virtual trigger position under motor resistance."""
    resist = evaluate_trigger_force(block, pos)
    rate = 1600.0 * (1.0 - 0.82 * resist) if target > pos else 2400.0
    delta = target - pos
    step = math.copysign(min(abs(delta), rate * dt), delta)
    return max(0.0, min(255.0, pos + step))
