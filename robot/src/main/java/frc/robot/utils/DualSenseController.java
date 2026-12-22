package frc.robot.utils;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

import edu.wpi.first.math.MathUtil;
import edu.wpi.first.wpilibj.GenericHID.RumbleType;
import edu.wpi.first.wpilibj.smartdashboard.SmartDashboard;
import edu.wpi.first.wpilibj.util.Color;
import edu.wpi.first.wpilibj2.command.Command;
import edu.wpi.first.wpilibj2.command.CommandScheduler;
import edu.wpi.first.wpilibj2.command.Commands;
import edu.wpi.first.wpilibj2.command.button.CommandPS5Controller;

/**
 * Command-based DualSense controller wrapper.
 *
 * <p>Publishes adaptive trigger effects, audio-haptic cues, RGB lightbar
 * settings, and player indicator LED states over NetworkTables for the
 * Raiju Driver Station bridge.
 *
 * <p>This class handles robot-side intent. Physical controller output is
 * handled by Raiju.
 */
public class DualSenseController extends CommandPS5Controller {

    /** Identifies an adaptive trigger. */
    public enum TriggerSide {
        /** Right trigger (R2). */
        RIGHT,

        /** Left trigger (L2). */
        LEFT
    }

    /** Defines how simultaneous haptic audio clips are mixed. */
    public enum MixingType {
        /** Adds waveforms together, clipping the result to the valid range. */
        ADD(0),

        /** Averages active waveforms to reduce clipping. */
        NORMALIZE(1),

        /** Selects the waveform with the greatest absolute amplitude. */
        PEAK(2),

        /** Prioritizes the newest clip while attenuating older clips. */
        DUCK(3),

        /** Amplitude-modulates active waveforms together. */
        MODULATE(4);

        /** Stable protocol identifier consumed by Raiju. */
        public final int id;

        MixingType(int id) {
            this.id = id;
        }
    }

    /** Firmware operating modes for the adaptive triggers. */
    public enum TriggerMode {
        /** Disables trigger resistance. */
        OFF(0x00),

        /** Applies continuous resistance. */
        RIGID(0x01),

        /** Creates a breakaway resistance detent. */
        PULSE(0x02),

        /** Applies trigger vibration. */
        VIBRATION(0x06);

        /** Raw Sony HID mode identifier. */
        public final int id;

        TriggerMode(int id) {
            this.id = id;
        }

        /**
         * Returns the mode identifier as a decimal string.
         *
         * @return decimal representation of the HID mode identifier
         */
        public String getMode() {
            return Integer.toString(id);
        }
    }

    /** Animation modes for the DualSense RGB lightbar. */
    public enum LightbarEffect {
        /** Displays a static RGB color. */
        SOLID,

        /** Smoothly pulses the configured color. */
        PULSE,

        /** Flashes the configured color. */
        BLINK,

        /**
         * Uses the robot alliance to determine the lightbar color.
         *
         * <p>Raiju is responsible for reading alliance information and
         * selecting the appropriate color.
         */
        ALLIANCE
    }

    /** Immutable snapshot of an adaptive trigger configuration. */
    private record TriggerState(
        TriggerMode mode,
        int start,
        int end,
        int force
    ) {}

    private final String prefix;

    private final List<String> haptics = new ArrayList<>();
    private final Map<String, Integer> oneShotGenerations = new HashMap<>();

    private TriggerState lastLeftTrigger;
    private TriggerState lastRightTrigger;

    private MixingType lastMix;
    private String lastLightbarHex;
    private LightbarEffect lastLightbarEffect;
    private int lastPlayerLedMask = -1;

    /**
     * Creates a DualSense controller wrapper.
     *
     * @param port USB controller port index
     * @param ntPrefix root NetworkTables path consumed by Raiju
     */
    public DualSenseController(int port, String ntPrefix) {
        super(port);

        Objects.requireNonNull(ntPrefix, "ntPrefix");

        if (ntPrefix.isBlank()) {
            throw new IllegalArgumentException("NT prefix cannot be blank");
        }

        this.prefix = ntPrefix.endsWith("/")
            ? ntPrefix.substring(0, ntPrefix.length() - 1)
            : ntPrefix;

        resetTriggers();
        resetHaptics();
        setMixingType(MixingType.ADD);

        setLightbarColor("#89B4FA");
        setLightbarEffect(LightbarEffect.ALLIANCE);

        setPlayerLedsMask(0);
    }

    /** Publishes the current persistent haptic list. */
    private void publishHaptics() {
        SmartDashboard.putStringArray(
            prefix + "/Haptics/Type",
            haptics.toArray(new String[0])
        );
    }

