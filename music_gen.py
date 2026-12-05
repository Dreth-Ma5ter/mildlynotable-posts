"""Royalty-free chill lo-fi beat & warm Rhodes generator for @mildlynotable.daily Reels."""

from __future__ import annotations

import math
import random
import struct
import subprocess
import tempfile
import wave
from pathlib import Path

SAMPLE_RATE = 44100

# 3 chill lo-fi 4-chord progressions (bass MIDI, chord MIDIs, top melody MIDI)
PROGRESSIONS = [
    # 0: Sunset Lo-Fi (Fmaj9 -> Em7 -> Dm9 -> Cmaj9)
    [
        (41, [53, 57, 60, 64, 67], [72, 69]),
        (40, [52, 55, 59, 62, 67], [71, 67]),
        (38, [50, 53, 57, 60, 64], [69, 64]),
        (36, [48, 52, 55, 59, 62], [67, 64]),
    ],
    # 1: Midnight Desk (Am9 -> Fmaj7 -> Dm9 -> E7sus4)
    [
        (45, [57, 60, 64, 67, 71], [76, 72]),
        (41, [53, 57, 60, 64, 69], [72, 69]),
        (38, [50, 53, 57, 60, 64], [69, 65]),
        (40, [52, 57, 59, 62, 64], [71, 67]),
    ],
    # 2: Rainy Window (Ebmaj7 -> Cm9 -> Abmaj7 -> Bb6)
    [
        (39, [51, 55, 58, 62, 67], [70, 67]),
        (36, [48, 51, 55, 58, 62], [67, 63]),
        (44, [56, 60, 63, 67, 70], [72, 68]),
        (46, [58, 62, 65, 67, 72], [70, 65]),
    ],
]


def midi_to_hz(midi: float) -> float:
    return 440.0 * (2.0 ** ((midi - 69.0) / 12.0))


