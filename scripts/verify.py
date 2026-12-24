#!/usr/bin/env python3
"""Delivery gate verification for Blissprint Reel vertical MP4 exports."""
import argparse
from collections import Counter
from fractions import Fraction
import json
import math
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
from typing import Optional
import wave

PRESET_CAPS = {"tight": 30.0, "deep": 60.0}

# Minimal 5x7 uppercase/digits bitmap font for zero-dependency contact-sheet stamps
FONT_5X7: dict[str, tuple[str, ...]] = {
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    "3": ("11110", "00001", "00001", "01110", "00001", "00001", "11110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    "6": ("01110", "10000", "11110", "10001", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00010", "11100"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    ":": ("00000", "01100", "01100", "00000", "01100", "01100", "00000"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    "-": ("00000", "00000", "00000", "11111", "00000", "00000", "00000"),
    "|": ("00100", "00100", "00100", "00100", "00100", "00100", "00100"),
}


def stamp_label_rgb24(
    buf: bytearray, img_w: int, img_h: int, x0: int, y0: int, text: str, scale: int = 2
) -> None:
    text = text.upper()
    pad_x, pad_y = 6, 4
    char_w = 6 * scale
    char_h = 7 * scale
    box_w = len(text) * char_w + pad_x * 2
    box_h = char_h + pad_y * 2

    # Dark translucent badge backing
    for y in range(max(0, y0), min(img_h, y0 + box_h)):
        row_off = y * img_w * 3
        for x in range(max(0, x0), min(img_w, x0 + box_w)):
            i = row_off + x * 3
            buf[i] = (buf[i] * 3 + 13 * 7) // 10
            buf[i + 1] = (buf[i + 1] * 3 + 14 * 7) // 10
            buf[i + 2] = (buf[i + 2] * 3 + 18 * 7) // 10

    # Crisp white bitmap glyphs
    cx = x0 + pad_x
    cy = y0 + pad_y
    for ch in text:
        glyph = FONT_5X7.get(ch, FONT_5X7[" "])
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit != "1":
                    continue
                for sy in range(scale):
                    py = cy + gy * scale + sy
                    if not (0 <= py < img_h):
                        continue
                    row_off = py * img_w * 3
                    for sx in range(scale):
                        px = cx + gx * scale + sx
                        if 0 <= px < img_w:
                            i = row_off + px * 3
                            buf[i] = 255
                            buf[i + 1] = 255
                            buf[i + 2] = 255
        cx += char_w


def check_sync(mp4: Path, mix: Path, max_sync_ms: float) -> list[str]:
    failures: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        a_wav, b_wav = Path(tmp) / "mix.wav", Path(tmp) / "final.wav"
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", str(mix), "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(a_wav)],
            check=True,
        )
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", str(mp4), "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(b_wav)],
            check=True,
        )
        with wave.open(str(a_wav), "rb") as wa, wave.open(str(b_wav), "rb") as wb:
            a = struct.unpack(f"<{wa.getnframes()}h", wa.readframes(wa.getnframes()))
            b = struct.unpack(f"<{wb.getnframes()}h", wb.readframes(wb.getnframes()))

        n_min = min(len(a), len(b))
        dur = n_min / 48000.0
        win_len = min(24000, max(4800, n_min // 6))
        max_lag = min(2400, max(480, n_min // 10))
        candidates = [
            ("early", min(2.0, dur * 0.15)),
            ("mid", dur * 0.45),
            ("late", max(0.5, min(dur - 5.5, dur * 0.72)) if dur > 6.5 else max(0.3, dur * 0.72)),
        ]

        checked = 0
        for label, sec in candidates:
            i0 = int(sec * 48000)
            if i0 + win_len + max_lag >= n_min:
                i0 = max(max_lag, n_min - win_len - max_lag - 1)
            if i0 < max_lag or i0 + win_len + max_lag >= n_min:
                continue

            # Skip near-silent windows (e.g., silent end card without music)
            energy_a = sum(a[i0 + k] * a[i0 + k] for k in range(0, win_len, 8)) / max(1, win_len // 8)
            rms_db = 20.0 * math.log10(math.sqrt(energy_a) / 32768.0 + 1e-12)
            if rms_db < -62.0:
                print(f"  Sync ({label} @ {sec:.1f}s): silent window ({rms_db:.1f} dBFS), skipped")
                continue

            checked += 1
            best_lag, best_c = 0, -1e30
            # Evaluate lag=0 first, then outward, breaking ties toward smaller |lag|
            lags = [0]
            for d in range(24, max_lag + 1, 24):
                lags.append(d)
                lags.append(-d)
            for lag in lags:
                if i0 + lag < 0 or i0 + lag + win_len >= n_min:
                    continue
                c = sum(a[i0 + k] * b[i0 + k + lag] for k in range(0, win_len, 8))
                if c > best_c:
                    best_c, best_lag = c, lag

            lag_ms = best_lag / 48.0
            print(f"  Sync ({label} @ {sec:.1f}s): {best_lag} samples ({lag_ms:+.2f} ms)")
            if abs(lag_ms) > max_sync_ms:
                failures.append(f"sync drift ({label}): {lag_ms:+.2f} ms > {max_sync_ms:.1f} ms")

        if checked == 0:
            print("  Sync: audio too short or silent to correlate.")
    return failures


def generate_visual_qa(mp4: Path, frames: int, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    first_png = out_dir / "frame_first.png"
    last_png = out_dir / "frame_last.png"
    review_jpg = out_dir / "review.jpg"

    # First frame
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(mp4), "-frames:v", "1", str(first_png)],
        check=True,
    )

    # Last frame (exact frame index frames - 1)
    last_idx = max(0, frames - 1)
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(mp4),
            "-vf", f"select=eq(n\\,{last_idx})",
            "-fps_mode", "vfr",
            "-frames:v", "1",
            str(last_png),
        ],
        check=True,
    )

    # 4x3 12-tile evenly-spaced contact sheet with frame/time stamps
    tile_w, tile_h = 270, 480
    pad, margin = 6, 6
    cols, rows = 4, 3
    sheet_w = cols * tile_w + (cols - 1) * pad + 2 * margin
    sheet_h = rows * tile_h + (rows - 1) * pad + 2 * margin

    if frames >= 12:
        indices = [round(i * (frames - 1) / 11.0) for i in range(12)]
        select_expr = "+".join(f"eq(n,{idx})" for idx in indices)
        vf = (
            f"select='{select_expr}',"
            f"scale={tile_w}:{tile_h}:flags=lanczos,"
            f"tile={cols}x{rows}:padding={pad}:margin={margin}:color=#111318"
        )
    else:
        indices = [min(frames - 1, i) for i in range(12)]
        vf = (
            f"scale={tile_w}:{tile_h}:flags=lanczos,"
            f"tile={cols}x{rows}:padding={pad}:margin={margin}:color=#111318"
        )

    raw_proc = subprocess.run(
        [
            "ffmpeg", "-v", "error",
            "-i", str(mp4),
            "-vf", vf,
            "-fps_mode", "vfr",
            "-frames:v", "1",
            "-f", "rawvideo",
            "-pix_fmt", "rgb24",
            "-",
        ],
        capture_output=True,
        check=True,
    )

    expected_bytes = sheet_w * sheet_h * 3
    if len(raw_proc.stdout) == expected_bytes:
        buf = bytearray(raw_proc.stdout)
        for tile_i, frame_idx in enumerate(indices):
            r = tile_i // cols
            c = tile_i % cols
            tx = margin + c * (tile_w + pad) + 8
            ty = margin + r * (tile_h + pad) + 8
            label = f"F{frame_idx:04d} {frame_idx / 30.0:.2f}S"
            stamp_label_rgb24(buf, sheet_w, sheet_h, tx, ty, label, scale=2)

        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-f", "rawvideo",
                "-pix_fmt", "rgb24",
                "-s", f"{sheet_w}x{sheet_h}",
                "-i", "-",
                "-frames:v", "1",
                "-q:v", "2",
                str(review_jpg),
            ],
            input=bytes(buf),
            check=True,
        )
    else:
        # Fallback if frame count was too small for raw size match
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-i", str(mp4),
                "-vf", vf,
                "-fps_mode", "vfr",
                "-frames:v", "1",
                "-q:v", "2",
                str(review_jpg),
            ],
            check=True,
        )

    print(f"  Visual QA saved: {review_jpg.name}, {first_png.name}, {last_png.name} -> {out_dir}")


