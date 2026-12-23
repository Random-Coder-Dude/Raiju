# Raijū (雷獣)

**Real-time PS5 DualSense adaptive triggers, 4-channel voice-coil audio haptics, RGB lightbar animations, and player indicator LEDs for FRC robots over NetworkTables 4.**

Raijū bridges WPILib robot code (`DualSenseController`) to a lightweight Driver Station daemon (`run_raiju.py`) over **NT4**, sending 48-byte USB HID Output Reports (`0x02`) and 4-channel LRA audio streams directly to a wired PS5 DualSense controller—plus an interactive Linux `/dev/uhid` virtual DualSense hardware simulator (`controllerSim`) for testing without physical hardware.

---

## Repository Structure

```text
Raiju/
├── robot/                              # WPILib Java robot library & simulation project
│   └── src/main/java/frc/robot/utils/
│       └── DualSenseController.java    # CommandPS5Controller extension with NT4 state caching
├── python/
│   ├── run_raiju.py                    # Driver Station bridge entry point
│   ├── raiju.json                      # Team number, NT4 prefix, and haptic clip mapping
│   ├── gen_haptics.py                  # Procedural 48 kHz stereo .wav haptic generator
│   ├── raiju/                          # NT4 subscriber, 4-ch audio mixer & USB HID writer
│   └── controllerSim/                  # Linux /dev/uhid virtual DualSense kernel device + GUI
└── shell.nix                           # Reproducible Nix / NixOS development & FHS sim environment
```

---

## Features

* **Adaptive Triggers (`L2` / `R2`):**
  * `OFF` (`0x00`) — Free travel.
  * `RIGID` (`0x01`) — Continuous resistance wall starting at `start` (`0–255`) with strength `force` (`0–255`).
  * `PULSE` (`0x02`) — Breakaway resistance detent between `start` and `end` (`0–255`) with strength `force`.
  * `VIBRATION` (`0x06`) — Trigger oscillation at `end` Hz starting at `start` with amplitude `force`.
* **Multi-Channel Audio Haptics (Channels 2 & 3):**
  * Streams 48 kHz stereo `.wav` waveforms directly into the DualSense's dual linear resonant actuators (LRAs).
  * Supports simultaneous clip layering with 5 real-time mixing modes: `ADD`, `NORMALIZE`, `PEAK`, `DUCK`, and `MODULATE`.
* **RGB Lightbar & Player LEDs:**
  * Touchpad lightbar colors (`#RRGGBB`, 8-bit RGB, or WPILib `Color`) with `SOLID`, `PULSE`, `BLINK`, and automatic FMS `ALLIANCE` coloring.
  * 5-LED player indicator control via 5-bit bitmask (`0x00–0x1F`) or bar count (`0–5`).
* **Zero-Spam State Caching:**
  * `DualSenseController` caches all trigger, haptic, lightbar, and LED states so calling setters inside `periodic()` only writes to NetworkTables when values change.

---

## Robot-Side Usage (Java / WPILib)

Instantiate `DualSenseController` in `RobotContainer.java` (note that `SmartDashboard` automatically prefixes keys with `/SmartDashboard/`):

```java
import edu.wpi.first.wpilibj.util.Color;
import edu.wpi.first.wpilibj2.command.Commands;
import frc.robot.utils.DualSenseController;
import frc.robot.utils.DualSenseController.LightbarEffect;
import frc.robot.utils.DualSenseController.TriggerMode;
import frc.robot.utils.DualSenseController.TriggerSide;

public class RobotContainer {
  private final DualSenseController driver =
      new DualSenseController(0, "DriverController");

  public RobotContainer() {
    // Hold L1: Loop intake haptic + stiff L2 resistance + Deep Sky Blue lightbar + 3 Player LEDs
    driver.L1().whileTrue(
        Commands.parallel(
            driver.hapticWhileCommand("intake"),
            driver.triggerWhileCommand(TriggerSide.LEFT, TriggerMode.RIGID, 45, 0, 190),
            driver.setLightbarCommand(Color.kDeepSkyBlue, LightbarEffect.SOLID),
            driver.setPlayerLedCountCommand(3)));

    // Hold Cross: Breakaway R2 pulse detent + lock-on chirp
    driver.cross().whileTrue(
        Commands.parallel(
            driver.hapticOnceCommand("lockon"),
            driver.triggerWhileCommand(TriggerSide.RIGHT, TriggerMode.PULSE, 80, 145, 235),
            driver.setLightbarCommand("#A6E3A1", LightbarEffect.SOLID)));

    // Press R1: One-shot shoot kick + green pulse lightbar
    driver.R1().onTrue(
        Commands.parallel(
            driver.hapticOnceCommand("shoot"),
            driver.setLightbarCommand(Color.kLimeGreen, LightbarEffect.PULSE),
            driver.setPlayerLedCountCommand(5)));
  }
}
```

