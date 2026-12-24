#!/usr/bin/env python3
"""Prepare images, spotlight-zoom proof coordinates, and B-roll clips for Blissprint Reel."""
import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys


def ffprobe_json(path: Path, extra_args: list[str]) -> dict:
    cmd = ["ffprobe", "-v", "error", *extra_args, "-of", "json", str(path)]
    try:
        out = subprocess.check_output(cmd, stderr=subprocess.PIPE, text=True)
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f"ffprobe failed for {path}: {exc.stderr.strip()}")
    return json.loads(out)


def probe_video_stream(path: Path, count_frames: bool = False) -> tuple[dict, dict]:
    extra = ["-select_streams", "v:0", "-show_streams", "-show_format"]
    if count_frames:
        extra.insert(0, "-count_frames")
    info = ffprobe_json(path, extra)
    streams = info.get("streams") or []
    if not streams:
        raise SystemExit(f"No video/image stream found in {path}")
    return streams[0], info.get("format") or {}


def cmd_image(args: argparse.Namespace) -> None:
    src: Path = args.src.resolve()
    dst: Path = args.out.resolve()
    if not src.is_file():
        raise SystemExit(f"Source image not found: {src}")
    if args.max_mb <= 0:
        raise SystemExit("--max-mb must be positive.")
    if not (1 <= args.quality <= 31):
        raise SystemExit("--quality must be between 1 and 31 (lower is higher quality).")

    stream, _ = probe_video_stream(src)
    width = int(stream["width"])
    height = int(stream["height"])
    src_bytes = src.stat().st_size
    max_bytes = int(args.max_mb * 1024 * 1024)

    dst_is_jpg = dst.suffix.lower() in {".jpg", ".jpeg"}
    src_is_jpg = src.suffix.lower() in {".jpg", ".jpeg"}
    needs_convert = (src_bytes > max_bytes) or (dst_is_jpg and not src_is_jpg)

    if needs_convert:
        out_path = dst if dst_is_jpg else dst.with_suffix(".jpg")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        q = args.quality
        while True:
            subprocess.run(
                [
                    "ffmpeg", "-y", "-v", "error",
                    "-i", str(src),
                    "-frames:v", "1",
                    "-c:v", "mjpeg",
                    "-q:v", str(q),
                    str(out_path),
                ],
                check=True,
            )
            final_bytes = out_path.stat().st_size
            if final_bytes <= max_bytes or q >= 12:
                break
            q = min(12, q + 2)
        converted = True
    else:
        out_path = dst
        out_path.parent.mkdir(parents=True, exist_ok=True)
        if src != out_path:
            shutil.copyfile(src, out_path)
        final_bytes = out_path.stat().st_size
        converted = False

    summary = {
        "path": str(out_path),
        "width": width,
        "height": height,
        "bytes": final_bytes,
        "converted": converted,
    }
    print(json.dumps(summary, indent=2))


def clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, val))


def compute_safe_origin(
    start_pct: float, size_pct: float, scale: float, margin_pct: float = 4.0
) -> tuple[float, bool]:
    """Compute outer-corner-biased transform-origin (%) that keeps the box unclipped."""
    center = start_pct + size_pct / 2.0
    end_pct = start_pct + size_pct
    if scale <= 1.0:
        return round(clamp(center, 0.0, 100.0), 2), False

    # Slight bias past box center toward the nearer outer edge so the zoomed
    # highlight sits comfortably inside the frame while dimming surroundings.
    bias = (center - 50.0) * 0.16
    ideal = clamp(center + bias, 0.0, 100.0)

    # For point p scaled by S around origin o: p' = S*p - (S - 1)*o.
    # Keep start' >= margin and end' <= 100 - margin, and keep o in [0, 100]
    # so the screenshot never pulls away from container edges.
    denom = scale - 1.0
    clipped = False
    eff_margin = margin_pct
    if size_pct * scale > 100.0 - 2.0 * margin_pct:
        eff_margin = max(0.0, (100.0 - size_pct * scale) / 2.0)

    lo = (scale * end_pct - (100.0 - eff_margin)) / denom
    hi = (scale * start_pct - eff_margin) / denom

    lo_clamped = clamp(lo, 0.0, 100.0)
    hi_clamped = clamp(hi, 0.0, 100.0)

    if lo > hi or lo_clamped > hi_clamped:
        # Box is larger than viewport at this scale; center it as cleanly as possible.
        clipped = True
        centered = (scale * center - 50.0) / denom
        return round(clamp(centered, 0.0, 100.0), 2), clipped

    origin = clamp(ideal, lo_clamped, hi_clamped)
    return round(origin, 2), clipped


