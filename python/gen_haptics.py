import math
import os
import struct
import wave

SAMPLE_RATE = 48000

def write_stereo_wav(path: str, samples_l: list[float], samples_r: list[float]):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        frames = bytearray()
        for l_val, r_val in zip(samples_l, samples_r):
            l_int = max(-32767, min(32767, int(l_val * 32767)))
            r_int = max(-32767, min(32767, int(r_val * 32767)))
            frames.extend(struct.pack("<hh", l_int, r_int))
        wf.writeframes(frames)

def gen_shoot(out_dir: str):
    dur = 0.18
    n = int(SAMPLE_RATE * dur)
    l_buf, r_buf = [], []
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        frac = t / dur
        freq = 140.0 * ((1.0 - frac) ** 1.4) + 55.0
        env = math.exp(-14.0 * t) * min(1.0, t / 0.004)
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        sig = env * math.sin(phase)
        l_buf.append(sig)
        r_buf.append(sig)
    write_stereo_wav(os.path.join(out_dir, "shoot.wav"), l_buf, r_buf)

def gen_intake(out_dir: str):
    dur = 0.40
    n = int(SAMPLE_RATE * dur)
    l_buf, r_buf = [], []
    for i in range(n):
        t = i / SAMPLE_RATE
        mod = 0.65 + 0.35 * math.sin(2.0 * math.pi * 12.5 * t)
        sig = 0.55 * mod * math.sin(2.0 * math.pi * 85.0 * t)
        l_buf.append(sig)
        r_buf.append(sig * 0.9)
    write_stereo_wav(os.path.join(out_dir, "intake.wav"), l_buf, r_buf)

def gen_lockon(out_dir: str):
    dur = 0.16
    n = int(SAMPLE_RATE * dur)
    l_buf, r_buf = [], []
    for i in range(n):
        t = i / SAMPLE_RATE
        pulse1 = math.exp(-45.0 * ((t - 0.025) ** 2) * 100) if t < 0.07 else 0.0
        pulse2 = math.exp(-45.0 * ((t - 0.105) ** 2) * 100) if t >= 0.08 else 0.0
        sig = 0.85 * (pulse1 + pulse2) * math.sin(2.0 * math.pi * 135.0 * t)
        l_buf.append(sig)
        r_buf.append(sig)
    write_stereo_wav(os.path.join(out_dir, "lockon.wav"), l_buf, r_buf)

def gen_brownout(out_dir: str):
    dur = 0.45
    n = int(SAMPLE_RATE * dur)
    l_buf, r_buf = [], []
    for i in range(n):
        t = i / SAMPLE_RATE
        carrier = math.sin(2.0 * math.pi * 58.0 * t)
        gate_l = 1.0 if math.sin(2.0 * math.pi * 14.0 * t) >= 0 else 0.15
        gate_r = 1.0 if math.sin(2.0 * math.pi * 14.0 * t) < 0 else 0.15
        l_buf.append(0.95 * gate_l * carrier)
        r_buf.append(0.95 * gate_r * carrier)
    write_stereo_wav(os.path.join(out_dir, "brownout.wav"), l_buf, r_buf)

def gen_bump(out_dir: str):
    dur = 0.10
    n = int(SAMPLE_RATE * dur)
    l_buf, r_buf = [], []
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.exp(-26.0 * t)
        sig = 0.8 * env * math.sin(2.0 * math.pi * 70.0 * t)
        l_buf.append(sig)
        r_buf.append(sig)
    write_stereo_wav(os.path.join(out_dir, "bump.wav"), l_buf, r_buf)

if __name__ == "__main__":
    base = os.path.dirname(os.path.abspath(__file__))
    target = os.path.join(base, "haptics")
    gen_shoot(target)
    gen_intake(target)
    gen_lockon(target)
    gen_brownout(target)
    gen_bump(target)
    print(f"Generated 5 haptic waveforms in {target}/")
