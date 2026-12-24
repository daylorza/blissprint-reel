"""Create a fresh, self-contained Blissprint Reel HyperFrames project."""
from __future__ import annotations

import argparse
from fractions import Fraction
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import build_storyboard
import color_tokens

PRESET_CAPS = {"tight": 30.0, "deep": 60.0}
_CAMERA_BLOCK_RE = re.compile(
    r"\s*<!--\s*BLISSPRINT_CAMERA_START\s*-->.*?<!--\s*BLISSPRINT_CAMERA_END\s*-->\s*",
    re.DOTALL,
)


def probe(path: Path, kind: str) -> tuple[dict, dict]:
    info = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", kind + ":0",
        "-show_streams", "-show_format", "-of", "json", str(path.resolve()),
    ]))
    if not info.get("streams"):
        raise SystemExit(f"Missing {kind} stream: {path}")
    return info["streams"][0], info.get("format", {})


def track(path: Path, kind: str) -> dict:
    stream, _ = probe(path, kind)
    return stream


def audio_duration(path: Path) -> float:
    stream, fmt = probe(path, "a")
    for candidate in (stream.get("duration"), fmt.get("duration")):
        if candidate not in (None, "N/A"):
            return float(candidate)
    if stream.get("nb_samples") and stream.get("sample_rate"):
        return float(stream["nb_samples"]) / float(stream["sample_rate"])
    raise SystemExit(f"Could not determine audio duration: {path}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("project", type=Path, help="Fresh project folder path (e.g. out/hf-demo-v01)")
    p.add_argument("--camera", type=Path, help="Prepared 1080x1920 30fps camera_cut_1080.mp4 (optional in --mode faceless)")
    p.add_argument("--voice", type=Path, required=True, help="Mastered 48kHz stereo mix.wav")
    p.add_argument("--presenter", type=Path, help="Optional 30fps alpha cutout.mov (omit for --raw-pip or --mode faceless)")
    p.add_argument("--raw-pip", action="store_true", help="Alias for --mode raw-pip (raw camera inside rounded bordered PIP box)")
    p.add_argument("--mode", choices=("cutout", "raw-pip", "faceless"), default=None, help="Presenter layout mode (default: inferred from flags)")
    p.add_argument("--theme", choices=color_tokens.THEMES, default=None, help="Blueprint theme: light or dark (default: light)")
    p.add_argument("--preset", choices=("tight", "deep"), default=None, help="Duration preset: tight (<=30s) or deep (<=60s)")
    p.add_argument("--storyboard", type=Path, help="Optional v1 storyboard.json to compile directly into the project")
    p.add_argument("--cuts", type=Path, help="Optional cuts.tsv to copy into project")
    p.add_argument("--handle", default=None, help="Universal end-card handle (default: your_handle)")
    p.add_argument("--accent", default=None, help="Accent hex color (default: #0D99FF)")
    args = p.parse_args()

    if args.project.exists() or args.project.is_symlink():
        raise SystemExit("Choose a fresh project path; never overwrite a previous version.")

    sb_data = None
    if args.storyboard:
        if not args.storyboard.is_file():
            raise SystemExit(f"Storyboard not found: {args.storyboard}")
        sb_data = json.loads(args.storyboard.read_text(encoding="utf-8"))

    # Resolve mode cleanly while staying 100% backwards-compatible with --raw-pip
    if args.raw_pip and args.mode and args.mode != "raw-pip":
        raise SystemExit("Cannot combine --raw-pip with --mode " + args.mode)

    if args.raw_pip:
        mode = "raw-pip"
    elif args.mode:
        mode = args.mode
    elif args.presenter is not None:
        mode = "cutout"
    elif args.camera is not None:
        mode = "raw-pip"
    elif sb_data and sb_data.get("mode"):
        mode = str(sb_data["mode"])
    else:
        raise SystemExit("Pass --camera <camera_cut_1080.mp4> (talking-head) or --mode faceless (voiceover-only).")

    theme = args.theme or (sb_data.get("theme") if sb_data else None) or "light"
    preset = args.preset or (sb_data.get("preset") if sb_data else None) or "tight"
    accent = color_tokens.normalize_hex(args.accent or (sb_data.get("accent") if sb_data else None) or color_tokens.DEFAULT_ACCENT)
    handle = args.handle or (sb_data.get("handle") if sb_data else None) or "your_handle"

    aud_dur = audio_duration(args.voice)

    if mode != "faceless":
        if args.camera is None:
            raise SystemExit(f"--camera is required for --mode {mode} (or pass --mode faceless).")
        cam_v = track(args.camera, "v")
        frames = int(cam_v["nb_frames"])
        if Fraction(cam_v["avg_frame_rate"]) != 30:
            raise SystemExit("Expected 30 fps prepared camera clip.")
        if abs(aud_dur - frames / 30.0) > 1 / 30.0:
            raise SystemExit("Camera clip and mix.wav durations must match within 1 frame.")
        if mode == "cutout":
            if args.presenter is None:
                raise SystemExit("--presenter <cutout.mov> is required for --mode cutout (or pass --mode raw-pip / --raw-pip).")
            pv = track(args.presenter, "v")
            if not pv["pix_fmt"].startswith(("yuva", "rgba", "argb", "gbrap", "bgra")):
                raise SystemExit("--presenter must be an alpha-channel MOV (or pass --raw-pip).")
    else:
        if args.camera is not None:
            cam_v = track(args.camera, "v")
            frames = int(cam_v["nb_frames"])
            if Fraction(cam_v["avg_frame_rate"]) != 30:
                raise SystemExit("Expected 30 fps prepared camera clip.")
            if abs(aud_dur - frames / 30.0) > 1 / 30.0:
                raise SystemExit("Camera clip and mix.wav durations must match within 1 frame.")
        else:
            frames = max(1, round(aud_dur * 30.0))

    dur_sec = frames / 30.0
    cap_sec = PRESET_CAPS[preset]
    if dur_sec > cap_sec + 1e-6:
        print(
            f"WARNING: Duration {dur_sec:.3f}s exceeds '{preset}' preset cap ({cap_sec:.0f}s).",
            file=sys.stderr,
        )

    root = Path(__file__).resolve().parents[1]
    tpl = root / "templates"
    args.project.mkdir(parents=True)

    for asset in [root / "assets/gsap.min.js", *(root / "assets/fonts").glob("*.woff2")]:
        shutil.copyfile(asset, args.project / asset.name)
    shutil.copyfile(args.voice, args.project / "mix.wav")
    if args.camera is not None:
        shutil.copyfile(args.camera, args.project / "camera_cut_1080.mp4")
    if mode == "cutout" and args.presenter is not None:
        shutil.copyfile(args.presenter, args.project / "cutout.mov")
    if args.cuts and args.cuts.is_file():
        shutil.copyfile(args.cuts, args.project / "cuts.tsv")

    if args.storyboard:
        overrides = {
            "theme": theme,
            "accent": accent,
            "mode": mode,
            "preset": preset,
            "handle": handle,
        }
        if not sb_data.get("total_frames"):
            overrides["total_frames"] = frames
        summary = build_storyboard.compile_storyboard(
            args.storyboard,
            args.project,
            overrides=overrides,
        )
        print(
            f"Created {args.project} from {args.storyboard.name} "
            f"({summary['total_frames']} frames = {summary['duration_s']:.3f}s, "
            f"theme={theme}, accent={accent}, mode={mode}, preset={preset}, beats={summary['beats']})."
        )
        return

    css = color_tokens.apply_tokens_to_css(
        (tpl / "window.css").read_text(encoding="utf-8"),
        accent_hex=accent,
        theme=theme,
    )
    (args.project / "window.css").write_text(css, encoding="utf-8")
    shutil.copyfile(tpl / "captions.js", args.project / "captions.js")

    accent_style = color_tokens.format_inline_accent_style(accent)
    mode_class = f"mode-{mode}"
    pip_class = "raw-pip" if mode == "raw-pip" else ""
    presenter_src = "cutout.mov" if mode == "cutout" else "camera_cut_1080.mp4"

    html = (
        (tpl / "index.html").read_text(encoding="utf-8")
        .replace("{{duration}}", f"{dur_sec:.8f}")
        .replace("{{handle}}", handle)
        .replace("{{pip_class}}", pip_class)
        .replace("{{presenter_src}}", presenter_src)
        .replace("{{theme}}", theme)
        .replace("{{mode_class}}", mode_class)
        .replace("{{accent_style}}", accent_style)
    )
    # Clean stray space before '>' when accent_style is empty
    html = html.replace('class="' + mode_class + '" >', 'class="' + mode_class + '">')

    if mode == "faceless" and args.camera is None:
        html = _CAMERA_BLOCK_RE.sub("\n\n  ", html)
        html = html.replace('id="voice" data-start="0" data-duration="' + f"{dur_sec:.8f}" + '" data-track-index="2"',
                            'id="voice" data-start="0" data-duration="' + f"{dur_sec:.8f}" + '" data-track-index="0"')

    (args.project / "index.html").write_text(html, encoding="utf-8")
    mode_label = "rotoscoped-cutout" if mode == "cutout" else mode
    print(
        f"Created {args.project} ({frames} frames = {dur_sec:.3f}s, "
        f"theme={theme}, accent={accent}, mode={mode_label}, preset={preset})."
    )


if __name__ == "__main__":
    main()
