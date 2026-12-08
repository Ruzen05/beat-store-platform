"""Pure-Python synthesized WAV beat preview generator."""

from __future__ import annotations

import io
import math
import struct
import wave


def synthesize_beat_preview_wav(
    bpm: int,
    base_freq_hz: float = 110.0,
    bars: int = 2,
    sample_rate: int = 22050,
) -> bytes:
    """Synthesize a crisp kick/hat/bass rhythmic WAV preview matching the beat's BPM."""
    seconds_per_beat = 60.0 / max(50, bpm)
    duration = max(1.0, min(6.0, bars * 4 * seconds_per_beat))
    total_samples = int(sample_rate * duration)
    step_dur = seconds_per_beat / 2.0  # eighth notes

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)

        frames = bytearray()
        for idx in range(total_samples):
            t = idx / sample_rate
            step_pos = (t % step_dur) / step_dur
            beat_index = int(t / step_dur) % 8

            # Sub bass pulse synced to root frequency
            bass = 0.35 * math.sin(2.0 * math.pi * base_freq_hz * t) * math.exp(-3.0 * step_pos)
            # Kick transient on steps 0, 3, 4
            kick = 0.0
            if beat_index in (0, 3, 4):
                freq = 140.0 * math.exp(-18.0 * step_pos) + 45.0
                kick = 0.5 * math.sin(2.0 * math.pi * freq * step_pos) * math.exp(-10.0 * step_pos)
            # Crisp metallic hi-hat pulse on off-beats
            hat = 0.0
            if beat_index % 2 == 1:
                hat = (
                    0.18
                    * math.sin(2.0 * math.pi * 6200.0 * t)
                    * math.sin(2.0 * math.pi * 1730.0 * t)
                    * math.exp(-28.0 * step_pos)
                )

            sample = max(-0.98, min(0.98, bass + kick + hat))
            frames.extend(struct.pack("<h", int(sample * 32767)))

        wav.writeframes(bytes(frames))
    return buf.getvalue()
