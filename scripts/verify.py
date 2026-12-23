"""Delivery gate verification for Blissprint Reel vertical MP4 exports."""
import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
import struct
import subprocess
import tempfile
import wave


def check_sync(mp4: Path, mix: Path):
    with tempfile.TemporaryDirectory() as tmp:
        a_wav, b_wav = Path(tmp) / "mix.wav", Path(tmp) / "final.wav"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(mix), "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(a_wav)], check=True)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(mp4), "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(b_wav)], check=True)
        with wave.open(str(a_wav), "rb") as wa, wave.open(str(b_wav), "rb") as wb:
            a = struct.unpack(f"<{wa.getnframes()}h", wa.readframes(wa.getnframes()))
            b = struct.unpack(f"<{wb.getnframes()}h", wb.readframes(wb.getnframes()))
        dur = min(len(a), len(b)) / 48000.0
        for label, sec in [("early", min(2.0, dur * 0.15)), ("mid", dur * 0.45), ("late", max(1.0, dur - 5.5))]:
            i0 = int(sec * 48000)
            if i0 + 26400 >= min(len(a), len(b)):
                continue
            best_lag, best_c = 0, -1e30
            for lag in range(-2400, 2401, 24):
                if i0 + lag < 0:
                    continue
                c = sum(a[i0 + k] * b[i0 + k + lag] for k in range(0, 24000, 8))
                if c > best_c:
                    best_c, best_lag = c, lag
            print(f"  Sync ({label} @ {sec:.1f}s): {best_lag} samples ({best_lag/48.0:+.2f} ms)")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("video", type=Path)
    p.add_argument("--cap", type=float, default=30.0)
    p.add_argument("--frames", type=int, help="Expected frame count from cut list")
    p.add_argument("--mix", type=Path, help="Optional mix.wav for 0ms sync verification")
    args = p.parse_args()

    path = args.video.resolve()
    if not path.is_file() or not math.isfinite(args.cap) or args.cap <= 0:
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
        "duration cap": 0 < seconds <= args.cap and 0 < frames <= args.cap * 30,
        "cut list frames": args.frames is None or frames == args.frames,
        "stream start": abs(float(v["start_time"]) - float(a["start_time"])) <= 1 / 30,
        "stream lengths": all(abs(t - frames / 30) <= 1 / 30 for t in (seconds, float(v["duration"]), float(a["duration"]))),
    }
    failed = [k for k, ok in checks.items() if not ok]
    if failed:
        raise SystemExit("FAILED checks: " + ", ".join(failed))

    subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(path), "-map", "0:v:0", "-map", "0:a:0", "-f", "null", "-"], check=True)
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", "loudnorm=I=-18:TP=-2:LRA=7:print_format=json", "-f", "null", "-"], capture_output=True, text=True, check=True)
    st = json.loads(r.stderr[r.stderr.rfind("{"):r.stderr.rfind("}") + 1])

    print(f"PASS: {path.name} ({seconds:g}s, {frames} frames, 1080x1920 @ 30fps, decode OK)")
    print(f"  Audio loudness: {st['input_i']} LUFS | True Peak: {st['input_tp']} dBTP")
    if args.mix and args.mix.is_file():
        check_sync(path, args.mix)


if __name__ == "__main__":
    main()