    /**
     * Starts looping a named audio-haptic clip.
     *
     * <p>The clip remains active until {@link #endHaptic(String)} or
     * {@link #resetHaptics()} is called.
     *
     * @param type haptic clip key configured in raiju.json
     */
    public void startHaptic(String type) {
        Objects.requireNonNull(type, "type");

        oneShotGenerations.remove(type);

        if (haptics.contains(type)) {
            return;
        }

        haptics.add(type);
        publishHaptics();
    }

    /**
     * Stops a named audio-haptic clip.
     *
     * @param type haptic clip key to stop
     */
    public void endHaptic(String type) {
        Objects.requireNonNull(type, "type");

        oneShotGenerations.remove(type);

        if (!haptics.remove(type)) {
            return;
        }

        publishHaptics();
    }

    /**
     * Stops all currently active audio-haptic clips.
     */
    public void resetHaptics() {
        oneShotGenerations.clear();
        haptics.clear();
        publishHaptics();
    }

    /**
     * Triggers a one-shot audio-haptic pulse lasting four scheduler ticks.
     *
     * <p>At the standard 20 ms robot scheduler period, this is approximately
     * 80 ms.
     *
     * @param type haptic clip key configured in raiju.json
     */
    public void onceHaptic(String type) {
        onceHaptic(type, 4);
    }

    /**
     * Triggers a one-shot audio-haptic pulse.
     *
     * <p>If the same clip is triggered again while active, its expiration
     * is extended. The previous expiration command becomes obsolete.
     *
     * @param type haptic clip key configured in raiju.json
     * @param durationTicks duration in scheduler ticks; must be positive
     * @throws IllegalArgumentException if durationTicks is not positive
     */
    public void onceHaptic(String type, int durationTicks) {
        Objects.requireNonNull(type, "type");

        if (durationTicks <= 0) {
            throw new IllegalArgumentException(
                "durationTicks must be positive"
            );
        }

        int generation = oneShotGenerations.getOrDefault(type, 0) + 1;
        oneShotGenerations.put(type, generation);

        if (!haptics.contains(type)) {
            haptics.add(type);
            publishHaptics();
        }

        CommandScheduler.getInstance().schedule(new Command() {
            private int ticks;

            @Override
            public void execute() {
                if (++ticks >= durationTicks
                    && Integer.valueOf(generation)
                        .equals(oneShotGenerations.get(type))) {

                    endHaptic(type);
                }
            }

            @Override
            public boolean isFinished() {
                return !Integer.valueOf(generation)
                    .equals(oneShotGenerations.get(type))
                    || !haptics.contains(type);
            }

            @Override
            public boolean runsWhenDisabled() {
                return true;
            }
        });
    }

    /**
     * Sets the audio-haptic mixing strategy.
     *
     * @param mix desired mixing strategy
     */
    public void setMixingType(MixingType mix) {
        Objects.requireNonNull(mix, "mix");

        if (mix == lastMix) {
            return;
        }

        lastMix = mix;

        SmartDashboard.putNumber(
            prefix + "/Haptics/Mix",
            mix.id
        );
    }

    /**
     * Configures one adaptive trigger.
     *
     * <p>All numeric parameters are clamped to the range 0–255.
     *
     * @param side target trigger
     * @param mode adaptive trigger operating mode
     * @param start starting position or mode-specific parameter
     * @param end ending position or mode-specific parameter
     * @param force resistance or vibration amplitude
     */
    public void setTriggerEffect(
        TriggerSide side,
        TriggerMode mode,
        int start,
        int end,
        int force
    ) {
        Objects.requireNonNull(side, "side");
        Objects.requireNonNull(mode, "mode");

        int clampedStart = MathUtil.clamp(start, 0, 255);
        int clampedEnd = MathUtil.clamp(end, 0, 255);
        int clampedForce = MathUtil.clamp(force, 0, 255);

        TriggerState next = new TriggerState(
            mode,
            clampedStart,
            clampedEnd,
            clampedForce
        );

        if (side == TriggerSide.LEFT) {
            if (next.equals(lastLeftTrigger)) {
                return;
            }

            lastLeftTrigger = next;
        } else {
            if (next.equals(lastRightTrigger)) {
                return;
            }

            lastRightTrigger = next;
        }

        String key = prefix
            + (side == TriggerSide.LEFT
                ? "/Triggers/Left/"
                : "/Triggers/Right/");

        SmartDashboard.putString(key + "Mode", mode.getMode());
        SmartDashboard.putNumber(key + "Force", clampedForce);
        SmartDashboard.putNumber(key + "Start", clampedStart);
        SmartDashboard.putNumber(key + "End", clampedEnd);
    }