---

## Using a Real DualSense (Driver Station Setup)

### 1. Hardware & Windows Audio Setup
1. **Connect via USB-C data cable** (not Bluetooth)—Sony restricts 4-channel voice-coil audio haptics (`Channels 2 & 3`) to wired USB connections.
2. **Close Steam** if running in the background so Steam Input does not intercept the controller or remap buttons.
3. **Configure Windows Audio (one-time):**
   * Keep your laptop's built-in speakers set as the **Windows Default Playback Device** so system notifications do not vibrate the controller.
   * Open **Sound Settings → More sound settings → Playback → `Speakers (Wireless Controller)` → Properties → Levels** and set the volume to **`100%`** (this controls physical grip haptic intensity).

### 2. Install & Generate Haptics
```bash
pip install pyntcore hidapi numpy sounddevice
python python/gen_haptics.py
```

Edit `python/raiju.json` with your FRC team number and NT4 prefix:
```json
{
  "team": 1403,
  "ntPrefix": "/SmartDashboard/DriverController",
  "hapticsDir": "./haptics",
  "haptics": {
    "shoot": "shoot.wav",
    "intake": "intake.wav",
    "lockon": "lockon.wav",
    "brownout": "brownout.wav",
    "bump": "bump.wav"
  }
}
```

### 3. Run Alongside the FRC Driver Station
1. Open the **FRC Driver Station** and verify `Wireless Controller` is bound to **Port 0** in the USB Devices tab.
2. Launch **Raijū** (no flags needed—it resolves `10.TE.AM.2` automatically from `raiju.json` and routes audio to Channels 2 & 3 of `Wireless Controller`):
   ```bash
   python python/run_raiju.py
   ```
   You should see:
   ```text
   [Raiju] DualSense 4-ch audio haptics active on device #...
   [Raiju] Connected DualSense via hidapi (Wireless Controller).
   [Raiju] Listening on NT4 prefix '/SmartDashboard/DriverController' (team=1403, ip=auto)...
   ```

*(Optional: Add `python C:\path\to\Raiju\python\run_raiju.py` as a startup / custom dashboard command in the FRC Driver Station so it launches automatically before matches.)*

---

## Virtual DualSense Simulator (Linux `/dev/uhid`)

`python/controllerSim/` registers a genuine Sony DualSense (`VID 0x054C`, `PID 0x0CE6`) with the Linux kernel via `/dev/uhid`, allowing you to test real `hidapi` / `/dev/hidraw*` output packets and send real gamepad inputs to WPILib Sim without physical hardware.

### One-Time Linux Permissions (`/dev/uhid` & `/dev/hidraw*`)
On NixOS, add the following to `/etc/nixos/configuration.nix` (and ensure your user is in the `input` group):
```nix
boot.kernelModules = [ "uhid" ];
services.udev.extraRules = ''
  KERNEL=="uhid", GROUP="input", MODE="0660"
  SUBSYSTEM=="hidraw", ATTRS{idVendor}=="054c", GROUP="input", MODE="0660"
'';
```

### Running the Full Local Simulation Loop
1. **Terminal 1 — Virtual DualSense Kernel Device:**
   ```bash
   python3 python/controllerSim/run.py
   ```
   *(Controls: Keys `1`–`9` map to `□`, `✕`, `○`, `△`, `L1`, `R1`, `Create`, `Options`, `PS`; `0` / `-` pull `L2` / `R2`; drag virtual sticks or triggers with the mouse.)*
2. **Terminal 2 — Raijū Driver Station Bridge:**
   ```bash
   python3 python/run_raiju.py --ip 127.0.0.1 --audio-monitor
   ```
3. **Terminal 3 — WPILib Robot Simulation:**
   ```bash
   cd robot && raiju-sim ./gradlew simulateJava
   ```
