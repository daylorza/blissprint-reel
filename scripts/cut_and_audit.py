"""Assemble frame-exact 30fps 1.0x cuts with wireless-mic centering and Whisper audit."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

PRESET_CAPS = {"tight": 30.0, "deep": 60.0}


def detect_left_only(source: Path) -> bool:
    r = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-t", "15", "-i", str(source),
            "-af", "astats=metadata=1:reset=0", "-f", "null", "-",
        ],
        capture_output=True,
        text=True,
    )
    rms = []
    for line in r.stderr.splitlines():
        if "RMS level dB:" in line:
            val = line.split("RMS level dB:")[-1].strip()
            try:
                rms.append(float(val))
            except ValueError:
                rms.append(-120.0)
    return len(rms) >= 2 and rms[0] > -45.0 and (rms[0] - rms[1]) > 25.0


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, required=True, help="Camera original MP4/MOV or audio file (with --audio-only)")
    p.add_argument("--cuts", type=Path, required=True, help="JSON list of {start_f, end_f, purpose} at 30fps")
    p.add_argument("--out", type=Path, required=True, help="Output work directory")
    p.add_argument("--end-card-sec", type=float, default=4.0, help="End card duration in seconds (default 4.0)")
    p.add_argument("--force-left", action="store_true", help="Force centering left channel to stereo")
    p.add_argument("--no-whisper", action="store_true", help="Skip Whisper medium.en audit")
    p.add_argument(
        "--audio-only",
        action="store_true",
        help="Voiceover/faceless mode: accept WAV/MP3/M4A/video and skip video cut outputs",
    )
    p.add_argument(
        "--preset",
        choices=["tight", "deep"],
        default="tight",
        help="Duration pacing preset: tight (warns >30s) or deep (warns >60s)",
    )
    p.add_argument(
        "--model",
        type=Path,
        default=Path(os.getenv(
            "WHISPER_MODEL",
            str(Path.home() / ".cache/hyperframes/whisper/models/ggml-medium.en.bin"),
        )),
    )
    args = p.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    segments = json.loads(args.cuts.read_text())
    if not segments:
        raise ValueError("Cuts file contains no segments.")

    left_only = args.force_left or detect_left_only(args.source)
    print(f"Audio channel mode: {'left->stereo centered' if left_only else 'native stereo/mono'}")

    end_frames = int(round(args.end_card_sec * 30))
    out_f = 0
    cuts_lines = ["Output (s)\tSource (s)\tOutput Frames\tSource Frames\tPurpose"]
    v_filters, a_filters, meta = [], [], []
    pan = "pan=stereo|c0=c0|c1=c0," if left_only else ""

    for i, seg in enumerate(segments):
        sf, ef = int(seg["start_f"]), int(seg["end_f"])
        purpose = seg.get("purpose", f"Segment {i+1}")
        nf = ef - sf
        if nf <= 0:
            raise ValueError(f"Invalid segment frame range: {sf}..{ef}")
        dur_s = nf / 30.0
        cuts_lines.append(
            f"{out_f/30:.3f}-{(out_f+nf)/30:.3f}\t{sf/30:.3f}-{ef/30:.3f}\t{out_f}-{out_f+nf}\t{sf}-{ef}\t{purpose}"
        )
        meta.append({"index": i, "src_f": [sf, ef], "out_f": [out_f, out_f + nf], "purpose": purpose})
        if not args.audio_only:
            v_filters.append(f"[0:v]trim=start_frame={sf}:end_frame={ef},setpts=PTS-STARTPTS[v{i}]")
        fade_out_st = max(0.0, dur_s - 0.008)
        a_filters.append(
            f"[0:a]{pan}aresample=48000,aformat=channel_layouts=stereo,"
            f"atrim=start_sample={sf*1600}:end_sample={ef*1600},asetpts=PTS-STARTPTS,"
            f"afade=t=in:st=0:d=0.006,afade=t=out:st={fade_out_st:.6f}:d=0.008[a{i}]"
        )
        out_f += nf

    voice_frames = out_f
    total_frames = voice_frames + end_frames
    total_sec = total_frames / 30.0
    if end_frames > 0:
        cuts_lines.append(
            f"{voice_frames/30:.3f}-{total_sec:.3f}\t-\t{voice_frames}-{total_frames}\t-\t{args.end_card_sec:g}s Universal End Card"
        )

    cap_sec = PRESET_CAPS[args.preset]
    if total_sec > cap_sec:
        print(
            f"WARNING: Total duration {total_sec:.3f}s ({total_frames} frames) exceeds "
            f"'{args.preset}' preset cap of {cap_sec:g}s.",
            file=sys.stderr,
        )

    (args.out / "cuts.tsv").write_text("\n".join(cuts_lines) + "\n")
    (args.out / "cuts_resolved.json").write_text(json.dumps({
        "fps": 30,
        "preset": args.preset,
        "audio_only": args.audio_only,
        "voice_frames": voice_frames,
        "end_card_frames": end_frames,
        "total_frames": total_frames,
        "duration_s": total_sec,
        "segments": meta,
    }, indent=2) + "\n")

    n = len(segments)
    a_concat = "".join(f"[a{i}]" for i in range(n)) + f"concat=n={n}:v=0:a=1[aout]"

    mode_label = "audio-only" if args.audio_only else "video+audio"
    print(
        f"Assembling ({mode_label}) {voice_frames} voice frames ({voice_frames/30:.3f}s) + "
        f"{end_frames} end-card frames = {total_frames} frames ({total_sec:.3f}s)"
    )

    if args.audio_only:
        fc = ";".join(a_filters + [a_concat])
        subprocess.run([
            "ffmpeg", "-y", "-v", "error", "-i", str(args.source),
            "-filter_complex", fc,
            "-map", "[aout]", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
            str(args.out / "voice_raw.wav"),
        ], check=True)
    else:
        pad_v = f",tpad=stop_mode=clone:stop_duration={args.end_card_sec:.6f}" if end_frames > 0 else ""
        v_concat = "".join(f"[v{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0{pad_v}[vout]"
        fc = ";".join(v_filters + a_filters + [v_concat, a_concat])
        subprocess.run([
            "ffmpeg", "-y", "-v", "error", "-i", str(args.source),
            "-filter_complex", fc,
            "-map", "[vout]", "-r", "30", "-c:v", "libx264", "-crf", "14", "-g", "30", "-keyint_min", "30",
            "-pix_fmt", "yuv420p", "-frames:v", str(total_frames), "-an", str(args.out / "camera_cut_1080.mp4"),
            "-map", "[aout]", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(args.out / "voice_raw.wav"),
        ], check=True)

        subprocess.run([
            "ffmpeg", "-y", "-v", "error", "-i", str(args.out / "camera_cut_1080.mp4"),
            "-vf", "scale=900:1600:flags=lanczos", "-r", "30", "-c:v", "libx264", "-crf", "14",
            "-g", "30", "-keyint_min", "30", "-pix_fmt", "yuv420p", "-an", str(args.out / "take_900x1600.mp4"),
        ], check=True)

    if not args.no_whisper and args.model.is_file() and shutil.which("whisper-cli"):
        wav16 = args.out / "voice_16k.wav"
        subprocess.run([
            "ffmpeg", "-y", "-v", "error", "-i", str(args.out / "voice_raw.wav"),
            "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(wav16),
        ], check=True)
        subprocess.run([
            "whisper-cli", "-ng", "-m", str(args.model), "-l", "en",
            "-f", str(wav16), "-ojf", "-of", str(args.out / "voice_words"), "-sow", "-ml", "1", "-np",
        ], check=True)
        print(f"Whisper audit written to {args.out / 'voice_words.json'}")


if __name__ == "__main__":
    main()