def cmd_spotlight(args: argparse.Namespace) -> None:
    img_path: Path = args.img_path.resolve()
    if not img_path.is_file():
        raise SystemExit(f"Image not found: {img_path}")
    if args.card_width <= 0:
        raise SystemExit("--card-width must be positive.")
    if args.scale < 1.0:
        raise SystemExit("--scale must be >= 1.0.")

    parts = [p.strip() for p in args.box.split(",")]
    if len(parts) != 4:
        raise SystemExit("--box must have 4 comma-separated numbers: x,y,w,h")
    try:
        bx, by, bw, bh = (float(p) for p in parts)
    except ValueError:
        raise SystemExit("--box values must be numeric: x,y,w,h")
    if bw <= 0 or bh <= 0 or bx < 0 or by < 0:
        raise SystemExit("--box requires x>=0, y>=0, w>0, h>0.")

    stream, _ = probe_video_stream(img_path)
    img_w = int(stream["width"])
    img_h = int(stream["height"])

    if args.unit == "px":
        if bx >= img_w or by >= img_h:
            raise SystemExit(f"--box origin ({bx},{by}) outside image {img_w}x{img_h}.")
        bw = min(bw, img_w - bx)
        bh = min(bh, img_h - by)
        left_pct = (bx / img_w) * 100.0
        top_pct = (by / img_h) * 100.0
        width_pct = (bw / img_w) * 100.0
        height_pct = (bh / img_h) * 100.0
    else:
        if bx >= 100.0 or by >= 100.0:
            raise SystemExit(f"--box pct origin ({bx},{by}) must be < 100.")
        bw = min(bw, 100.0 - bx)
        bh = min(bh, 100.0 - by)
        left_pct, top_pct, width_pct, height_pct = bx, by, bw, bh

    card_w = int(args.card_width)
    card_h = round(card_w * img_h / img_w)

    cx = round(left_pct + width_pct / 2.0, 2)
    cy = round(top_pct + height_pct / 2.0, 2)
    rx = round(clamp(width_pct * 1.45, 10.0, 42.0), 2)
    ry = round(clamp(height_pct * 1.65, 8.0, 36.0), 2)

    ox, clip_x = compute_safe_origin(left_pct, width_pct, args.scale)
    oy, clip_y = compute_safe_origin(top_pct, height_pct, args.scale)

    vignette_bg = (
        f"radial-gradient(ellipse {rx}% {ry}% at {cx}% {cy}%, "
        "rgba(10, 12, 18, 0) 0%, rgba(10, 12, 18, 0.10) 45%, rgba(10, 12, 18, 0.82) 100%)"
    )

    css_snippet = (
        f".s2-zoom {{ width: {card_w}px; height: {card_h}px; transform-origin: {ox}% {oy}%; }}\n"
        f".s2-zoom img {{ width: {card_w}px; height: {card_h}px; display: block; }}\n"
        f".s2-focus-ring {{ left: {left_pct:.2f}%; top: {top_pct:.2f}%; "
        f"width: {width_pct:.2f}%; height: {height_pct:.2f}%; }}\n"
        f".s2-dim {{ background: {vignette_bg}; }}"
    )

    result: dict = {
        "image": str(img_path),
        "native_width": img_w,
        "native_height": img_h,
        "card_width": card_w,
        "width": card_w,
        "height": card_h,
        "scale": args.scale,
        "container": {"width": card_w, "height": card_h},
        "focus_ring": {
            "left": round(left_pct, 2),
            "top": round(top_pct, 2),
            "width": round(width_pct, 2),
            "height": round(height_pct, 2),
        },
        "vignette": {
            "cx": cx,
            "cy": cy,
            "rx": rx,
            "ry": ry,
            "background": vignette_bg,
        },
        "transform_origin": f"{ox}% {oy}%",
        "transform_origin_pct": {"x": ox, "y": oy},
        "css_snippet": css_snippet,
    }
    if clip_x or clip_y:
        result["warning"] = (
            f"Proof box exceeds viewport at scale={args.scale}; consider reducing --scale."
        )
    print(json.dumps(result, indent=2))