def synthesize_chill_lofi_wav(wav_path: Path, duration: float, variant: int = 0) -> None:
    """Synthesize a warm chill lo-fi instrumental (Rhodes + sub-bass + soft brushed drums)."""
    rng = random.Random(100 + variant)
    prog = PROGRESSIONS[variant % len(PROGRESSIONS)]
    num_samples = int(duration * SAMPLE_RATE)

    # ~74 BPM feel: 4 chords spanning the duration (~1.825s per 2-beat chord)
    chord_dur = duration / len(prog)
    beat_dur = chord_dur / 2.0  # 2 beats per chord -> 8 beats total

    left = [0.0] * num_samples
    right = [0.0] * num_samples

    # Subtle warm room/vinyl floor
    lp_noise = 0.0
    for i in range(num_samples):
        white = rng.uniform(-1.0, 1.0)
        lp_noise = 0.92 * lp_noise + 0.08 * white
        floor = lp_noise * 0.008
        left[i] += floor
        right[i] += floor

    # 1. Warm Rhodes chords + soft top melody + sub-bass
    for c_idx, (bass_midi, chord, melody) in enumerate(prog):
        c_start = int(c_idx * chord_dur * SAMPLE_RATE)
        c_end = min(num_samples, int((c_idx + 1) * chord_dur * SAMPLE_RATE) + int(0.35 * SAMPLE_RATE))
        bass_hz = midi_to_hz(bass_midi)

        # Smooth warm sub-bass
        for i in range(c_start, c_end):
            t_local = (i - c_start) / SAMPLE_RATE
            att = min(1.0, t_local / 0.035)
            rel = 1.0
            if i > c_start + int(chord_dur * SAMPLE_RATE):
                rel = max(0.0, 1.0 - (i - (c_start + int(chord_dur * SAMPLE_RATE))) / (0.35 * SAMPLE_RATE))
            env = att * math.exp(-t_local * 0.65) * rel
            sub = (math.sin(2.0 * math.pi * bass_hz * t_local) + 0.25 * math.sin(4.0 * math.pi * bass_hz * t_local)) * env * 0.19
            left[i] += sub
            right[i] += sub

        # Warm electric piano chords (gentle strum)
        for n_idx, midi in enumerate(chord):
            freq = midi_to_hz(midi)
            strum = int(n_idx * 0.022 * SAMPLE_RATE)
            pan = 0.32 + (n_idx / max(1, len(chord) - 1)) * 0.36
            gl, gr = math.cos(pan * math.pi * 0.5), math.sin(pan * math.pi * 0.5)
            start_i = c_start + strum
            for i in range(start_i, c_end):
                t_local = (i - start_i) / SAMPLE_RATE
                att = min(1.0, t_local / 0.025)
                rel = 1.0
                if i > c_start + int(chord_dur * SAMPLE_RATE):
                    rel = max(0.0, 1.0 - (i - (c_start + int(chord_dur * SAMPLE_RATE))) / (0.35 * SAMPLE_RATE))
                env = att * math.exp(-t_local * 0.85) * rel
                tone = (
                    math.sin(2.0 * math.pi * freq * t_local)
                    + 0.20 * math.sin(2.0 * math.pi * freq * 2.0 * t_local) * math.exp(-t_local * 1.4)
                    + 0.05 * math.sin(2.0 * math.pi * freq * 3.0 * t_local) * math.exp(-t_local * 3.2)
                ) * env * 0.11
                left[i] += tone * gl
                right[i] += tone * gr

        # Two delicate bell-like top melody plucks per chord
        for m_idx, m_midi in enumerate(melody):
            m_freq = midi_to_hz(m_midi)
            m_start = c_start + int((0.45 + m_idx * 0.72) * beat_dur * SAMPLE_RATE)
            m_end = min(num_samples, m_start + int(1.1 * SAMPLE_RATE))
            gl, gr = (0.76, 0.65) if m_idx % 2 == 0 else (0.65, 0.76)
            for i in range(m_start, m_end):
                t_local = (i - m_start) / SAMPLE_RATE
                att = min(1.0, t_local / 0.015)
                env = att * math.exp(-t_local * 2.4)
                note = (math.sin(2.0 * math.pi * m_freq * t_local) + 0.14 * math.sin(4.0 * math.pi * m_freq * t_local)) * env * 0.085
                left[i] += note * gl
                right[i] += note * gr

    # 2. Soft dusty lo-fi drums across 8 beats (warm kick, brushed snare, swung hi-hats)
    for b in range(8):
        b_start = int(b * beat_dur * SAMPLE_RATE)

        # Kick on beats 0, 2, 4, 6 + gentle syncopated kick on 3.5 & 7.5
        kick_offsets = [0.0] if b % 2 == 0 else ([0.56 * beat_dur] if b in (3, 7) else [])
        for off in kick_offsets:
            ks = b_start + int(off * SAMPLE_RATE)
            ke = min(num_samples, ks + int(0.18 * SAMPLE_RATE))
            phase = 0.0
            for i in range(ks, ke):
                t_k = (i - ks) / SAMPLE_RATE
                f_k = 48.0 + 75.0 * math.exp(-t_k * 36.0)
                phase += 2.0 * math.pi * f_k / SAMPLE_RATE
                env = min(1.0, t_k / 0.004) * math.exp(-t_k * 16.0)
                val = math.sin(phase) * env * 0.24
                left[i] += val
                right[i] += val

        # Soft brushed rim/snare on backbeats 1, 3, 5, 7
        if b % 2 == 1:
            ss = b_start
            se = min(num_samples, ss + int(0.14 * SAMPLE_RATE))
            lp_s = 0.0
            for i in range(ss, se):
                t_s = (i - ss) / SAMPLE_RATE
                w = rng.uniform(-1.0, 1.0)
                lp_s = 0.72 * lp_s + 0.28 * w
                body = math.sin(2.0 * math.pi * 185.0 * t_s) * math.exp(-t_s * 34.0) * 0.4
                env = min(1.0, t_s / 0.003) * math.exp(-t_s * 26.0)
                val = (lp_s * 0.65 + body) * env * 0.11
                left[i] += val * 0.96
                right[i] += val * 1.04

        # Soft swung closed hi-hat on 8ths
        for sub_off in (0.0, 0.56 * beat_dur):
            hs = b_start + int(sub_off * SAMPLE_RATE)
            he = min(num_samples, hs + int(0.055 * SAMPLE_RATE))
            prev = 0.0
            for i in range(hs, he):
                t_h = (i - hs) / SAMPLE_RATE
                w = rng.uniform(-1.0, 1.0)
                hp = w - prev * 0.85
                prev = w
                env = min(1.0, t_h / 0.002) * math.exp(-t_h * 68.0)
                val = hp * env * (0.032 if sub_off == 0.0 else 0.020)
                left[i] += val * 1.08
                right[i] += val * 0.92

    frames = bytearray()
    for i in range(num_samples):
        sl = math.tanh(left[i]) * 0.88
        sr = math.tanh(right[i]) * 0.88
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
    """Create a polished chill lo-fi AAC .m4a track with warm lowpass and smooth fades."""
    fade_out_start = max(0.5, duration - 0.9)
    audio_filter = (
        f"lowpass=f=2200,"
        f"aecho=0.8:0.75:45|75:0.18|0.12,"
        f"volume=0.95,"
        f"afade=t=in:st=0:d=0.40,"
        f"afade=t=out:st={fade_out_start:.2f}:d=0.90"
    )

    with tempfile.TemporaryDirectory() as tmp_dir:
        if custom_track is not None:
            cmd = [
                ffmpeg_exe, "-y",
                "-stream_loop", "-1",
                "-i", str(custom_track),
                "-t", f"{duration:.2f}",
                "-af", f"volume=0.35,afade=t=in:st=0:d=0.40,afade=t=out:st={fade_out_start:.2f}:d=0.90",
                "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
                str(out_m4a),
            ]
        else:
            raw_wav = Path(tmp_dir) / "raw.wav"
            synthesize_chill_lofi_wav(raw_wav, duration=duration, variant=variant)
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
