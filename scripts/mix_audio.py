"""Warm, non-hot vocal chain + optional sidechain-ducked background music + end-card swell + procedural SFX."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import struct
import subprocess
import sys
import wave

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gen_sfx

BEAT_TYPE_SFX = {
    "hero": "pop",
    "spotlight": "whoosh",
    "workspace": "click",
    "connector": "click",
    "prompt": "click",
    "reaction": "pop",
    "metrics_receipt": "chime",
    "checklist": "click",
    "broll": "whoosh",
    "fullcam": "whoosh",
    "takeaway": "chime",
    "endcard": "chime",
}


def rms_range(wav_path: Path, a: float, b: float) -> float:
    with wave.open(str(wav_path), "rb") as w:
        sr = w.getframerate()
        n = w.getnframes()
        i0 = min(n, max(0, int(a * sr)))
        i1 = min(n, max(i0 + 1, int(b * sr)))
        w.setpos(i0)
        raw = w.readframes(i1 - i0)
    vals = struct.unpack(f"<{len(raw)//2}h", raw)
    return 20 * math.log10(math.sqrt(sum(x * x for x in vals) / max(1, len(vals))) / 32768.0 + 1e-9)


def _extract_cue_frame(obj: dict, fps: float = 30.0) -> int | None:
    for key in ("frame", "start_frame", "start_f"):
        if key in obj and obj[key] is not None:
            return int(obj[key])
    if "start_s" in obj and obj["start_s"] is not None:
        return int(round(float(obj["start_s"]) * fps))
    return None


def load_storyboard_sfx_cues(storyboard_path: Path, total_frames: int) -> list[dict]:
    """Derive subtle transition SFX cues from major storyboard beats (never captions)."""
    sb = json.loads(storyboard_path.read_text())
    sfx_cfg = sb.get("sfx", {})
    if sfx_cfg is False:
        return []
    if isinstance(sfx_cfg, dict) and sfx_cfg.get("enabled", True) is False:
        return []

    default_vol = float(sfx_cfg.get("volume", 0.11)) if isinstance(sfx_cfg, dict) else 0.11
    fps = float(sb.get("fps", 30.0))
    cues: list[dict] = []

    for beat in sb.get("beats", []):
        if not isinstance(beat, dict):
            continue
        frame = _extract_cue_frame(beat, fps=fps)
        if frame is None:
            continue
        beat_type = str(beat.get("type", "")).strip().lower()
        default_sound = BEAT_TYPE_SFX.get(beat_type, "click")

        if "sfx" in beat:
            override = beat["sfx"]
            if override is False or override is None or (isinstance(override, str) and override.strip().lower() in ("", "none", "off")):
                continue
            if override is True:
                cue = {"frame": frame, "sound": default_sound, "volume": default_vol}
            elif isinstance(override, str):
                cue = {"frame": frame, "sound": override.strip().lower(), "volume": default_vol}
            elif isinstance(override, dict):
                if override.get("enabled", True) is False:
                    continue
                offset = int(override.get("offset_frames", 0))
                vol = float(override.get("volume", default_vol))
                cue = {"frame": frame + offset, "volume": vol}
                if override.get("path"):
                    cue["path"] = str(override["path"])
                else:
                    cue["sound"] = str(override.get("sound", default_sound)).strip().lower()
            else:
                continue
        else:
            # Avoid firing a transition SFX on frame 0 opening unless explicitly requested
            if frame <= 0:
                continue
            cue = {"frame": frame, "sound": default_sound, "volume": default_vol}

        if 0 <= int(cue["frame"]) < total_frames:
            cues.append(cue)
    return cues


def resolve_sfx_cues(raw_cues: list[dict], sfx_dir: Path, total_frames: int) -> list[tuple[int, Path, float]]:
    """Resolve mix cues accepting either `path` or procedural `sound`."""
    needed_sounds = sorted({
        str(c["sound"]).strip().lower()
        for c in raw_cues
        if not c.get("path") and c.get("sound")
    })
    pack = gen_sfx.ensure_sfx_pack(sfx_dir, needed_sounds) if needed_sounds else {}

    resolved: list[tuple[int, Path, float]] = []
    seen: set[tuple[int, str]] = set()
    for cue in raw_cues:
        frame = _extract_cue_frame(cue)
        if frame is None or frame < 0 or frame >= total_frames:
            continue
        vol = float(cue.get("volume", 0.12))
        if vol <= 0:
            continue
        if cue.get("path"):
            p = Path(cue["path"])
        elif cue.get("sound"):
            sound_key = str(cue["sound"]).strip().lower()
            p = pack[sound_key]
        else:
            continue
        dedup_key = (frame, str(p.resolve()) if p.exists() else str(p))
        if dedup_key in seen:
            continue
        seen.add(dedup_key)
        resolved.append((frame, p, vol))
    return resolved


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--voice", type=Path, required=True, help="48kHz stereo voice_raw.wav")
    p.add_argument("--total-frames", type=int, required=True, help="Total video frames at 30 fps")
    p.add_argument("--out", type=Path, required=True, help="Output mix.wav path")
    p.add_argument("--voice-gain-db", type=float, default=-3.5, help="Warm vocal trim in dB (default -3.5)")
    p.add_argument("--music", type=Path, help="Optional background music track (MP3/WAV)")
    p.add_argument("--music-start", type=float, default=0.0, help="Music start offset in seconds (default 0.0)")
    p.add_argument("--music-vol", type=float, default=0.50, help="Pre-ducking music bed volume (default 0.50)")
    p.add_argument("--fade-out", type=float, default=1.1, help="Music fade-out seconds at end (default 1.1)")
    p.add_argument(
        "--sfx-json",
        type=Path,
        help="Optional JSON list of {frame, path|sound, volume}",
    )
    p.add_argument(
        "--auto-sfx-from",
        type=Path,
        help="Optional storyboard.json to auto-mix subtle synthesized UI SFX on major scene transitions",
    )
    args = p.parse_args()

    work = args.out.parent
    work.mkdir(parents=True, exist_ok=True)
    total_samples = args.total_frames * 1600
    total_sec = args.total_frames / 30.0

    # 1. Warm, relaxed vocal stem (no hot loudnorm squashing!)
    voice_stem = work / "_voice_stem.wav"
    af_voice = (
        "highpass=f=70,"
        "equalizer=f=3500:t=q:w=1.6:g=-2.0,"
        "treble=g=-1.5:f=7000,"
        "acompressor=threshold=-16dB:ratio=2.2:attack=10:release=140:makeup=1,"
        f"volume={args.voice_gain_db:+.2f}dB,"
        f"aresample=48000,aformat=channel_layouts=stereo,apad,atrim=start_sample=0:end_sample={total_samples}"
    )
    subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-i", str(args.voice),
        "-af", af_voice, "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(voice_stem),
    ], check=True)

    inputs = ["-i", str(voice_stem)]
    fparts = ["[0:a]volume=1.0[v0]"]
    labels = ["[v0]"]

    # 2. Optional sidechain-ducked background music bed
    if args.music:
        music_ducked = work / "_music_ducked.wav"
        fade_st = max(0.0, total_sec - args.fade_out)
        music_fc = (
            f"[1:a]atrim=start={args.music_start:.3f}:end={args.music_start + total_sec:.3f},asetpts=PTS-STARTPTS,"
            "aresample=48000,aformat=channel_layouts=stereo,"
            "highpass=f=40,equalizer=f=1300:t=q:w=1.2:g=-3.0,"
            "dynaudnorm=f=400:g=25:p=0.55:m=4.0,"
            f"volume={args.music_vol:.3f},"
            f"afade=t=in:st=0:d=0.35,afade=t=out:st={fade_st:.3f}:d={args.fade_out:.3f}[m_base];"
            "[m_base][0:a]sidechaincompress=threshold=0.022:ratio=3.0:attack=22:release=340:makeup=1.0:knee=4[m_ducked];"
            f"[m_ducked]apad,atrim=start_sample=0:end_sample={total_samples}[m_out]"
        )
        subprocess.run([
            "ffmpeg", "-y", "-v", "error", "-i", str(voice_stem), "-i", str(args.music),
            "-filter_complex", music_fc, "-map", "[m_out]",
            "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(music_ducked),
        ], check=True)
        speech_end = max(2.0, total_sec - 4.4)
        v_rms = rms_range(voice_stem, 1.0, speech_end)
        m_rms = rms_range(music_ducked, 1.0, speech_end)
        e_rms = rms_range(music_ducked, max(0.0, total_sec - 3.8), max(0.5, total_sec - 1.2))
        print(
            f"Voice RMS: {v_rms:.1f} dBFS | Music under speech: {m_rms:.1f} dBFS "
            f"(lead {v_rms - m_rms:+.1f} dB) | End-card swell: {e_rms - m_rms:+.1f} dB"
        )
        inputs += ["-i", str(music_ducked)]
        fparts.append("[1:a]volume=1.0[m0]")
        labels.append("[m0]")

    # 3. Optional subtle beat SFX cues (explicit --sfx-json and/or --auto-sfx-from storyboard)
    raw_cues: list[dict] = []
    if args.auto_sfx_from and args.auto_sfx_from.is_file():
        raw_cues.extend(load_storyboard_sfx_cues(args.auto_sfx_from, args.total_frames))
    if args.sfx_json and args.sfx_json.is_file():
        loaded = json.loads(args.sfx_json.read_text())
        if isinstance(loaded, list):
            raw_cues.extend(loaded)

    resolved_cues = resolve_sfx_cues(raw_cues, work / "_sfx_pack", args.total_frames)
    for frame, sfx_path, vol in resolved_cues:
        idx = len(inputs) // 2
        ms = int(round(frame * 1000.0 / 30.0))
        inputs += ["-i", str(sfx_path)]
        fparts.append(f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,volume={vol},adelay={ms}|{ms}[s{idx}]")
        labels.append(f"[s{idx}]")
    if resolved_cues:
        print(f"SFX cues mixed: {len(resolved_cues)} cues")

    mix_fc = (
        ";".join(fparts) + ";" + "".join(labels)
        + f"amix=inputs={len(labels)}:duration=first:dropout_transition=0:normalize=0,"
        + f"alimiter=limit=-2.5dB:attack=5:release=60,apad,atrim=start_sample=0:end_sample={total_samples}[out]"
    )
    subprocess.run([
        "ffmpeg", "-y", "-v", "error", *inputs,
        "-filter_complex", mix_fc, "-map", "[out]",
        "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(args.out),
    ], check=True)

    r = subprocess.run([
        "ffmpeg", "-hide_banner", "-i", str(args.out),
        "-af", "loudnorm=I=-18:TP=-2:LRA=7:print_format=json", "-f", "null", "-",
    ], capture_output=True, text=True, check=True)
    st = json.loads(r.stderr[r.stderr.rfind("{"):r.stderr.rfind("}") + 1])
    print(
        f"Final {args.out.name}: {st['input_i']} LUFS, TP: {st['input_tp']} dBTP "
        f"({total_samples} samples = {total_sec:.3f}s)"
    )


if __name__ == "__main__":
    main()
