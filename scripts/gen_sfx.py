"""Pure-stdlib 48kHz stereo procedural UI transition SFX synthesizer for Blissprint Reel."""
from __future__ import annotations

import argparse
import math
from pathlib import Path
import random
import struct
from typing import Iterable
import wave

SAMPLE_RATE = 48000
SOUND_NAMES = ("click", "pop", "whoosh", "chime")


def _biquad_bandpass(samples: list[float], freqs: list[float], q: float) -> list[float]:
    """Apply a time-varying constant-skirt-gain biquad bandpass filter."""
    out: list[float] = []
    x1 = x2 = y1 = y2 = 0.0
    two_pi_over_sr = 2.0 * math.pi / SAMPLE_RATE
    for x0, fc in zip(samples, freqs):
        fc_c = max(40.0, min(fc, SAMPLE_RATE * 0.45))
        w0 = fc_c * two_pi_over_sr
        cos_w0 = math.cos(w0)
        alpha = math.sin(w0) / (2.0 * q)
        b0 = alpha
        b1 = 0.0
        b2 = -alpha
        a0 = 1.0 + alpha
        a1 = -2.0 * cos_w0
        a2 = 1.0 - alpha
        y0 = (b0 * x0 + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2) / a0
        out.append(y0)
        x2, x1 = x1, x0
        y2, y1 = y1, y0
    return out


def _biquad_lowpass(samples: list[float], fc: float, q: float = 0.707) -> list[float]:
    """Apply a smooth 2-pole Butterworth-style lowpass filter."""
    out: list[float] = []
    x1 = x2 = y1 = y2 = 0.0
    w0 = 2.0 * math.pi * max(40.0, min(fc, SAMPLE_RATE * 0.45)) / SAMPLE_RATE
    cos_w0 = math.cos(w0)
    alpha = math.sin(w0) / (2.0 * q)
    b0 = (1.0 - cos_w0) * 0.5
    b1 = 1.0 - cos_w0
    b2 = (1.0 - cos_w0) * 0.5
    a0 = 1.0 + alpha
    a1 = -2.0 * cos_w0
    a2 = 1.0 - alpha
    for x0 in samples:
        y0 = (b0 * x0 + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2) / a0
        out.append(y0)
        x2, x1 = x1, x0
        y2, y1 = y1, y0
    return out


