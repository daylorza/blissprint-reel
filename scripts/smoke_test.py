#!/usr/bin/env python3
"""Zero-asset synthetic FFmpeg end-to-end smoke test for Blissprint Reel pipelines."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import wave

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
SAMPLE_RATE = 48000


def run_cmd(cmd: list[str], label: str) -> subprocess.CompletedProcess:
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(
            f"[{label}] FAILED (exit {res.returncode})\n"
            f"CMD: {' '.join(cmd)}\n"
            f"STDOUT:\n{res.stdout}\n"
            f"STDERR:\n{res.stderr}"
        )
    return res


def write_synthetic_speech_wav(
    out_wav: Path,
    duration_s: float,
    active_ranges: list[tuple[float, float]],
    left_only: bool = False,
) -> None:
    """Generate deterministic speech-like modulated broadband bursts + true silences."""
    n_samples = int(round(duration_s * SAMPLE_RATE))
    # Deterministic LCG noise mixed with speech-band formant harmonics for unique 0ms sync correlation
    state = 0x12345678
    frames = bytearray()
    for i in range(n_samples):
        t = i / SAMPLE_RATE
        active = False
        env = 0.0
        for a, b in active_ranges:
            if a <= t < b:
                active = True
                # Smooth 15ms edge ramp + syllable envelope (~4.2 Hz)
                edge = min(1.0, (t - a) / 0.015, (b - t) / 0.015)
                syll = 0.55 + 0.45 * math.sin(2.0 * math.pi * 4.2 * t)
                env = edge * syll
                break
        if active:
            state = (1664525 * state + 1013904223) & 0xFFFFFFFF
            noise = ((state >> 16) / 32768.0) - 1.0
            tone = (
                0.45 * math.sin(2.0 * math.pi * (180.0 + 45.0 * math.sin(2.0 * math.pi * 1.7 * t)) * t)
                + 0.30 * math.sin(2.0 * math.pi * 620.0 * t)
                + 0.25 * noise
            )
            sample = int(max(-32000, min(32000, tone * env * 0.26 * 32767.0)))
        else:
            sample = 0
        l_val = sample
        r_val = 0 if left_only else sample
        frames += struct.pack("<hh", l_val, r_val)

    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(bytes(frames))


def write_synthetic_music_wav(out_wav: Path, duration_s: float) -> None:
    """Generate soft warm stereo ambient pad WAV for sidechain ducking test."""
    n_samples = int(round(duration_s * SAMPLE_RATE))
    frames = bytearray()
    for i in range(n_samples):
        t = i / SAMPLE_RATE
        pad_l = 0.14 * math.sin(2.0 * math.pi * 220.0 * t) + 0.08 * math.sin(2.0 * math.pi * 330.0 * t)
        pad_r = 0.14 * math.sin(2.0 * math.pi * 220.5 * t) + 0.08 * math.sin(2.0 * math.pi * 440.0 * t)
        l_val = int(max(-32000, min(32000, pad_l * 32767.0)))
        r_val = int(max(-32000, min(32000, pad_r * 32767.0)))
        frames += struct.pack("<hh", l_val, r_val)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(bytes(frames))


def make_synthetic_whisper_json(phrases: list[tuple[int, int, str]]) -> dict:
    """Build whisper-cli -ojf JSON structure from (start_ms, end_ms, text) tuples."""
    transcription = []
    for st_ms, en_ms, phrase in phrases:
        words = phrase.split()
        step = max(40, (en_ms - st_ms) // max(1, len(words)))
        tokens = []
        for idx, w in enumerate(words):
            t0 = st_ms + idx * step
            t1 = min(en_ms, t0 + step)
            tokens.append({
                "text": " " + w,
                "offsets": {"from": t0, "to": t1},
            })
        transcription.append({
            "offsets": {"from": st_ms, "to": en_ms},
            "text": " " + phrase,
            "tokens": tokens,
        })
    return {"transcription": transcription}


def run_light_tight_workflow(work: Path, shot_png: Path, music_wav: Path) -> None:
    print("\n=== Workflow A: Light Talking-Head Tight (<=30s) ===")
    wf_dir = work / "wf_light"
    wf_dir.mkdir(parents=True)

    # 1. Synthetic talking-head camera original (1080x1920 @ 30fps, 12s, LEFT-ONLY wireless mic + dead pause at 4.5..6.5s)
    cam_audio = wf_dir / "cam_left_only.wav"
    write_synthetic_speech_wav(
        cam_audio,
        duration_s=12.0,
        active_ranges=[(0.4, 4.4), (6.6, 11.4)],
        left_only=True,
    )
    cam_orig = wf_dir / "camera_orig.mp4"
    run_cmd([
        "ffmpeg", "-y", "-v", "error",
        "-f", "lavfi", "-i", "testsrc2=size=1080x1920:rate=30:duration=12",
        "-i", str(cam_audio),
        "-c:v", "libx264", "-crf", "22", "-pix_fmt", "yuv420p", "-r", "30",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-shortest", str(cam_orig),
    ], "gen synthetic talking-head MP4")

    # 2. analyze_cuts.py (detect left-only mic + silent pause -> cuts_draft.json)
    analysis_dir = wf_dir / "analysis"
    run_cmd([
        sys.executable, str(SCRIPTS / "analyze_cuts.py"),
        "--source", str(cam_orig),
        "--out", str(analysis_dir),
        "--no-whisper",
    ], "analyze_cuts.py")
    analysis_json = json.loads((analysis_dir / "analysis.json").read_text())
    assert analysis_json.get("left_only") is True, f"Expected left-only mic detection: {analysis_json}"
    cuts_draft = analysis_dir / "cuts_draft.json"
    assert cuts_draft.is_file(), "Missing cuts_draft.json"
    draft_segs = json.loads(cuts_draft.read_text())
    assert len(draft_segs) >= 2, f"Expected dead pause split into >=2 segments, got {draft_segs}"
    print(f"  [OK] analyze_cuts.py: left_only=True, {len(draft_segs)} draft segments")

    # 3. cut_and_audit.py (assemble 1.0x frame-exact cuts + 4.0s end card)
    cut_dir = wf_dir / "cuts"
    run_cmd([
        sys.executable, str(SCRIPTS / "cut_and_audit.py"),
        "--source", str(cam_orig),
        "--cuts", str(cuts_draft),
        "--out", str(cut_dir),
        "--preset", "tight",
        "--no-whisper",
    ], "cut_and_audit.py")
    cuts_resolved_path = cut_dir / "cuts_resolved.json"
    cuts_resolved = json.loads(cuts_resolved_path.read_text())
    total_frames = int(cuts_resolved["total_frames"])
    voice_frames = int(cuts_resolved["voice_frames"])
    end_card_frames = int(cuts_resolved["end_card_frames"])
    assert end_card_frames == 120 and total_frames <= 900, cuts_resolved
    assert (cut_dir / "camera_cut_1080.mp4").is_file()
    assert (cut_dir / "take_900x1600.mp4").is_file()
    assert (cut_dir / "voice_raw.wav").is_file()
    print(f"  [OK] cut_and_audit.py: {voice_frames} voice + {end_card_frames} endcard = {total_frames} frames")

    # Also test analyze_cuts.py --audit-joins
    run_cmd([
        sys.executable, str(SCRIPTS / "analyze_cuts.py"),
        "--audit-joins", str(cuts_resolved_path),
        "--assembled-wav", str(cut_dir / "voice_raw.wav"),
        "--out", str(wf_dir / "joins"),
        "--no-whisper",
    ], "analyze_cuts.py --audit-joins")
    assert (wf_dir / "joins" / "joins_audit.json").is_file()
    print("  [OK] analyze_cuts.py --audit-joins")

    # 4. prep_assets.py image + spotlight
    prep_dir = wf_dir / "prep"
    img_res = json.loads(run_cmd([
        sys.executable, str(SCRIPTS / "prep_assets.py"), "image",
        str(shot_png), "--out", str(prep_dir / "proof.jpg"), "--max-mb", "2.0",
    ], "prep_assets.py image").stdout)
    proof_img = Path(img_res["path"])
    assert proof_img.is_file() and img_res["width"] == 1600 and img_res["height"] == 1000
    spot_res = json.loads(run_cmd([
        sys.executable, str(SCRIPTS / "prep_assets.py"), "spotlight",
        str(proof_img), "--box", "1200,130,160,60", "--unit", "px", "--card-width", "952", "--scale", "2.2",
    ], "prep_assets.py spotlight").stdout)
    assert spot_res["width"] == 952 and spot_res["height"] == 595
    print(f"  [OK] prep_assets.py image + spotlight ({spot_res['width']}x{spot_res['height']}, origin={spot_res['transform_origin']})")

    # 5. Build storyboard.json (Light talking-head tight: hero, spotlight, prompt, fullcam, endcard)
    b1 = max(30, voice_frames // 4)
    b2 = max(b1 + 30, (voice_frames * 2) // 4)
    b3 = max(b2 + 30, (voice_frames * 3) // 4)
    sb_light = {
        "version": 1,
        "title": "Blissprint Light Smoke Reel",
        "preset": "tight",
        "theme": "light",
        "accent": "#0D99FF",
        "mode": "raw-pip",
        "fps": 30,
        "total_frames": total_frames,
        "end_card_frames": end_card_frames,
        "handle": "blissprint_demo",
        "banner": {"line1": "Local AI workflow that", "pill": "verifies every cut"},
        "media": {
            "voice": "mix.wav",
            "camera": "camera_cut_1080.mp4",
        },
        "sfx": {"enabled": True, "volume": 0.11},
        "beats": [
            {
                "type": "hero",
                "start_f": 0,
                "end_f": b1,
                "tag": "Blissprint",
                "title": "Local Pipeline",
                "subtitle": "Zero paid APIs",
                "badge_label": "Build",
                "badge_value": "100% Local",
            },
            {
                "type": "spotlight",
                "start_f": b1,
                "end_f": b2,
                "window_title": "dashboard — proof",
                "image": str(proof_img),
                "spotlight": spot_res,
                "metric_pill": "0.00 ms",
                "metric_sub": "verified sync",
            },
            {
                "type": "prompt",
                "start_f": b2,
                "end_f": b3,
                "tag": "Prompt",
                "window_title": "cli — build",
                "text": "Lint every track, caption, and asset before rendering.",
                "chips": ["fps:30", "cap:30s", "local:true"],
            },
            {
                "type": "fullcam",
                "start_f": b3,
                "end_f": voice_frames,
            },
            {
                "type": "endcard",
                "start_f": voice_frames,
                "end_f": total_frames,
                "handle": "blissprint_demo",
            },
        ],
    }
    sb_path = wf_dir / "storyboard_light.json"
    sb_path.write_text(json.dumps(sb_light, indent=2))

    # 6. mix_audio.py --auto-sfx-from storyboard.json (+ music bed)
    mix_v1 = wf_dir / "mix_v1.wav"
    run_cmd([
        sys.executable, str(SCRIPTS / "mix_audio.py"),
        "--voice", str(cut_dir / "voice_raw.wav"),
        "--total-frames", str(total_frames),
        "--out", str(mix_v1),
        "--music", str(music_wav),
        "--music-vol", "0.35",
        "--auto-sfx-from", str(sb_path),
    ], "mix_audio.py --auto-sfx-from")
    assert mix_v1.is_file()
    print("  [OK] mix_audio.py --auto-sfx-from (with sidechain-ducked music + procedural SFX)")

    # 7. scaffold.py --theme light --mode raw-pip
    proj_v1 = wf_dir / "hf-light-v01"
    run_cmd([
        sys.executable, str(SCRIPTS / "scaffold.py"),
        str(proj_v1),
        "--camera", str(cut_dir / "camera_cut_1080.mp4"),
        "--voice", str(mix_v1),
        "--cuts", str(cut_dir / "cuts.tsv"),
        "--theme", "light",
        "--mode", "raw-pip",
        "--preset", "tight",
        "--handle", "blissprint_demo",
    ], "scaffold.py light raw-pip")

    # 8. build_storyboard.py --emit-sfx
    sfx_manifest = wf_dir / "sfx_emitted.json"
    run_cmd([
        sys.executable, str(SCRIPTS / "build_storyboard.py"),
        str(sb_path),
        "--project", str(proj_v1),
        "--emit-sfx", str(sfx_manifest),
    ], "build_storyboard.py --emit-sfx")
    assert sfx_manifest.is_file() and len(json.loads(sfx_manifest.read_text())) >= 2
    print("  [OK] scaffold.py + build_storyboard.py --emit-sfx")

    # 9. gen_captions.py (synthetic whisper -ojf JSON -> proj_v1/captions.js)
    voice_ms = int(round(voice_frames * 1000 / 30.0))
    words_json = wf_dir / "voice_words.json"
    words_json.write_text(json.dumps(make_synthetic_whisper_json([
        (100, int(voice_ms * 0.24), "Watch this local workflow."),
        (int(voice_ms * 0.28), int(voice_ms * 0.50), "Every frame stays synced."),
        (int(voice_ms * 0.55), int(voice_ms * 0.74), "Lint catches bugs early."),
        (int(voice_ms * 0.78), max(int(voice_ms * 0.78) + 400, voice_ms - 100), "Ship clean reels fast."),
    ]), indent=2))
    run_cmd([
        sys.executable, str(SCRIPTS / "gen_captions.py"),
        "--words", str(words_json),
        "--out", str(proj_v1 / "captions.js"),
        "--storyboard", str(sb_path),
    ], "gen_captions.py light")
    print("  [OK] gen_captions.py (slots + pills + end-card clamp)")

    # 10. lint_project.py --strict
    lint_out = run_cmd([
        sys.executable, str(SCRIPTS / "lint_project.py"),
        str(proj_v1),
        "--cuts-resolved", str(cuts_resolved_path),
        "--preset", "tight",
        "--strict",
    ], "lint_project.py light").stdout.strip()
    print(f"  [OK] lint_project.py: {lint_out}")

    # 11. Synthetic MP4 mux + verify.py (contact sheet + sync check)
    v01_mp4 = wf_dir / "light-v01.mp4"
    run_cmd([
        "ffmpeg", "-y", "-v", "error",
        "-i", str(cut_dir / "camera_cut_1080.mp4"),
        "-i", str(mix_v1),
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-movflags", "+faststart",
        str(v01_mp4),
    ], "mux synthetic light-v01.mp4")

    run_cmd([
        sys.executable, str(SCRIPTS / "verify.py"),
        str(v01_mp4),
        "--preset", "tight",
        "--frames", str(total_frames),
        "--mix", str(mix_v1),
        "--no-whisper",
    ], "verify.py light-v01.mp4")
    vdir = wf_dir / "light-v01_verify"
    assert (vdir / "review.jpg").is_file()
    assert (vdir / "frame_first.png").is_file()
    assert (vdir / "frame_last.png").is_file()
    print("  [OK] verify.py light-v01.mp4 (contact sheet + 0ms sync + loudness gate)")

    # 12. remux_audio.py (versioned lossless audio revision using emitted sfx.json)
    mix_v2 = wf_dir / "mix_v2.wav"
    run_cmd([
        sys.executable, str(SCRIPTS / "mix_audio.py"),
        "--voice", str(cut_dir / "voice_raw.wav"),
        "--total-frames", str(total_frames),
        "--out", str(mix_v2),
        "--voice-gain-db", "-4.0",
        "--sfx-json", str(sfx_manifest),
    ], "mix_audio.py v2 --sfx-json")

    v02_mp4 = wf_dir / "light-v02.mp4"
    proj_v2 = wf_dir / "hf-light-v02"
    run_cmd([
        sys.executable, str(SCRIPTS / "remux_audio.py"),
        "--prev-video", str(v01_mp4),
        "--mix", str(mix_v2),
        "--out", str(v02_mp4),
        "--prev-project", str(proj_v1),
        "--new-project", str(proj_v2),
    ], "remux_audio.py")
    assert v02_mp4.is_file() and (proj_v2 / "mix.wav").is_file()
    run_cmd([
        sys.executable, str(SCRIPTS / "verify.py"),
        str(v02_mp4),
        "--preset", "tight",
        "--frames", str(total_frames),
        "--mix", str(mix_v2),
        "--no-sheet",
        "--no-whisper",
    ], "verify.py light-v02.mp4")
    print("  [OK] remux_audio.py + verify.py light-v02.mp4")


def run_dark_faceless_deep_workflow(work: Path, shot_png: Path, raw_broll: Path, music_wav: Path) -> None:
    print("\n=== Workflow B: Dark Faceless Deep (45-60s preset, 38s test) ===")
    wf_dir = work / "wf_dark"
    wf_dir.mkdir(parents=True)

    # 1. Synthetic 38s voiceover WAV (34s speech across 2 segments + 4s end card = 38s = 1140 frames > 30s tight cap!)
    vo_wav = wf_dir / "voiceover_src.wav"
    write_synthetic_speech_wav(
        vo_wav,
        duration_s=36.0,
        active_ranges=[(0.5, 17.5), (18.5, 35.5)],
        left_only=False,
    )
    cuts_json = wf_dir / "cuts_deep.json"
    cuts_json.write_text(json.dumps([
        {"start_f": 15, "end_f": 525, "purpose": "Part 1: Setup & Architecture"},
        {"start_f": 555, "end_f": 1065, "purpose": "Part 2: Demo & Takeaway"},
    ], indent=2))

    # 2. cut_and_audit.py --audio-only --preset deep
    cut_dir = wf_dir / "cuts"
    run_cmd([
        sys.executable, str(SCRIPTS / "cut_and_audit.py"),
        "--source", str(vo_wav),
        "--cuts", str(cuts_json),
        "--out", str(cut_dir),
        "--audio-only",
        "--preset", "deep",
        "--no-whisper",
    ], "cut_and_audit.py --audio-only --preset deep")
    cuts_resolved_path = cut_dir / "cuts_resolved.json"
    cr = json.loads(cuts_resolved_path.read_text())
    voice_frames = int(cr["voice_frames"])   # 510 + 510 = 1020 frames (34.0s)
    end_card_frames = int(cr["end_card_frames"])  # 120 frames (4.0s)
    total_frames = int(cr["total_frames"])   # 1140 frames (38.0s)
    assert total_frames == 1140 and cr["audio_only"] is True
    assert not (cut_dir / "camera_cut_1080.mp4").exists()
    print(f"  [OK] cut_and_audit.py --audio-only --preset deep ({total_frames} frames = {total_frames/30:.1f}s)")

    # 3. prep_assets.py broll + image + spotlight
    prep_dir = wf_dir / "prep"
    broll_res = json.loads(run_cmd([
        sys.executable, str(SCRIPTS / "prep_assets.py"), "broll",
        str(raw_broll),
        "--out", str(prep_dir / "demo_broll.mp4"),
        "--start", "0.2",
        "--speed", "1.5",
        "--duration", "3.4",
        "--width", "952",
        "--height", "590",
        "--fit", "contain",
    ], "prep_assets.py broll").stdout)
    broll_clip = Path(broll_res["path"])
    assert broll_res["fps"] == 30.0 and broll_res["frames"] == 102
    print(f"  [OK] prep_assets.py broll ({broll_res['frames']} frames @ {broll_res['fps']}fps)")

    img_res = json.loads(run_cmd([
        sys.executable, str(SCRIPTS / "prep_assets.py"), "image",
        str(shot_png), "--out", str(prep_dir / "receipt.jpg"),
    ], "prep_assets.py image dark").stdout)
    receipt_img = Path(img_res["path"])
    spot_res = json.loads(run_cmd([
        sys.executable, str(SCRIPTS / "prep_assets.py"), "spotlight",
        str(receipt_img), "--box", "70,12,18,10", "--unit", "pct", "--scale", "2.1",
    ], "prep_assets.py spotlight pct").stdout)

    # 4. Storyboard covering ALL 11 faceless archetypes:
    # hero, spotlight, workspace, connector, prompt, reaction, metrics_receipt, checklist, broll, takeaway, endcard
    sb_dark = {
        "version": 1,
        "title": "Blissprint Dark Faceless Deep Dive",
        "preset": "deep",
        "theme": "dark",
        "accent": "#7C3AED",
        "mode": "faceless",
        "fps": 30,
        "total_frames": total_frames,
        "end_card_frames": end_card_frames,
        "handle": "blissprint_dark",
        "banner": {"line1": "Full dark blueprint", "pill": "with real B-roll"},
        "media": {"voice": "mix.wav"},
        "sfx": {"enabled": True, "volume": 0.10},
        "beats": [
            {"type": "hero", "start_f": 0, "end_f": 102, "tag": "Deep Dive", "title": "Dark Blueprint", "subtitle": "Voiceover + B-Roll", "badge_label": "Preset", "badge_value": "45-60s"},
            {"type": "spotlight", "start_f": 102, "end_f": 204, "window_title": "metrics — live", "image": str(receipt_img), "spotlight": spot_res, "metric_pill": "10x Faster", "metric_sub": "local render"},
            {"type": "workspace", "start_f": 204, "end_f": 306, "tag": "Workspace", "window_title": "studio — workspace", "image": str(receipt_img), "status": "Connected"},
            {"type": "connector", "start_f": 306, "end_f": 408, "tag": "Architecture", "left": {"name": "Whisper", "role": "Local STT", "icon": "W"}, "right": {"name": "HyperFrames", "role": "30fps Render", "icon": "H"}, "connector_label": "JSON PIPELINE"},
            {"type": "prompt", "start_f": 408, "end_f": 510, "tag": "Prompt", "window_title": "terminal — run", "text": "Scaffold dark faceless deep reel with custom #7C3AED accent.", "chips": ["theme:dark", "mode:faceless", "preset:deep"]},
            {"type": "reaction", "start_f": 510, "end_f": 612, "tag": "Reaction", "bubble": "Zero hardcoded blue anywhere.", "emoji": "✦", "subtitle": "Single-hex token derivation"},
            {"type": "metrics_receipt", "start_f": 612, "end_f": 714, "tag": "Verified", "stats": [{"value": "38.0s", "label": "Deep Runtime", "primary": True}, {"value": "0.00ms", "label": "Audio Drift", "primary": False}], "image": str(receipt_img), "verify_text": "VERIFIED DELIVERY GATE"},
            {"type": "checklist", "start_f": 714, "end_f": 816, "tag": "Highlights", "window_title": "checklist", "items": ["Light and Dark Blueprint themes", "Automatic single-hex accent tokens", "Faceless mode with real B-roll"]},
            {"type": "broll", "start_f": 816, "end_f": 918, "tag": "Live Demo", "window_title": "demo — 30fps CFR", "src": str(broll_clip), "fit": "contain", "badge": "REAL RECORDING"},
            {"type": "takeaway", "start_f": 918, "end_f": 1020, "tag": "Takeaway", "eyebrow": "BOTTOM LINE", "headline": "Build faster with local deterministic reels", "highlight": "deterministic", "pills": ["Zero APIs", "30fps CFR", "Verified MP4"]},
            {"type": "endcard", "start_f": 1020, "end_f": 1140, "handle": "blissprint_dark"},
        ],
    }
    sb_path = wf_dir / "storyboard_dark.json"
    sb_path.write_text(json.dumps(sb_dark, indent=2))

    # 5. mix_audio.py --auto-sfx-from
    mix_dark = wf_dir / "mix_dark.wav"
    run_cmd([
        sys.executable, str(SCRIPTS / "mix_audio.py"),
        "--voice", str(cut_dir / "voice_raw.wav"),
        "--total-frames", str(total_frames),
        "--out", str(mix_dark),
        "--music", str(music_wav),
        "--music-vol", "0.35",
        "--auto-sfx-from", str(sb_path),
    ], "mix_audio.py dark")

    # 6. scaffold.py --theme dark --mode faceless --preset deep (NO --camera!)
    proj_dark = wf_dir / "hf-dark-v01"
    run_cmd([
        sys.executable, str(SCRIPTS / "scaffold.py"),
        str(proj_dark),
        "--voice", str(mix_dark),
        "--cuts", str(cut_dir / "cuts.tsv"),
        "--theme", "dark",
        "--mode", "faceless",
        "--preset", "deep",
        "--accent", "#7C3AED",
        "--handle", "blissprint_dark",
    ], "scaffold.py dark faceless deep")

    # 7. build_storyboard.py
    run_cmd([
        sys.executable, str(SCRIPTS / "build_storyboard.py"),
        str(sb_path),
        "--project", str(proj_dark),
    ], "build_storyboard.py dark")

    # 8. gen_captions.py --mode faceless
    words_dark = wf_dir / "voice_words_dark.json"
    words_dark.write_text(json.dumps(make_synthetic_whisper_json([
        (200, 3200, "Dark blueprint supports faceless explainers."),
        (3600, 7200, "Drop in real screenshots cleanly."),
        (10500, 14000, "Every component adapts to your accent."),
        (27300, 30400, "Real B-roll stays 30fps CFR."),
        (30800, 33800, "Ship verified local reels fast."),
    ]), indent=2))
    run_cmd([
        sys.executable, str(SCRIPTS / "gen_captions.py"),
        "--words", str(words_dark),
        "--out", str(proj_dark / "captions.js"),
        "--storyboard", str(sb_path),
        "--mode", "faceless",
    ], "gen_captions.py faceless")
    caps_txt = (proj_dark / "captions.js").read_text()
    assert '"below"' in caps_txt and '"mid"' not in caps_txt, "Faceless captions should use slot 'below'"
    print("  [OK] scaffold.py + build_storyboard.py (11 archetypes) + gen_captions.py faceless")

    # 9. lint_project.py --preset deep --strict
    lint_out = run_cmd([
        sys.executable, str(SCRIPTS / "lint_project.py"),
        str(proj_dark),
        "--cuts-resolved", str(cuts_resolved_path),
        "--preset", "deep",
        "--strict",
    ], "lint_project.py dark deep").stdout.strip()
    print(f"  [OK] lint_project.py --preset deep: {lint_out}")

    # Verify tight preset rejects 38s deep project
    r_tight = subprocess.run([
        sys.executable, str(SCRIPTS / "lint_project.py"),
        str(proj_dark), "--preset", "tight",
    ], capture_output=True, text=True)
    assert r_tight.returncode != 0, "Expected tight preset linter to reject 38s project"

    # 10. Synthetic 38s deep MP4 + verify.py --preset deep
    deep_mp4 = wf_dir / "dark-deep-v01.mp4"
    run_cmd([
        "ffmpeg", "-y", "-v", "error",
        "-f", "lavfi", "-i", "color=c=#0C1017:s=1080x1920:r=30:d=38",
        "-i", str(mix_dark),
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "24", "-pix_fmt", "yuv420p", "-r", "30",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-frames:v", str(total_frames),
        "-shortest", str(deep_mp4),
    ], "mux synthetic dark-deep-v01.mp4")

    run_cmd([
        sys.executable, str(SCRIPTS / "verify.py"),
        str(deep_mp4),
        "--preset", "deep",
        "--frames", str(total_frames),
        "--mix", str(mix_dark),
        "--no-whisper",
    ], "verify.py --preset deep")
    vdir = wf_dir / "dark-deep-v01_verify"
    assert (vdir / "review.jpg").is_file()
    assert (vdir / "frame_first.png").is_file()
    assert (vdir / "frame_last.png").is_file()

    # Verify tight preset rejects 38s MP4
    r_vtight = subprocess.run([
        sys.executable, str(SCRIPTS / "verify.py"),
        str(deep_mp4), "--preset", "tight", "--no-sheet", "--no-whisper",
    ], capture_output=True, text=True)
    assert r_vtight.returncode != 0, "Expected verify.py --preset tight to reject 38s MP4"
    print("  [OK] verify.py --preset deep (contact sheet + 0ms sync + tight-cap rejection)")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--keep-tmp", action="store_true", help="Keep temporary work directory for inspection")
    args = p.parse_args()

    tmp_dir = Path(tempfile.mkdtemp(prefix="blissprint_smoke_"))
    try:
        print(f"Blissprint Reel Smoke Test (tmp={tmp_dir})")

        # Shared synthetic screenshot PNG (1600x1000) & raw 60fps B-roll MP4 (1280x720) & ambient music WAV
        shot_png = tmp_dir / "shot.png"
        run_cmd([
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", "testsrc2=size=1600x1000:rate=1",
            "-frames:v", "1", str(shot_png),
        ], "gen synthetic screenshot PNG")

        raw_broll = tmp_dir / "raw_broll_60fps.mp4"
        run_cmd([
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=60:duration=6",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=6",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-shortest", str(raw_broll),
        ], "gen synthetic 60fps B-roll MP4")

        music_wav = tmp_dir / "music_pad.wav"
        write_synthetic_music_wav(music_wav, duration_s=45.0)

        run_light_tight_workflow(tmp_dir, shot_png, music_wav)
        run_dark_faceless_deep_workflow(tmp_dir, shot_png, raw_broll, music_wav)

        print("\nSMOKE TEST PASSED: Light Talking-Head Tight + Dark Faceless Deep (all 12 archetypes verified).")
    finally:
        if args.keep_tmp:
            print(f"Kept temp directory: {tmp_dir}")
        else:
            shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
