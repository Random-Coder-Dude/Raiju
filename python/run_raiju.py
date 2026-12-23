import argparse
import json
import os
from raiju import run_bridge

def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    default_cfg = os.path.join(base_dir, "raiju.json")

    parser = argparse.ArgumentParser(description="Raijū — DualSense NT4 Adaptive Trigger & Haptics Bridge")
    parser.add_argument("--config", default=default_cfg, help="Path to raiju.json")
    parser.add_argument("--ip", default=None, help="Override roboRIO IP (e.g. 127.0.0.1 for sim)")
    parser.add_argument("--team", type=int, default=None, help="Override FRC team number")
    parser.add_argument("--audio-monitor", action="store_true", help="Play haptics on regular speakers")
    args = parser.parse_args()

    cfg = {
        "team": 1403,
        "ntPrefix": "/SmartDashboard/DriverController",
        "hapticsDir": "./haptics",
        "haptics": {},
    }
    if os.path.exists(args.config):
        with open(args.config, "r", encoding="utf-8") as f:
            cfg.update(json.load(f))

    haptics_dir = cfg["hapticsDir"]
    if not os.path.isabs(haptics_dir):
        haptics_dir = os.path.join(os.path.dirname(os.path.abspath(args.config)), haptics_dir)

    team = args.team if args.team is not None else cfg["team"]
    run_bridge(
        team=team,
        nt_prefix=cfg["ntPrefix"],
        haptics_dir=haptics_dir,
        haptics_map=cfg["haptics"],
        ip_override=args.ip,
        monitor_speakers=args.audio_monitor,
    )

if __name__ == "__main__":
    main()