def _remove_dc_and_window(
    left: list[float],
    right: list[float],
    fade_in_ms: float = 2.0,
    fade_out_ms: float = 8.0,
    target_peak: float = 0.65,
) -> tuple[list[float], list[float]]:
    n = len(left)
    if n == 0:
        return left, right
    mean_l = sum(left) / n
    mean_r = sum(right) / n
    l_out = [x - mean_l for x in left]
    r_out = [x - mean_r for x in right]

    fi = min(n // 2, max(1, int(SAMPLE_RATE * fade_in_ms / 1000.0)))
    fo = min(n // 2, max(1, int(SAMPLE_RATE * fade_out_ms / 1000.0)))
    for i in range(fi):
        g = 0.5 * (1.0 - math.cos(math.pi * i / fi))
        l_out[i] *= g
        r_out[i] *= g
    for i in range(fo):
        g = 0.5 * (1.0 - math.cos(math.pi * i / fo))
        idx = n - 1 - i
        l_out[idx] *= g
        r_out[idx] *= g

    peak = max(max(abs(x) for x in l_out), max(abs(x) for x in r_out), 1e-9)
    scale = target_peak / peak
    return [x * scale for x in l_out], [x * scale for x in r_out]


def _synth_click() -> tuple[list[float], list[float]]:
    """Crisp, tactile, warm mechanical/Figma UI click (~45ms)."""
    dur = 0.045
    n = int(SAMPLE_RATE * dur)
    rng = random.Random(101)

    noise_raw = [rng.uniform(-1.0, 1.0) for _ in range(n)]
    tick_hi = _biquad_bandpass(noise_raw, [2600.0] * n, q=1.8)
    tick_mid = _biquad_bandpass(noise_raw, [1200.0] * n, q=2.2)

    mono: list[float] = []
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        # Tactile woody pitch-drop body
        f = 185.0 + 310.0 * math.exp(-t / 0.0038)
        phase += 2.0 * math.pi * f / SAMPLE_RATE
        env_body = (1.0 - math.exp(-t / 0.0005)) * math.exp(-t / 0.0065)
        body = math.sin(phase) * env_body

        # Damped wooden resonance
        res = math.sin(2.0 * math.pi * 1080.0 * t) * math.exp(-t / 0.0032) * 0.28

        # Micro-transient crispness
        transient = (tick_hi[i] * 0.42 + tick_mid[i] * 0.35) * math.exp(-t / 0.0022)

        mono.append(body * 0.85 + res + transient)

    # Subtle 0.25ms Haas stereo micro-width
    shift = 12
    left = mono[:]
    right = [0.0] * shift + mono[:-shift]
    return _remove_dc_and_window(left, right, fade_in_ms=0.6, fade_out_ms=10.0, target_peak=0.62)


def _synth_pop() -> tuple[list[float], list[float]]:
    """Warm, organic upward-gliding card/pill pop (~85ms)."""
    dur = 0.085
    n = int(SAMPLE_RATE * dur)
    rng = random.Random(202)
    air = _biquad_bandpass([rng.uniform(-1.0, 1.0) for _ in range(n)], [1600.0] * n, q=1.5)

    left: list[float] = []
    right: list[float] = []
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        # Pitch rises smoothly then relaxes slightly for a natural warm bubble pop
        f = 225.0 + 315.0 * (1.0 - math.exp(-t / 0.0075)) - 65.0 * (1.0 - math.exp(-t / 0.032))
        phase += 2.0 * math.pi * f / SAMPLE_RATE
        attack = 1.0 - math.exp(-t / 0.0018)
        decay = math.exp(-t / 0.017)
        tone = (
            math.sin(phase) * 0.86
            + math.sin(2.0 * phase) * 0.14 * math.exp(-t / 0.012)
            + math.sin(2.0 * math.pi * 150.0 * t) * 0.20 * math.exp(-t / 0.0045)
        )
        sig = tone * attack * decay + air[i] * 0.10 * math.exp(-t / 0.005)
        # Gentle subtle stereo shimmer
        pan = 0.08 * math.sin(math.pi * i / n)
        left.append(sig * (1.0 - pan))
        right.append(sig * (1.0 + pan))

    return _remove_dc_and_window(left, right, fade_in_ms=1.8, fade_out_ms=16.0, target_peak=0.65)


def _synth_whoosh() -> tuple[list[float], list[float]]:
    """Silky, airy card-slide whoosh with smooth resonant sweep (~165ms)."""
    dur = 0.165
    n = int(SAMPLE_RATE * dur)
    rng_l = random.Random(303)
    rng_r = random.Random(304)

    shared = [rng_l.uniform(-1.0, 1.0) for _ in range(n)]
    n_l = [0.65 * s + 0.35 * rng_l.uniform(-1.0, 1.0) for s in shared]
    n_r = [0.65 * s + 0.35 * rng_r.uniform(-1.0, 1.0) for s in shared]

    freqs = []
    for i in range(n):
        u = i / max(1, n - 1)
        # Smooth rise to airy mid-high sweep, then soften back down
        freqs.append(360.0 + 1750.0 * (math.sin(math.pi * u) ** 1.25))

    bp_l = _biquad_bandpass(n_l, freqs, q=1.35)
    bp_r = _biquad_bandpass(n_r, freqs, q=1.35)
    body_l = _biquad_lowpass(n_l, 520.0, q=0.75)
    body_r = _biquad_lowpass(n_r, 520.0, q=0.75)

    left: list[float] = []
    right: list[float] = []
    for i in range(n):
        u = i / max(1, n - 1)
        # Asymmetric smooth swell peaking near 38%
        env = (u ** 0.85) * ((1.0 - u) ** 1.45) * 6.5
        # Gentle left-to-right spatial glide
        pan = -0.18 + 0.36 * u
        gl = math.sqrt(0.5 * (1.0 - pan))
        gr = math.sqrt(0.5 * (1.0 + pan))
        sl = (bp_l[i] * 0.78 + body_l[i] * 0.38) * env
        sr = (bp_r[i] * 0.78 + body_r[i] * 0.38) * env
        left.append(sl * gl)
        right.append(sr * gr)

    return _remove_dc_and_window(left, right, fade_in_ms=14.0, fade_out_ms=34.0, target_peak=0.60)


def _synth_chime() -> tuple[list[float], list[float]]:
    """Warm, muted two-note marimba/glass harmonic accent (~175ms)."""
    dur = 0.175
    n = int(SAMPLE_RATE * dur)

    # Two warm consonant notes (E5 -> B5 staggered by 24ms) with gentle octave-below body
    f1 = 659.25
    f2 = 987.77
    t2_start = 0.024

    left: list[float] = []
    right: list[float] = []
    for i in range(n):
        t = i / SAMPLE_RATE
        # Note 1
        att1 = 1.0 - math.exp(-t / 0.0025)
        dec1 = math.exp(-t / 0.044)
        n1 = (
            math.sin(2.0 * math.pi * f1 * t) * 0.72
            + math.sin(2.0 * math.pi * (f1 * 0.5) * t) * 0.24 * math.exp(-t / 0.032)
            + math.sin(2.0 * math.pi * (f1 * 2.0) * t) * 0.10 * math.exp(-t / 0.014)
        ) * att1 * dec1

        # Note 2
        n2 = 0.0
        if t >= t2_start:
            dt = t - t2_start
            att2 = 1.0 - math.exp(-dt / 0.0028)
            dec2 = math.exp(-dt / 0.052)
            n2 = (
                math.sin(2.0 * math.pi * f2 * dt) * 0.50
                + math.sin(2.0 * math.pi * (f2 * 0.5) * dt) * 0.16 * math.exp(-dt / 0.035)
                + math.sin(2.0 * math.pi * (f2 * 2.0) * dt) * 0.06 * math.exp(-dt / 0.014)
            ) * att2 * dec2

        # Soft stereo placement (n1 slightly left, n2 slightly right)
        left.append(n1 * 0.80 + n2 * 0.58)
        right.append(n1 * 0.62 + n2 * 0.78)

    left = _biquad_lowpass(left, 4200.0, q=0.7)
    right = _biquad_lowpass(right, 4200.0, q=0.7)
    return _remove_dc_and_window(left, right, fade_in_ms=3.0, fade_out_ms=32.0, target_peak=0.60)


_SYNTHS = {
    "click": _synth_click,
    "pop": _synth_pop,
    "whoosh": _synth_whoosh,
    "chime": _synth_chime,
}


def _write_stereo_wav(path: Path, left: list[float], right: list[float]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    interleaved: list[int] = []
    for l_val, r_val in zip(left, right):
        il = max(-32767, min(32767, int(round(l_val * 32767.0))))
        ir = max(-32767, min(32767, int(round(r_val * 32767.0))))
        interleaved.append(il)
        interleaved.append(ir)
    raw = struct.pack(f"<{len(interleaved)}h", *interleaved)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(raw)


def generate_sound(name: str, out_path: Path) -> Path:
    """Synthesize a single named SFX WAV file at 48kHz stereo."""
    key = name.strip().lower()
    if key not in _SYNTHS:
        raise ValueError(f"Unknown SFX sound {name!r}. Choose from: {', '.join(SOUND_NAMES)}")
    left, right = _SYNTHS[key]()
    _write_stereo_wav(out_path, left, right)
    return out_path


def ensure_sfx_pack(out_dir: Path | str, sounds: Iterable[str] | None = None) -> dict[str, Path]:
    """Ensure procedural SFX WAV files exist in out_dir and return {sound_name: Path}."""
    target_dir = Path(out_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    requested = list(SOUND_NAMES) if sounds is None else [s.strip().lower() for s in sounds if s.strip()]
    result: dict[str, Path] = {}
    for name in requested:
        if name not in _SYNTHS:
            raise ValueError(f"Unknown SFX sound {name!r}. Choose from: {', '.join(SOUND_NAMES)}")
        wav_path = target_dir / f"{name}.wav"
        if not wav_path.is_file() or wav_path.stat().st_size <= 44:
            generate_sound(name, wav_path)
        result[name] = wav_path
    return result


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True, help="Output directory for generated SFX WAVs")
    p.add_argument(
        "--sounds",
        default=",".join(SOUND_NAMES),
        help=f"Comma-separated sounds to generate (default: {','.join(SOUND_NAMES)})",
    )
    args = p.parse_args()

    selected = [s.strip().lower() for s in args.sounds.split(",") if s.strip()]
    if not selected:
        raise SystemExit("No sounds specified.")
    args.out.mkdir(parents=True, exist_ok=True)
    for name in selected:
        out_path = args.out / f"{name}.wav"
        generate_sound(name, out_path)
        with wave.open(str(out_path), "rb") as wf:
            ms = wf.getnframes() * 1000.0 / wf.getframerate()
        print(f"Generated {out_path} ({ms:.0f}ms, 48kHz stereo)")


if __name__ == "__main__":
    main()