def extract_normalized_words(data: object) -> list[str]:
    tokens: list[str] = []
    if isinstance(data, dict) and isinstance(data.get("transcription"), list):
        for seg in data["transcription"]:
            if isinstance(seg, dict):
                txt = str(seg.get("text", "")).strip()
                if txt and not re.match(r"^\[.*\]$", txt):
                    tokens.append(txt)
    elif isinstance(data, dict) and isinstance(data.get("words"), list):
        for item in data["words"]:
            if isinstance(item, dict):
                tokens.append(str(item.get("word", item.get("text", ""))))
    elif isinstance(data, list):
        for item in data:
            if isinstance(item, dict):
                tokens.append(str(item.get("word", item.get("text", ""))))
            elif isinstance(item, str):
                tokens.append(item)

    joined = " ".join(tokens)
    return re.findall(r"[a-z0-9']+", joined.lower())


def run_whisper_audit(
    mp4: Path, out_dir: Path, model: Path, expected_words: Optional[Path]
) -> None:
    if not shutil.which("whisper-cli") or not model.is_file():
        print("  Whisper audit: skipped (whisper-cli or model not available)")
        return

    out_dir.mkdir(parents=True, exist_ok=True)
    transcript_prefix = out_dir / "verify_transcript"
    transcript_json = out_dir / "verify_transcript.json"

    with tempfile.TemporaryDirectory() as tmp:
        wav16 = Path(tmp) / "verify_16k.wav"
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-i", str(mp4),
                "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le",
                str(wav16),
            ],
            check=True,
        )
        subprocess.run(
            [
                "whisper-cli", "-ng",
                "-m", str(model),
                "-l", "en",
                "-f", str(wav16),
                "-ojf",
                "-of", str(transcript_prefix),
                "-sow", "-ml", "1", "-np",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    if not transcript_json.is_file():
        print("  Whisper audit: verify_transcript.json was not produced.")
        return

    actual_data = json.loads(transcript_json.read_text(encoding="utf-8"))
    actual_words = extract_normalized_words(actual_data)
    preview = " ".join(actual_words)
    if len(preview) > 160:
        preview = preview[:157] + "..."
    print(f"  Whisper transcript ({len(actual_words)} words): {preview or '(none)'}")
    print(f"  Transcript JSON: {transcript_json}")

    if expected_words and expected_words.is_file():
        exp_data = json.loads(expected_words.read_text(encoding="utf-8"))
        exp_list = extract_normalized_words(exp_data)
        if exp_list:
            c_exp = Counter(exp_list)
            c_act = Counter(actual_words)
            overlap = sum((c_exp & c_act).values())
            recall = (overlap / len(exp_list)) * 100.0
            missing = list((c_exp - c_act).elements())
            extra = list((c_act - c_exp).elements())
            print(
                f"  Expected-word coverage: {recall:.1f}% ({overlap}/{len(exp_list)} words matched)"
            )
            if missing:
                print(f"    Missing: {', '.join(missing[:12])}")
            if extra:
                print(f"    Extra:   {', '.join(extra[:12])}")


def parse_loudness_val(val: str) -> float:
    try:
        return float(val)
    except (TypeError, ValueError):
        return float("-inf")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("video", type=Path)
    p.add_argument("--preset", choices=["tight", "deep"], default="tight", help="Duration cap preset (tight=30s, deep=60s)")
    p.add_argument("--cap", type=float, default=None, help="Explicit duration cap in seconds (overrides --preset)")
    p.add_argument("--frames", type=int, help="Expected frame count from cut list")
    p.add_argument("--mix", type=Path, help="Optional mix.wav for 0ms sync verification")
    p.add_argument("--out-dir", type=Path, help="Directory for QA artifacts (default: <stem>_verify/)")
    p.add_argument("--expected-words", type=Path, help="Optional voice_words.json for transcript overlap check")
    p.add_argument("--no-sheet", action="store_true", help="Skip generating review.jpg and first/last PNG frames")
    p.add_argument("--no-whisper", action="store_true", help="Skip Whisper re-transcription audit")
    p.add_argument("--max-tp", type=float, default=-2.0, help="Maximum allowed True Peak in dBTP (default -2.0)")
    p.add_argument("--max-lufs", type=float, default=-15.5, help="Maximum allowed Integrated Loudness in LUFS (default -15.5)")
    p.add_argument("--max-sync-ms", type=float, default=17.0, help="Maximum allowed audio sync drift in ms (default 17.0)")
    p.add_argument(
        "--model",
        type=Path,
        default=Path(os.getenv(
            "WHISPER_MODEL", str(Path.home() / ".cache/hyperframes/whisper/models/ggml-medium.en.bin")
        )),
        help="Path to Whisper GGML model",
    )
    args = p.parse_args()

    cap = args.cap if args.cap is not None else PRESET_CAPS[args.preset]
    path = args.video.resolve()
    if not path.is_file() or not math.isfinite(cap) or cap <= 0:
        raise SystemExit("Expected an existing MP4 and positive duration cap.")

    probe = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-count_frames", "-show_streams", "-show_format", "-of", "json", str(path)
    ]))
    video = [s for s in probe["streams"] if s["codec_type"] == "video"]
    audio = [s for s in probe["streams"] if s["codec_type"] == "audio"]
    if len(video) != 1 or len(audio) != 1:
        raise SystemExit("Expected 1 video stream and 1 audio stream.")

    v, a = video[0], audio[0]
    frames = int(v["nb_read_frames"])
    seconds = float(probe["format"]["duration"])
    checks = {
        "MP4 H.264+AAC": "mp4" in probe["format"]["format_name"] and (v["codec_name"], a["codec_name"]) == ("h264", "aac"),
        "1080x1920": (v["width"], v["height"]) == (1080, 1920),
        "30 fps": Fraction(v["avg_frame_rate"]) == 30,
        "duration cap": 0 < seconds <= cap and 0 < frames <= cap * 30,
        "cut list frames": args.frames is None or frames == args.frames,
        "stream start": abs(float(v["start_time"]) - float(a["start_time"])) <= 1 / 30,
        "stream lengths": all(abs(t - frames / 30) <= 1 / 30 for t in (seconds, float(v["duration"]), float(a["duration"]))),
    }
    failed = [k for k, ok in checks.items() if not ok]
    if failed:
        raise SystemExit("FAILED checks: " + ", ".join(failed))

    subprocess.run(
        ["ffmpeg", "-v", "error", "-xerror", "-i", str(path), "-map", "0:v:0", "-map", "0:a:0", "-f", "null", "-"],
        check=True,
    )
    r = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(path), "-af", "loudnorm=I=-18:TP=-2:LRA=7:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    )
    st = json.loads(r.stderr[r.stderr.rfind("{"):r.stderr.rfind("}") + 1])

    input_i = parse_loudness_val(st.get("input_i", "-inf"))
    input_tp = parse_loudness_val(st.get("input_tp", "-inf"))

    gate_failures: list[str] = []
    if math.isfinite(input_tp) and input_tp > args.max_tp:
        gate_failures.append(f"hot audio true peak ({input_tp:.2f} dBTP > {args.max_tp:.2f} dBTP)")
    if math.isfinite(input_i) and input_i > args.max_lufs:
        gate_failures.append(f"hot audio loudness ({input_i:.2f} LUFS > {args.max_lufs:.2f} LUFS)")

    print(f"Video checks: {path.name} ({seconds:g}s, {frames} frames, 1080x1920 @ 30fps, cap={cap:g}s, decode OK)")
    print(f"  Audio loudness: {st['input_i']} LUFS (max {args.max_lufs:g}) | True Peak: {st['input_tp']} dBTP (max {args.max_tp:g})")

    if args.mix and args.mix.is_file():
        gate_failures.extend(check_sync(path, args.mix, args.max_sync_ms))

    out_dir = (args.out_dir or (path.parent / f"{path.stem}_verify")).resolve()
    if not args.no_sheet:
        generate_visual_qa(path, frames, out_dir)
    if not args.no_whisper:
        run_whisper_audit(path, out_dir, args.model, args.expected_words)

    if gate_failures:
        raise SystemExit("FAILED delivery gate: " + "; ".join(gate_failures))

    print(f"PASS: {path.name} ({seconds:g}s, {frames} frames, 1080x1920 @ 30fps, decode OK)")


if __name__ == "__main__":
    main()
