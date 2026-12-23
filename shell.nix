{ pkgs ? import <nixpkgs> {} }:

let
  runtimeLibs = with pkgs; [
    stdenv.cc.cc.lib
    zlib
    libGL
    libglvnd
    mesa
    glfw
    udev
    portaudio
    hidapi
    libx11
    libxext
    libxrandr
    libxinerama
    libxcursor
    libxi
    libxxf86vm
  ];

  fhsRunner = pkgs.buildFHSEnv {
    name = "raiju-sim";
    targetPkgs = _: with pkgs; [
      jdk21
      gradle
      python3
      python3Packages.numpy
      python3Packages.sounddevice
      python3Packages.hidapi
      python3Packages.tkinter
    ] ++ runtimeLibs;

    profile = ''
      export WAYLAND_DISPLAY=""
      export JAVA_HOME="${pkgs.jdk21.home}"
      export LD_LIBRARY_PATH="/run/opengl-driver/lib:/usr/lib:/usr/lib64:$LD_LIBRARY_PATH"
    '';
  };
in
pkgs.mkShell {
  buildInputs = with pkgs; [
    jdk21
    jdk25
    gradle
    fhsRunner
    python3
    python3Packages.numpy
    python3Packages.sounddevice
    python3Packages.hidapi
    python3Packages.tkinter
    python3Packages.pip
  ] ++ runtimeLibs;

  JAVA_HOME = "${pkgs.jdk21.home}";
  JDTLS_JAVA_HOME = "${pkgs.jdk25.home}";
  LD_LIBRARY_PATH = "/run/opengl-driver/lib:${pkgs.lib.makeLibraryPath runtimeLibs}";
}
