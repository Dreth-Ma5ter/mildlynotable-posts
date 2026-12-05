"""Royalty-free minimal ambient / warm Rhodes loop generator for @mildlynotable.daily Reels."""

from __future__ import annotations

import math
import struct
import subprocess
import tempfile
import wave
from pathlib import Path

SAMPLE_RATE = 44100

# 3 warm minimalist jazz/ambient chord progressions (MIDI note numbers)
PROGRESSIONS = [
    # 0: Warm Lo-Fi (Fmaj7 -> Dm9)
    [
        [53, 60, 64, 69, 72],
        [50, 57, 60, 64, 69],
    ],
    # 1: Soft Editorial (Cmaj9 -> Am9)
    [
        [48, 55, 59, 62, 67],
        [45, 52, 55, 59, 64],
    ],
    # 2: Evening Chill (Ebmaj7 -> Cm9)
    [
        [51, 58, 62, 67, 70],
        [48, 55, 58, 62, 67],
    ],
]


def midi_to_hz(midi: float) -> float:
    return 440.0 * (2.0 ** ((midi - 69.0) / 12.0))


def synthesize_rhodes_wav(wav_path: Path, duration: float, variant: int = 0) -> None:
    """Synthesize a warm stereo electric-piano ambient chord progression to WAV."""
    prog = PROGRESSIONS[variant % len(PROGRESSIONS)]
    num_samples = int(duration * SAMPLE_RATE)
    chord_dur = duration / len(prog)

    left = [0.0] * num_samples
    right = [0.0] * num_samples

    for c_idx, chord in enumerate(prog):
        c_start = int(c_idx * chord_dur * SAMPLE_RATE)
        c_end = min(num_samples, int((c_idx + 1) * chord_dur * SAMPLE_RATE) + int(0.45 * SAMPLE_RATE))

        for n_idx, midi in enumerate(chord):
            freq = midi_to_hz(midi)
            # Subtle stereo spread & slight arpeggiated strum (28ms per note)
            strum_offset = int(n_idx * 0.028 * SAMPLE_RATE)
            pan = 0.35 + (n_idx / max(1, len(chord) - 1)) * 0.30  # 0.35..0.65
            gain_l = math.cos(pan * math.pi * 0.5)
            gain_r = math.sin(pan * math.pi * 0.5)
            detune = 1.0 + ((n_idx % 2) * 2 - 1) * 0.0012

            start_i = c_start + strum_offset
            for i in range(start_i, c_end):
                t_local = (i - start_i) / SAMPLE_RATE
                # Gentle attack + warm sustain decay
                attack = min(1.0, t_local / 0.045)
                release = 1.0
                if i > c_start + int(chord_dur * SAMPLE_RATE):
                    rel_t = (i - (c_start + int(chord_dur * SAMPLE_RATE))) / (0.45 * SAMPLE_RATE)
                    release = max(0.0, 1.0 - rel_t)
                env = attack * math.exp(-t_local * 0.42) * release

                # Warm Rhodes-like harmonics (fundamental + gentle 2nd + soft 3rd bell)
                w1 = math.sin(2.0 * math.pi * freq * t_local)
                w2 = 0.22 * math.sin(2.0 * math.pi * (freq * 2.0) * t_local) * math.exp(-t_local * 1.1)
                w3 = 0.06 * math.sin(2.0 * math.pi * (freq * 3.0 * detune) * t_local) * math.exp(-t_local * 3.5)
                sample = (w1 + w2 + w3) * env * 0.14

                left[i] += sample * gain_l
                right[i] += sample * gain_r

    # Gentle soft-clip & 16-bit PCM write
    frames = bytearray()
    for i in range(num_samples):
        sl = math.tanh(left[i]) * 0.85
        sr = math.tanh(right[i]) * 0.85
        frames.extend(struct.pack("<hh", int(sl * 32767), int(sr * 32767)))

    wav_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(bytes(frames))


def prepare_audio_m4a(
    ffmpeg_exe: str,
    out_m4a: Path,
    duration: float,
    variant: int = 0,
    custom_track: Path | None = None,
) -> None:
    """Create a polished AAC .m4a track with warm lowpass, subtle echo, and smooth fades."""
    fade_out_start = max(0.5, duration - 0.9)
    audio_filter = (
        f"lowpass=f=2400,"
        f"aecho=0.8:0.75:55|85:0.22|0.15,"
        f"volume=0.85,"
        f"afade=t=in:st=0:d=0.45,"
        f"afade=t=out:st={fade_out_start:.2f}:d=0.90"
    )

    with tempfile.TemporaryDirectory() as tmp_dir:
        if custom_track is not None:
            src_audio = custom_track
            cmd = [
                ffmpeg_exe, "-y",
                "-stream_loop", "-1",
                "-i", str(src_audio),
                "-t", f"{duration:.2f}",
                "-af", f"volume=0.35,afade=t=in:st=0:d=0.45,afade=t=out:st={fade_out_start:.2f}:d=0.90",
                "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
                str(out_m4a),
            ]
        else:
            raw_wav = Path(tmp_dir) / "raw.wav"
            synthesize_rhodes_wav(raw_wav, duration=duration, variant=variant)
            cmd = [
                ffmpeg_exe, "-y",
                "-i", str(raw_wav),
                "-t", f"{duration:.2f}",
                "-af", audio_filter,
                "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
                str(out_m4a),
            ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode != 0 or not out_m4a.exists():
            raise RuntimeError(f"Audio render failed: {res.stderr}")
