// Copyright (c) FIRST and other WPILib contributors.
// Open Source Software; you can modify and/or share it under the terms of
// the WPILib BSD license file in the root directory of this project.

package frc.robot;

import edu.wpi.first.wpilibj.util.Color;
import edu.wpi.first.wpilibj2.command.Command;
import edu.wpi.first.wpilibj2.command.Commands;
import frc.robot.utils.DualSenseController;
import frc.robot.utils.DualSenseController.LightbarEffect;
import frc.robot.utils.DualSenseController.MixingType;
import frc.robot.utils.DualSenseController.TriggerMode;
import frc.robot.utils.DualSenseController.TriggerSide;

public class RobotContainer {
  private final DualSenseController driver =
      new DualSenseController(0, "DriverController");

  public RobotContainer() {
    configureBindings();
  }

  private void configureBindings() {
    // Hold L1: Intake loop haptic + stiff RIGID wall on L2 + 3 player LEDs
    driver.L1()
        .whileTrue(
            Commands.parallel(
                driver.hapticWhileCommand("intake"),
                driver.triggerWhileCommand(TriggerSide.LEFT, TriggerMode.RIGID, 45, 0, 190),
                driver.setLightbarCommand(Color.kDeepSkyBlue, LightbarEffect.SOLID),
                driver.setPlayerLedCountCommand(3)));

    // Press R1: Shoot kick one-shot haptic + green pulse lightbar + all 5 player LEDs
    driver.R1()
        .onTrue(
            Commands.parallel(
                driver.hapticOnceCommand("shoot"),
                driver.setLightbarCommand(Color.kLimeGreen, LightbarEffect.PULSE),
                driver.setPlayerLedCountCommand(5)));

    // Hold Cross (X): Breakaway PULSE detent on R2 (start=80, end=145, force=235) + lockon chirp
    driver.cross()
        .whileTrue(
            Commands.parallel(
                driver.hapticOnceCommand("lockon"),
                driver.triggerWhileCommand(TriggerSide.RIGHT, TriggerMode.PULSE, 80, 145, 235),
                driver.setLightbarCommand("#A6E3A1", LightbarEffect.SOLID)));

    // Hold Circle (O): Brownout warning (Red blink + R2 vibration at 45 Hz + brownout shudder)
    driver.circle()
        .whileTrue(
            Commands.parallel(
                driver.hapticWhileCommand("brownout"),
                driver.triggerWhileCommand(TriggerSide.RIGHT, TriggerMode.VIBRATION, 25, 45, 245),
                driver.setLightbarCommand(Color.kRed, LightbarEffect.BLINK),
                driver.setPlayerLedCountCommand(1)));

    // Press Triangle: Cycle mixing mode to DUCK + trigger bump haptic
    driver.triangle()
        .onTrue(
            Commands.sequence(
                Commands.runOnce(() -> driver.setMixingType(MixingType.DUCK)).ignoringDisable(true),
                driver.hapticOnceCommand("bump")));

    // Press Square: Reset triggers, haptics, LEDs, and return lightbar to Alliance color
    driver.square()
        .onTrue(
            Commands.parallel(
                driver.resetTriggersCommand(),
                Commands.runOnce(driver::resetHaptics).ignoringDisable(true),
                driver.setLightbarCommand("#89B4FA", LightbarEffect.ALLIANCE),
                driver.setPlayerLedCountCommand(0)));
  }

  public Command getAutonomousCommand() {
    return Commands.print("No autonomous command configured");
  }
}
