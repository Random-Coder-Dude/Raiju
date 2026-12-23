import os
import threading
import wave
import numpy as np
import sounddevice as sd

SAMPLE_RATE = 48000

class HapticAudioEngine:
    """Streams real-time mixed .wav haptic clips to DualSense LRA channels 2 & 3."""

    def __init__(self, haptics_dir: str, mapping: dict[str, str], monitor_speakers: bool = False):
        self.clips: dict[str, np.ndarray] = {}
        self.cursors: dict[str, int] = {}
        self.active_types: list[str] = []
        self.mix_mode: int = 0
        self.monitor_speakers = monitor_speakers
        self.lock = threading.Lock()
        self.stream = None

        for key, filename in mapping.items():
            full_path = os.path.join(haptics_dir, filename)
            if os.path.exists(full_path):
                self.clips[key] = self._load_wav(full_path)

    def _load_wav(self, path: str) -> np.ndarray:
        with wave.open(path, "rb") as wf:
            ch = wf.getnchannels()
            sw = wf.getsampwidth()
            frames = wf.readframes(wf.getnframes())
            if sw == 2:
                data = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
            else:
                data = np.zeros(0, dtype=np.float32)
            if ch == 1:
                data = np.column_stack((data, data))
            elif ch >= 2:
                data = data.reshape(-1, ch)[:, :2]
            return data

    def start(self):
        if self.monitor_speakers:
            self.stream = sd.OutputStream(
                samplerate=SAMPLE_RATE,
                channels=2,
                dtype="float32",
                blocksize=512,
                callback=self._audio_callback,
            )
            self.stream.start()
            print("[Raiju] Audio haptics routed to desktop speakers (--audio-monitor).")
            return

        device_idx = None
        for idx, dev in enumerate(sd.query_devices()):
            name = dev.get("name", "").lower()
            if ("wireless controller" in name or "dualsense" in name) and dev.get("max_output_channels", 0) >= 4:
                device_idx = idx
                break

        if device_idx is None:
            print("[Raiju] DualSense 4-channel USB audio device not found (triggers/LEDs will still run).")
            return

        self.stream = sd.OutputStream(
            device=device_idx,
            samplerate=SAMPLE_RATE,
            channels=4,
            dtype="float32",
            blocksize=512,
            callback=self._audio_callback,
        )
        self.stream.start()
        print(f"[Raiju] DualSense 4-ch audio haptics active on device #{device_idx}.")

    def stop(self):
        if self.stream is not None:
            self.stream.stop()
            self.stream.close()
            self.stream = None

    def update_state(self, active_types: list[str], mix_mode: int):
        with self.lock:
            for t in active_types:
                if t not in self.active_types:
                    self.cursors[t] = 0
            self.active_types = list(active_types)
            self.mix_mode = mix_mode

    def _audio_callback(self, outdata: np.ndarray, frames: int, _time_info, _status):
        outdata.fill(0.0)
        with self.lock:
            active = [t for t in self.active_types if t in self.clips and len(self.clips[t]) > 0]
            mode = self.mix_mode

            if not active:
                return

            chunks: list[np.ndarray] = []
            for t in active:
                clip = self.clips[t]
                cur = self.cursors.get(t, 0)
                chunk = np.zeros((frames, 2), dtype=np.float32)
                rem = frames
                pos = 0
                while rem > 0:
                    take = min(rem, len(clip) - cur)
                    chunk[pos : pos + take] = clip[cur : cur + take]
                    pos += take
                    rem -= take
                    cur = (cur + take) % len(clip)
                self.cursors[t] = cur
                chunks.append(chunk)

        mixed = np.zeros((frames, 2), dtype=np.float32)
        if mode == 0:  # ADD
            for c in chunks:
                mixed += c
        elif mode == 1:  # NORMALIZE
            for c in chunks:
                mixed += c
            mixed /= len(chunks)
        elif mode == 2:  # PEAK
            for c in chunks:
                mask = np.abs(c) > np.abs(mixed)
                mixed = np.where(mask, c, mixed)
        elif mode == 3:  # DUCK
            for idx, c in enumerate(chunks):
                weight = 1.0 if idx == len(chunks) - 1 else 0.25
                mixed += c * weight
        elif mode == 4:  # MODULATE
            mixed = chunks[0].copy()
            for c in chunks[1:]:
                mixed *= 0.5 + 0.5 * c

        mixed = np.clip(mixed, -1.0, 1.0)
        if self.monitor_speakers:
            outdata[:, :2] = mixed
        else:
            outdata[:, 2:4] = mixed