    /**
     * Applies the same adaptive trigger effect to both triggers.
     *
     * @param mode adaptive trigger operating mode
     * @param start starting position or mode-specific parameter
     * @param end ending position or mode-specific parameter
     * @param force resistance or vibration amplitude
     */
    public void setTriggerEffect(
        TriggerMode mode,
        int start,
        int end,
        int force
    ) {
        setTriggerEffect(TriggerSide.LEFT, mode, start, end, force);
        setTriggerEffect(TriggerSide.RIGHT, mode, start, end, force);
    }

    /** Releases resistance on both adaptive triggers. */
    public void resetTriggers() {
        setTriggerEffect(TriggerSide.LEFT, TriggerMode.OFF, 0, 0, 0);
        setTriggerEffect(TriggerSide.RIGHT, TriggerMode.OFF, 0, 0, 0);
    }

    /**
     * Sets the lightbar color using a hexadecimal RGB string.
     *
     * @param hexColor six-digit RGB value, optionally prefixed with '#'
     * @throws IllegalArgumentException if the color is not valid RGB hex
     */
    public void setLightbarColor(String hexColor) {
        Objects.requireNonNull(hexColor, "hexColor");

        String normalized = hexColor.startsWith("#")
            ? hexColor
            : "#" + hexColor;

        if (!normalized.matches("#[0-9a-fA-F]{6}")) {
            throw new IllegalArgumentException(
                "Lightbar color must be a six-digit RGB hex value"
            );
        }

        normalized = normalized.toUpperCase();

        if (normalized.equals(lastLightbarHex)) {
            return;
        }

        lastLightbarHex = normalized;

        SmartDashboard.putString(
            prefix + "/Lightbar/Color",
            normalized
        );
    }

    /**
     * Sets the lightbar color using 8-bit RGB channels.
     *
     * @param r red channel, clamped to 0–255
     * @param g green channel, clamped to 0–255
     * @param b blue channel, clamped to 0–255
     */
    public void setLightbarColor(int r, int g, int b) {
        String hex = String.format(
            "#%02X%02X%02X",
            MathUtil.clamp(r, 0, 255),
            MathUtil.clamp(g, 0, 255),
            MathUtil.clamp(b, 0, 255)
        );

        setLightbarColor(hex);
    }

    /**
     * Sets the lightbar color using a WPILib Color.
     *
     * @param color WPILib color instance
     */
    public void setLightbarColor(Color color) {
        Objects.requireNonNull(color, "color");

        setLightbarColor(
            (int) Math.round(color.red * 255.0),
            (int) Math.round(color.green * 255.0),
            (int) Math.round(color.blue * 255.0)
        );
    }

    /**
     * Sets the lightbar animation mode.
     *
     * @param effect desired lightbar animation
     */
    public void setLightbarEffect(LightbarEffect effect) {
        Objects.requireNonNull(effect, "effect");

        if (effect == lastLightbarEffect) {
            return;
        }

        lastLightbarEffect = effect;

        SmartDashboard.putString(
            prefix + "/Lightbar/Effect",
            effect.name()
        );
    }

    /**
     * Sets the lightbar color and animation together.
     *
     * @param color WPILib RGB color
     * @param effect desired animation
     */
    public void setLightbar(Color color, LightbarEffect effect) {
        setLightbarColor(color);
        setLightbarEffect(effect);
    }

    /**
     * Sets the lightbar color and animation together.
     *
     * @param hexColor six-digit RGB hex color
     * @param effect desired animation
     */
    public void setLightbar(String hexColor, LightbarEffect effect) {
        setLightbarColor(hexColor);
        setLightbarEffect(effect);
    }

    /**
     * Sets the five player indicator LEDs using a bitmask.
     *
     * <p>Only the lowest five bits are used. Bit zero represents the
     * leftmost LED.
     *
     * @param mask LED bitmask in the range 0x00–0x1F
     */
    public void setPlayerLedsMask(int mask) {
        int clamped = mask & 0x1F;

        if (clamped == lastPlayerLedMask) {
            return;
        }

        lastPlayerLedMask = clamped;

        SmartDashboard.putNumber(
            prefix + "/PlayerLeds",
            clamped
        );
    }

    /**
     * Illuminates a number of player indicator LEDs from left to right.
     *
     * @param count number of LEDs to illuminate, clamped to 0–5
     */
    public void setPlayerLedCount(int count) {
        int clamped = MathUtil.clamp(count, 0, 5);

        int mask = clamped == 0
            ? 0
            : (1 << clamped) - 1;

        setPlayerLedsMask(mask);
    }

    /**
     * Creates a command that triggers a one-shot haptic pulse.
     *
     * @param type haptic clip key
     * @return instant command that runs while disabled
     */
    public Command hapticOnceCommand(String type) {
        return Commands.runOnce(
            () -> onceHaptic(type)
        ).ignoringDisable(true);
    }

