{ pkgs ? import <nixpkgs> {} }:

(pkgs.buildFHSEnv {
  name = "raiju-fhs-env";

  targetPkgs = pkgs: with pkgs; [
    zsh

    # Robot / WPILib build tools
    jdk21
    gradle

    # Raijū Driver Station daemon & audio/HID libraries
    python3
    python3Packages.numpy
    python3Packages.sounddevice
    python3Packages.hidapi
    python3Packages.pip
    portaudio
    hidapi

    # OpenGL, GLX, XWayland & C++ runtime libs for WPILib Sim
    stdenv.cc.cc.lib
    zlib
    libGL
    libglvnd
    mesa
    glfw
    udev
    libx11
    libxext
    libxrandr
    libxinerama
    libxcursor
    libxi
    libxxf86vm
  ];

  profile = ''
    export WAYLAND_DISPLAY=""
    export LD_LIBRARY_PATH="/run/opengl-driver/lib:/usr/lib:/usr/lib64:$LD_LIBRARY_PATH"
  '';

  runScript = "zsh";
}).env
