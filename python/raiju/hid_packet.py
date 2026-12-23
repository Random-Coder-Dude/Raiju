SONY_VID = 0x054C
DUALSENSE_PIDS = {0x0CE6, 0x0DF2}

def clamp_byte(val: float) -> int:
    return max(0, min(255, int(round(val))))

def parse_hex_color(hex_str: str) -> tuple[int, int, int]:
    clean = hex_str.strip().lstrip("#")
    if len(clean) == 6:
        try:
            return int(clean[0:2], 16), int(clean[2:4], 16), int(clean[4:6], 16)
        except ValueError:
            pass
    return 0, 0, 0

def encode_trigger_block(mode: int, start: int, end: int, force: int) -> bytes:
    """Packs an 11-byte DualSense adaptive trigger block."""
    block = bytearray(11)
    block[0] = clamp_byte(mode)
    if mode == 0x01:  # RIGID: [0x01, start, force]
        block[1] = clamp_byte(start)
        block[2] = clamp_byte(force)
    elif mode == 0x02:  # PULSE: [0x02, start, end, force]
        block[1] = clamp_byte(start)
        block[2] = clamp_byte(end)
        block[3] = clamp_byte(force)
    elif mode == 0x06:  # VIBRATION: [0x06, frequency(end), force, start]
        block[1] = max(1, clamp_byte(end))
        block[2] = clamp_byte(force)
        block[3] = clamp_byte(start)
    return bytes(block)

def build_hid_packet(
    r2: tuple[int, int, int, int],
    l2: tuple[int, int, int, int],
    rgb: tuple[int, int, int],
    player_leds: int,
) -> bytes:
    """Builds the 48-byte DualSense USB HID Output Report (Report ID 0x02)."""
    pkt = bytearray(48)
    pkt[0] = 0x02
    pkt[1] = 0x0C  # Enable R2 + L2 triggers
    pkt[2] = 0x14  # Enable Lightbar RGB + Player LEDs

    pkt[11:22] = encode_trigger_block(*r2)
    pkt[22:33] = encode_trigger_block(*l2)

    pkt[44] = clamp_byte(player_leds) & 0x1F
    pkt[45] = clamp_byte(rgb[0])
    pkt[46] = clamp_byte(rgb[1])
    pkt[47] = clamp_byte(rgb[2])
    return bytes(pkt)