def cmd_broll(args: argparse.Namespace) -> None:
    src: Path = args.src.resolve()
    dst: Path = args.out.resolve()
    if not src.is_file():
        raise SystemExit(f"Source video not found: {src}")
    if args.start < 0:
        raise SystemExit("--start must be >= 0.")
    if args.speed <= 0:
        raise SystemExit("--speed must be > 0.")
    if args.duration is not None and args.duration <= 0:
        raise SystemExit("--duration must be > 0.")
    if args.width <= 0 or args.height <= 0:
        raise SystemExit("--width and --height must be positive.")

    # Ensure even dimensions for yuv420p H.264 output
    w = args.width - (args.width % 2)
    h = args.height - (args.height % 2)
    if w <= 0 or h <= 0:
        raise SystemExit("Output dimensions must be >= 2.")

    dst.parent.mkdir(parents=True, exist_ok=True)

    filters: list[str] = []
    if not math.isclose(args.speed, 1.0, rel_tol=1e-6):
        filters.append(f"setpts=PTS/{args.speed:.6f}")

    if args.fit == "contain":
        filters.append(
            f"scale={w}:{h}:force_original_aspect_ratio=decrease:flags=lanczos,"
            f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=#111318,setsar=1"
        )
    else:
        filters.append(
            f"scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={w}:{h},setsar=1"
        )

    cmd = ["ffmpeg", "-y", "-v", "error"]
    if args.start > 0:
        cmd += ["-ss", f"{args.start:.6f}"]
    cmd += ["-i", str(src), "-vf", ",".join(filters)]

    if args.duration is not None:
        target_frames = max(1, int(round(args.duration * 30.0)))
        cmd += ["-frames:v", str(target_frames)]

    cmd += [
        "-r", "30",
        "-c:v", "libx264",
        "-crf", "16",
        "-g", "30",
        "-keyint_min", "30",
        "-pix_fmt", "yuv420p",
        "-an",
        "-movflags", "+faststart",
        str(dst),
    ]
    subprocess.run(cmd, check=True)

    stream, fmt = probe_video_stream(dst, count_frames=True)
    frames = int(stream.get("nb_read_frames") or stream.get("nb_frames") or 0)
    fps = float(Fraction(stream["avg_frame_rate"]))
    dur_s = float(fmt.get("duration") or (frames / 30.0))

    summary = {
        "path": str(dst),
        "frames": frames,
        "duration_s": round(dur_s, 4),
        "fps": round(fps, 4),
        "width": int(stream["width"]),
        "height": int(stream["height"]),
    }
    print(json.dumps(summary, indent=2))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)

    p_img = sub.add_parser("image", help="Probe & optimize large screenshots to <2MB JPEG")
    p_img.add_argument("src", type=Path, help="Input image file (PNG/JPG/WEBP)")
    p_img.add_argument("--out", type=Path, required=True, help="Output image path")
    p_img.add_argument("--max-mb", type=float, default=2.0, help="Size threshold in MB (default 2.0)")
    p_img.add_argument("--quality", type=int, default=2, help="FFmpeg JPEG -q:v quality 1..31 (default 2)")
    p_img.set_defaults(func=cmd_image)

    p_spot = sub.add_parser("spotlight", help="Compute exact aspect-ratio spotlight-zoom CSS/JSON math")
    p_spot.add_argument("img_path", type=Path, help="Proof screenshot path")
    p_spot.add_argument("--box", required=True, help="Target region as x,y,w,h")
    p_spot.add_argument("--unit", choices=["px", "pct"], default="px", help="Box coordinate units (default px)")
    p_spot.add_argument("--card-width", type=int, default=952, help="Container width in px (default 952)")
    p_spot.add_argument("--scale", type=float, default=2.2, help="Spotlight zoom scale factor (default 2.2)")
    p_spot.set_defaults(func=cmd_spotlight)

    p_br = sub.add_parser("broll", help="Normalize screen-recording / B-roll to muted 30fps CFR H.264")
    p_br.add_argument("src", type=Path, help="Input screen-recording or B-roll video")
    p_br.add_argument("--out", type=Path, required=True, help="Output MP4 path")
    p_br.add_argument("--start", type=float, default=0.0, help="Trim start in seconds (default 0)")
    p_br.add_argument("--duration", type=float, help="Target output duration in seconds")
    p_br.add_argument("--speed", type=float, default=1.0, help="Visual-only playback speed multiplier (default 1.0)")
    p_br.add_argument("--width", type=int, default=952, help="Target width in px (default 952)")
    p_br.add_argument("--height", type=int, default=590, help="Target height in px (default 590)")
    p_br.add_argument("--fit", choices=["contain", "cover"], default="contain", help="Fit mode (default contain)")
    p_br.set_defaults(func=cmd_broll)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
