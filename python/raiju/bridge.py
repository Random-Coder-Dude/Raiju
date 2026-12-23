import math
import signal
import time
import ntcore

from .audio_engine import HapticAudioEngine
from .hid_device import DualSenseHID
from .hid_packet import build_hid_packet, parse_hex_color

def run_bridge(
    team: int,
    nt_prefix: str,
    haptics_dir: str,
    haptics_map: dict[str, str],
    ip_override: str | None = None,
    monitor_speakers: bool = False,
):
    prefix = nt_prefix.rstrip("/")

    inst = ntcore.NetworkTableInstance.getDefault()
    inst.startClient4("RaijuBridge")
    if ip_override:
        inst.setServer(ip_override)
    else:
        inst.setServerTeam(team)

    r_mode = inst.getStringTopic(f"{prefix}/Triggers/Right/Mode").subscribe("0")
    r_force = inst.getDoubleTopic(f"{prefix}/Triggers/Right/Force").subscribe(0.0)
    r_start = inst.getDoubleTopic(f"{prefix}/Triggers/Right/Start").subscribe(0.0)
    r_end = inst.getDoubleTopic(f"{prefix}/Triggers/Right/End").subscribe(0.0)

    l_mode = inst.getStringTopic(f"{prefix}/Triggers/Left/Mode").subscribe("0")
    l_force = inst.getDoubleTopic(f"{prefix}/Triggers/Left/Force").subscribe(0.0)
    l_start = inst.getDoubleTopic(f"{prefix}/Triggers/Left/Start").subscribe(0.0)
    l_end = inst.getDoubleTopic(f"{prefix}/Triggers/Left/End").subscribe(0.0)

    hap_types = inst.getStringArrayTopic(f"{prefix}/Haptics/Type").subscribe([])
    hap_mix = inst.getDoubleTopic(f"{prefix}/Haptics/Mix").subscribe(0.0)

    led_color = inst.getStringTopic(f"{prefix}/Lightbar/Color").subscribe("#89B4FA")
    led_effect = inst.getStringTopic(f"{prefix}/Lightbar/Effect").subscribe("ALLIANCE")
    player_leds = inst.getDoubleTopic(f"{prefix}/PlayerLeds").subscribe(0.0)
    is_red = inst.getBooleanTopic("/FMSInfo/IsRedAlliance").subscribe(False)

    ds = DualSenseHID()
    audio = HapticAudioEngine(haptics_dir, haptics_map, monitor_speakers=monitor_speakers)
    audio.start()

    running = True

    def stop_handler(_sig, _frame):
        nonlocal running
        running = False

    signal.signal(signal.SIGINT, stop_handler)
    signal.signal(signal.SIGTERM, stop_handler)

    print(f"[Raiju] Listening on NT4 prefix '{prefix}' (team={team}, ip={ip_override or 'auto'})...")

    try:
        while running:
            if not inst.isConnected():
                audio.update_state([], 0)
                ds.write(build_hid_packet((0, 0, 0, 0), (0, 0, 0, 0), (60, 20, 20), 0))
                time.sleep(0.05)
                continue

            rm = int(r_mode.get() or "0")
            lm = int(l_mode.get() or "0")
            r2 = (rm, int(r_start.get()), int(r_end.get()), int(r_force.get()))
            l2 = (lm, int(l_start.get()), int(l_end.get()), int(l_force.get()))

            effect = (led_effect.get() or "SOLID").upper()
            if effect == "ALLIANCE":
                base_rgb = (243, 139, 168) if is_red.get() else (137, 180, 250)
            else:
                base_rgb = parse_hex_color(led_color.get() or "#89B4FA")

            now = time.monotonic()
            if effect == "PULSE":
                scale = 0.25 + 0.75 * (0.5 + 0.5 * math.sin(2.0 * math.pi * 1.5 * now))
                rgb = (int(base_rgb[0] * scale), int(base_rgb[1] * scale), int(base_rgb[2] * scale))
            elif effect == "BLINK":
                on = (int(now * 6) % 2) == 0
                rgb = base_rgb if on else (0, 0, 0)
            else:
                rgb = base_rgb

            active_h = list(hap_types.get())
            mix_m = int(hap_mix.get())
            audio.update_state(active_h, mix_m)

            pkt = build_hid_packet(r2, l2, rgb, int(player_leds.get()))
            ds.write(pkt)
            time.sleep(0.02)
    finally:
        audio.stop()
        ds.close()
        print("\n[Raiju] Shutdown cleanly.")
