"""Create a fresh, self-contained Blissprint Reel HyperFrames project."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import shutil
import subprocess


def track(path: Path, kind: str) -> dict:
    info = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", kind + ":0",
        "-show_streams", "-of", "json", str(path.resolve())
    ]))
    if not info.get("streams"):
        raise SystemExit(f"Missing {kind} stream: {path}")
    return info["streams"][0]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("project", type=Path, help="Fresh project folder path (e.g. out/hf-demo-v01)")
    p.add_argument("--camera", type=Path, required=True, help="Prepared 1080x1920 30fps camera_cut_1080.mp4")
    p.add_argument("--voice", type=Path, required=True, help="Mastered 48kHz stereo mix.wav")
    p.add_argument("--presenter", type=Path, help="Optional 30fps alpha cutout.mov (omit for --raw-pip)")
    p.add_argument("--raw-pip", action="store_true", help="Use raw camera inside rounded bordered PIP box")
    p.add_argument("--cuts", type=Path, help="Optional cuts.tsv to copy into project")
    p.add_argument("--handle", default="your_handle", help="Universal end-card handle (default: your_handle)")
    p.add_argument("--accent", default="#0D99FF", help="Accent hex color (default: #0D99FF)")
    args = p.parse_args()

    if args.project.exists() or args.project.is_symlink():
        raise SystemExit("Choose a fresh project path; never overwrite a previous version.")

    cam_v = track(args.camera, "v")
    aud = track(args.voice, "a")
    frames = int(cam_v["nb_frames"])
    if Fraction(cam_v["avg_frame_rate"]) != 30:
        raise SystemExit("Expected 30 fps prepared camera clip.")
    if abs(float(aud["duration"]) - frames / 30.0) > 1 / 30.0:
        raise SystemExit("Camera clip and mix.wav durations must match within 1 frame.")

    use_raw = args.raw_pip or args.presenter is None
    if not use_raw:
        pv = track(args.presenter, "v")
        if not pv["pix_fmt"].startswith(("yuva", "rgba", "argb", "gbrap", "bgra")):
            raise SystemExit("--presenter must be an alpha-channel MOV (or pass --raw-pip).")

    root = Path(__file__).resolve().parents[1]
    tpl = root / "templates"
    args.project.mkdir(parents=True)

    for asset in [root / "assets/gsap.min.js", *(root / "assets/fonts").glob("*.woff2")]:
        shutil.copyfile(asset, args.project / asset.name)
    shutil.copyfile(args.camera, args.project / "camera_cut_1080.mp4")
    shutil.copyfile(args.voice, args.project / "mix.wav")
    if not use_raw:
        shutil.copyfile(args.presenter, args.project / "cutout.mov")
    if args.cuts and args.cuts.is_file():
        shutil.copyfile(args.cuts, args.project / "cuts.tsv")

    css = (tpl / "window.css").read_text().replace("#0D99FF", args.accent)
    (args.project / "window.css").write_text(css)
    shutil.copyfile(tpl / "captions.js", args.project / "captions.js")

    html = (
        (tpl / "index.html").read_text()
        .replace("{{duration}}", f"{frames / 30.0:.8f}")
        .replace("{{handle}}", args.handle)
        .replace("{{pip_class}}", "raw-pip" if use_raw else "")
        .replace("{{presenter_src}}", "camera_cut_1080.mp4" if use_raw else "cutout.mov")
    )
    (args.project / "index.html").write_text(html)
    print(f"Created {args.project} ({frames} frames = {frames/30.0:.3f}s, mode={'raw-pip' if use_raw else 'rotoscoped-cutout'}).")


if __name__ == "__main__":
    main()