    /**
     * Creates a command that loops a haptic clip while active.
     *
     * @param type haptic clip key
     * @return start-end command that runs while disabled
     */
    public Command hapticWhileCommand(String type) {
        return Commands.startEnd(
            () -> startHaptic(type),
            () -> endHaptic(type)
        ).ignoringDisable(true);
    }

    /**
     * Creates an instant command that configures one trigger.
     *
     * @param side target trigger
     * @param mode trigger mode
     * @param start starting parameter
     * @param end ending parameter
     * @param force resistance or vibration amplitude
     * @return instant command that runs while disabled
     */
    public Command setTriggerCommand(
        TriggerSide side,
        TriggerMode mode,
        int start,
        int end,
        int force
    ) {
        return Commands.runOnce(
            () -> setTriggerEffect(side, mode, start, end, force)
        ).ignoringDisable(true);
    }

    /**
     * Creates an instant command that configures both triggers.
     *
     * @param mode trigger mode
     * @param start starting parameter
     * @param end ending parameter
     * @param force resistance or vibration amplitude
     * @return instant command that runs while disabled
     */
    public Command setTriggerCommand(
        TriggerMode mode,
        int start,
        int end,
        int force
    ) {
        return Commands.runOnce(
            () -> setTriggerEffect(mode, start, end, force)
        ).ignoringDisable(true);
    }

    /**
     * Creates a command that activates one trigger effect until interrupted.
     *
     * @param side target trigger
     * @param mode trigger mode
     * @param start starting parameter
     * @param end ending parameter
     * @param force resistance or vibration amplitude
     * @return start-end command that runs while disabled
     */
    public Command triggerWhileCommand(
        TriggerSide side,
        TriggerMode mode,
        int start,
        int end,
        int force
    ) {
        return Commands.startEnd(
            () -> setTriggerEffect(side, mode, start, end, force),
            () -> setTriggerEffect(
                side,
                TriggerMode.OFF,
                0,
                0,
                0
            )
        ).ignoringDisable(true);
    }

    /**
     * Creates a command that activates both trigger effects until interrupted.
     *
     * @param mode trigger mode
     * @param start starting parameter
     * @param end ending parameter
     * @param force resistance or vibration amplitude
     * @return start-end command that runs while disabled
     */
    public Command triggerWhileCommand(
        TriggerMode mode,
        int start,
        int end,
        int force
    ) {
        return Commands.startEnd(
            () -> setTriggerEffect(mode, start, end, force),
            this::resetTriggers
        ).ignoringDisable(true);
    }

    /**
     * Creates a command that resets both adaptive triggers.
     *
     * @return instant reset command
     */
    public Command resetTriggersCommand() {
        return Commands.runOnce(
            this::resetTriggers
        ).ignoringDisable(true);
    }

    /**
     * Creates a command that sets the lightbar color and animation.
     *
     * @param hexColor six-digit RGB hex color
     * @param effect desired animation
     * @return instant lightbar command
     */
    public Command setLightbarCommand(
        String hexColor,
        LightbarEffect effect
    ) {
        return Commands.runOnce(
            () -> setLightbar(hexColor, effect)
        ).ignoringDisable(true);
    }

    /**
     * Creates a command that sets the lightbar color and animation.
     *
     * @param color WPILib RGB color
     * @param effect desired animation
     * @return instant lightbar command
     */
    public Command setLightbarCommand(
        Color color,
        LightbarEffect effect
    ) {
        return Commands.runOnce(
            () -> setLightbar(color, effect)
        ).ignoringDisable(true);
    }

    /**
     * Creates a command that sets the player indicator LED bitmask.
     *
     * @param mask five-bit LED mask
     * @return instant LED command
     */
    public Command setPlayerLedsCommand(int mask) {
        return Commands.runOnce(
            () -> setPlayerLedsMask(mask)
        ).ignoringDisable(true);
    }

    /**
     * Creates a command that illuminates a number of player LEDs.
     *
     * @param count number of LEDs to illuminate, clamped to 0–5
     * @return instant LED command
     */
    public Command setPlayerLedCountCommand(int count) {
        return Commands.runOnce(
            () -> setPlayerLedCount(count)
        ).ignoringDisable(true);
    }

    /**
     * Disables WPILib's default rumble output.
     *
     * <p>Rumble is intentionally handled through the Raiju haptic system.
     *
     * @param type rumble motor type
     * @param value rumble intensity
     */
    @Override
    public void setRumble(RumbleType type, double value) {
        // Intentionally unused: Raiju owns controller haptic output.
    }
}
