"""Safe versioned lossless audio-only remux revision for Blissprint Reel."""
from __future__ import annotations

import argparse
from fractions import Fraction
import json
from pathlib import Path
import shutil
import subprocess


def probe_media(path: Path) -> dict:
    raw = subprocess.check_output([
        "ffprobe", "-v", "error", "-count_frames",
        "-show_streams", "-show_format", "-of", "json", str(path),
    ])
    return json.loads(raw)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--prev-video", type=Path, required=True, help="Approved prior MP4 (video stream copied losslessly)")
    p.add_argument("--mix", type=Path, required=True, help="New 48kHz stereo mix.wav")
    p.add_argument("--out", type=Path, required=True, help="New versioned output MP4 path (never overwritten)")
    p.add_argument("--prev-project", type=Path, help="Optional prior HyperFrames project folder to copy")
    p.add_argument("--new-project", type=Path, help="Optional new versioned HyperFrames project folder (never overwritten)")
    args = p.parse_args()

    if not args.prev_video.is_file():
        raise SystemExit(f"Prior video not found: {args.prev_video}")
    if not args.mix.is_file():
        raise SystemExit(f"Audio mix not found: {args.mix}")
    if args.out.exists() or args.out.is_symlink():
        raise SystemExit(f"Refusing to overwrite existing output: {args.out}. Choose a new version filename.")

    if bool(args.prev_project) != bool(args.new_project):
        raise SystemExit("Pass both --prev-project and --new-project together, or omit both.")
    if args.prev_project and args.new_project:
        if not args.prev_project.is_dir():
            raise SystemExit(f"Prior project directory not found: {args.prev_project}")
        if args.new_project.exists() or args.new_project.is_symlink():
            raise SystemExit(f"Refusing to overwrite existing project folder: {args.new_project}")

    v_probe = probe_media(args.prev_video)
    a_probe = probe_media(args.mix)

    v_streams = [s for s in v_probe.get("streams", []) if s.get("codec_type") == "video"]
    a_streams = [s for s in a_probe.get("streams", []) if s.get("codec_type") == "audio"]
    if len(v_streams) != 1:
        raise SystemExit(f"Expected 1 video stream in {args.prev_video}, found {len(v_streams)}")
    if len(a_streams) < 1:
        raise SystemExit(f"Expected an audio stream in {args.mix}")

    v0 = v_streams[0]
    a0 = a_streams[0]
    fps_frac = Fraction(v0.get("avg_frame_rate", "30/1"))
    fps = float(fps_frac) if fps_frac > 0 else 30.0
    v_frames = int(v0.get("nb_read_frames") or v0.get("nb_frames") or 0)
    v_dur = float(v0.get("duration") or v_probe["format"]["duration"])
    a_dur = float(a0.get("duration") or a_probe["format"]["duration"])

    one_frame_s = (1.0 / fps) + 1e-4
    delta_s = abs(v_dur - a_dur)
    if delta_s > one_frame_s:
        raise SystemExit(
            f"Duration mismatch exceeds 1 frame ({1.0/fps:.4f}s): "
            f"video={v_dur:.4f}s ({v_frames} frames @ {fps:g}fps), "
            f"mix={a_dur:.4f}s (delta={delta_s:.4f}s = {delta_s*fps:.2f} frames)"
        )

    if args.prev_project and args.new_project:
        shutil.copytree(
            args.prev_project,
            args.new_project,
            ignore=shutil.ignore_patterns("render.log", "render-preview.log"),
        )
        shutil.copy2(args.mix, args.new_project / "mix.wav")
        print(f"Copied project {args.prev_project} -> {args.new_project} and updated mix.wav")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-n", "-v", "error",
            "-i", str(args.prev_video),
            "-i", str(args.mix),
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            "-movflags", "+faststart",
            str(args.out),
        ],
        check=True,
    )

    out_probe = probe_media(args.out)
    out_v = [s for s in out_probe.get("streams", []) if s.get("codec_type") == "video"][0]
    out_frames = int(out_v.get("nb_read_frames") or out_v.get("nb_frames") or 0)
    out_dur = float(out_probe["format"]["duration"])
    print(
        f"Remuxed {args.out} ({out_dur:.3f}s, {out_frames} frames, lossless video copy + 192k AAC, "
        f"audio/video delta={delta_s*1000:.2f}ms)"
    )


if __name__ == "__main__":
    main()
