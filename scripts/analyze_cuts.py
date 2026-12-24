"""Analyze 30fps per-frame audio RMS dips, draft cuts, and audit splice joins."""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import wave

SAMPLE_RATE = 48000
FPS = 30
SAMPLES_PER_FRAME = SAMPLE_RATE // FPS  # 1600

SINGLE_FILLERS = {"um", "uh", "uhm", "erm", "er", "hmm", "like"}
BIGRAM_FILLERS = {("you", "know")}
VALID_SHORT_WORDS = {
    "a", "i", "am", "an", "as", "at", "be", "by", "do", "go", "he", "hi",
    "if", "in", "is", "it", "me", "my", "no", "of", "oh", "ok", "on", "or",
    "so", "to", "up", "us", "we",
}


def detect_left_only(source: Path) -> tuple[bool, list[float]]:
    r = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-t", "15", "-i", str(source),
            "-af", "astats=metadata=1:reset=0", "-f", "null", "-",
        ],
        capture_output=True,
        text=True,
    )
    rms: list[float] = []
    for line in r.stderr.splitlines():
        if "RMS level dB:" in line:
            val = line.split("RMS level dB:")[-1].strip()
            try:
                rms.append(float(val))
            except ValueError:
                rms.append(-120.0)
    left_only = len(rms) >= 2 and rms[0] > -45.0 and (rms[0] - rms[1]) > 25.0
    return left_only, rms


def extract_mono_48k(source: Path, out_wav: Path, left_only: bool) -> None:
    af = "pan=mono|c0=c0,aresample=48000" if left_only else "aresample=48000"
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error", "-i", str(source),
            "-vn", "-af", af, "-ar", str(SAMPLE_RATE), "-ac", "1",
            "-c:a", "pcm_s16le", str(out_wav),
        ],
        check=True,
    )


def compute_frame_rms_db(wav_path: Path) -> list[float]:
    """Compute exact 30fps per-frame RMS dBFS (1,600 samples/frame at 48kHz)."""
    with wave.open(str(wav_path), "rb") as wf:
        sr = wf.getframerate()
        ch = wf.getnchannels()
        sw = wf.getsampwidth()
        if sr != SAMPLE_RATE or sw != 2:
            raise ValueError(f"Expected 48kHz 16-bit PCM WAV, got {sr}Hz {sw*8}-bit")
        n_frames_audio = wf.getnframes()
        raw = wf.readframes(n_frames_audio)

    total_samples = n_frames_audio * ch
    vals = struct.unpack(f"<{total_samples}h", raw)
    step = SAMPLES_PER_FRAME * ch
    n_video_frames = n_frames_audio // SAMPLES_PER_FRAME
    rms_list: list[float] = []
    for f in range(n_video_frames):
        chunk = vals[f * step : (f + 1) * step]
        mean_sq = sum(x * x for x in chunk) / len(chunk)
        rms = math.sqrt(mean_sq) / 32768.0
        db = 20.0 * math.log10(max(rms, 1e-6))
        rms_list.append(round(db, 2))
    return rms_list


def run_whisper(wav_src: Path, out_prefix: Path, model: Path) -> Path | None:
    if not model.is_file() or not shutil.which("whisper-cli"):
        return None
    wav16 = out_prefix.parent / f"{out_prefix.name}_16k.wav"
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error", "-i", str(wav_src),
            "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(wav16),
        ],
        check=True,
    )
    subprocess.run(
        [
            "whisper-cli", "-ng", "-m", str(model), "-l", "en",
            "-f", str(wav16), "-ojf", "-of", str(out_prefix),
            "-sow", "-ml", "1", "-np",
        ],
        check=True,
    )
    json_path = out_prefix.with_suffix(".json")
    return json_path if json_path.is_file() else None


def _norm_word(text: str) -> str:
    return re.sub(r"[^a-z0-9']+", "", text.lower()).strip("'")


def parse_whisper_words(json_path: Path) -> list[dict]:
    data = json.loads(json_path.read_text())
    words: list[dict] = []
    for seg in data.get("transcription", []):
        raw_text = str(seg.get("text", "")).strip()
        if not raw_text:
            continue
        if (raw_text.startswith("[") and raw_text.endswith("]")) or (
            raw_text.startswith("(") and raw_text.endswith(")")
        ):
            continue
        offsets = seg.get("offsets", {})
        t0 = int(offsets.get("from", 0))
        t1 = int(offsets.get("to", t0))
        parts = [p for p in raw_text.split() if p]
        if not parts:
            continue
        span = max(1, t1 - t0)
        for idx, part in enumerate(parts):
            norm = _norm_word(part)
            if not norm:
                continue
            w0 = int(round(t0 + span * (idx / len(parts))))
            w1 = int(round(t0 + span * ((idx + 1) / len(parts))))
            words.append({
                "raw": part,
                "word": norm,
                "start_ms": w0,
                "end_ms": w1,
                "start_f": int(round(w0 * FPS / 1000.0)),
                "end_f": int(round(w1 * FPS / 1000.0)),
            })
    return words


def detect_doubled_and_fillers(words: list[dict]) -> tuple[list[dict], list[dict]]:
    doubled: list[dict] = []
    fillers: list[dict] = []
    for i, w in enumerate(words):
        if i + 1 < len(words):
            nxt = words[i + 1]
            gap_ms = nxt["start_ms"] - w["end_ms"]
            if w["word"] == nxt["word"] and gap_ms <= 3000:
                doubled.append({
                    "word": w["word"],
                    "first_ms": w["start_ms"],
                    "second_ms": nxt["start_ms"],
                    "first_f": w["start_f"],
                    "second_f": nxt["start_f"],
                    "gap_ms": gap_ms,
                })
            if (w["word"], nxt["word"]) in BIGRAM_FILLERS and gap_ms <= 600:
                fillers.append({
                    "phrase": f"{w['word']} {nxt['word']}",
                    "start_ms": w["start_ms"],
                    "end_ms": nxt["end_ms"],
                    "start_f": w["start_f"],
                    "end_f": nxt["end_f"],
                })
        if w["word"] in SINGLE_FILLERS:
            fillers.append({
                "phrase": w["word"],
                "start_ms": w["start_ms"],
                "end_ms": w["end_ms"],
                "start_f": w["start_f"],
                "end_f": w["end_f"],
            })
    return doubled, fillers


def find_quiet_runs(
    frame_rms_db: list[float],
    silence_db: float,
    min_pause_ms: float,
) -> tuple[list[dict], list[dict]]:
    min_pause_frames = max(1, math.ceil(min_pause_ms / (1000.0 / FPS)))
    quiet_dips: list[dict] = []
    dead_pauses: list[dict] = []

    n = len(frame_rms_db)
    i = 0
    while i < n:
        if frame_rms_db[i] < silence_db:
            j = i + 1
            while j < n and frame_rms_db[j] < silence_db:
                j += 1
            length = j - i
            entry = {
                "start_f": i,
                "end_f": j,
                "frames": length,
                "duration_ms": round(length * 1000.0 / FPS, 1),
                "min_db": round(min(frame_rms_db[i:j]), 2),
            }
            if length >= min_pause_frames:
                dead_pauses.append(entry)
            else:
                quiet_dips.append(entry)
            i = j
        else:
            i += 1
    return quiet_dips, dead_pauses


def build_draft_cuts(
    frame_rms_db: list[float],
    silence_db: float,
    dead_pauses: list[dict],
    pad_frames: int,
    words: list[dict],
) -> list[dict]:
    n = len(frame_rms_db)
    if n == 0:
        return []

    cut = [False] * n
    for p in dead_pauses:
        for f in range(p["start_f"], p["end_f"]):
            cut[f] = True

    # Trim leading and trailing quiet frames cleanly down to pad_frames
    first_loud = next((f for f, db in enumerate(frame_rms_db) if db >= silence_db), None)
    if first_loud is None:
        return []
    last_loud = max(f for f, db in enumerate(frame_rms_db) if db >= silence_db)
    for f in range(0, first_loud):
        cut[f] = True
    for f in range(last_loud + 1, n):
        cut[f] = True

    raw_segs: list[tuple[int, int]] = []
    i = 0
    while i < n:
        if not cut[i]:
            j = i + 1
            while j < n and not cut[j]:
                j += 1
            raw_segs.append((i, j))
            i = j
        else:
            i += 1

    # Expand by pad_frames (1-2 frame breath buffer) and merge overlapping/touching
    padded: list[list[int]] = []
    pad = max(0, pad_frames)
    for sf, ef in raw_segs:
        ps = max(0, sf - pad)
        pe = min(n, ef + pad)
        if padded and ps <= padded[-1][1]:
            padded[-1][1] = max(padded[-1][1], pe)
        else:
            padded.append([ps, pe])

    draft: list[dict] = []
    for idx, (sf, ef) in enumerate(padded, start=1):
        seg_words = [
            w["raw"]
            for w in words
            if w["end_f"] > sf and w["start_f"] < ef
        ]
        if seg_words:
            snippet = " ".join(seg_words)
            if len(snippet) > 64:
                snippet = snippet[:61].rstrip() + "..."
            purpose = f"Segment {idx}: {snippet}"
        else:
            purpose = f"Segment {idx} ({sf / FPS:.2f}s-{ef / FPS:.2f}s)"
        draft.append({"start_f": sf, "end_f": ef, "purpose": purpose})
    return draft


def run_analysis_mode(args: argparse.Namespace) -> None:
    if not args.source.is_file():
        raise SystemExit(f"Source media not found: {args.source}")

    args.out.mkdir(parents=True, exist_ok=True)
    detected_left, ch_rms = detect_left_only(args.source)
    left_only = args.force_left or detected_left
    print(f"Channel audit: {'left->mono centered' if left_only else 'native mix'} (channel RMS dB: {ch_rms})")

    analysis_wav = args.out / "_analysis_48k.wav"
    extract_mono_48k(args.source, analysis_wav, left_only)
    frame_rms_db = compute_frame_rms_db(analysis_wav)
    total_frames = len(frame_rms_db)
    duration_s = round(total_frames / FPS, 3)

    quiet_dips, dead_pauses = find_quiet_runs(frame_rms_db, args.silence_db, args.min_pause_ms)

    words: list[dict] = []
    doubled_words: list[dict] = []
    fillers: list[dict] = []
    whisper_json: Path | None = None
    if not args.no_whisper:
        whisper_json = run_whisper(analysis_wav, args.out / "source_words", args.model)
        if whisper_json:
            words = parse_whisper_words(whisper_json)
            doubled_words, fillers = detect_doubled_and_fillers(words)

    cuts_draft = build_draft_cuts(frame_rms_db, args.silence_db, dead_pauses, args.pad_frames, words)
    kept_frames = sum(seg["end_f"] - seg["start_f"] for seg in cuts_draft)

    analysis = {
        "source": str(args.source.resolve()),
        "left_only": left_only,
        "channel_rms_db": ch_rms,
        "fps": FPS,
        "sample_rate": SAMPLE_RATE,
        "total_frames": total_frames,
        "duration_s": duration_s,
        "silence_db": args.silence_db,
        "min_pause_ms": args.min_pause_ms,
        "pad_frames": args.pad_frames,
        "quiet_dips": quiet_dips,
        "dead_pauses": dead_pauses,
        "whisper_ran": whisper_json is not None,
        "words_json": str(whisper_json) if whisper_json else None,
        "doubled_words": doubled_words,
        "fillers": fillers,
        "draft_segments_count": len(cuts_draft),
        "draft_kept_frames": kept_frames,
        "draft_kept_s": round(kept_frames / FPS, 3),
        "frame_rms_db": frame_rms_db,
    }

    analysis_path = args.out / "analysis.json"
    draft_path = args.out / "cuts_draft.json"
    analysis_path.write_text(json.dumps(analysis, indent=2) + "\n")
    draft_path.write_text(json.dumps(cuts_draft, indent=2) + "\n")

    print(
        f"Analyzed {total_frames} frames ({duration_s:.2f}s): "
        f"{len(dead_pauses)} dead pauses (>= {args.min_pause_ms:g}ms), "
        f"{len(quiet_dips)} quiet dips, {len(cuts_draft)} draft segments "
        f"({kept_frames / FPS:.2f}s kept)"
    )
    if whisper_json:
        print(
            f"Whisper flags: {len(doubled_words)} suspected doubled words, "
            f"{len(fillers)} fillers (words: {whisper_json.name})"
        )
    print(f"Wrote {analysis_path} and {draft_path}")


def run_join_audit_mode(args: argparse.Namespace) -> None:
    if not args.audit_joins.is_file():
        raise SystemExit(f"cuts_resolved.json not found: {args.audit_joins}")
    if not args.assembled_wav.is_file():
        raise SystemExit(f"Assembled WAV not found: {args.assembled_wav}")

    args.out.mkdir(parents=True, exist_ok=True)
    joins_dir = args.out / "joins"
    joins_dir.mkdir(parents=True, exist_ok=True)

    resolved = json.loads(args.audit_joins.read_text())
    segments = resolved.get("segments", [])
    mono_wav = joins_dir / "_assembled_48k_mono.wav"
    extract_mono_48k(args.assembled_wav, mono_wav, left_only=False)
    frame_rms_db = compute_frame_rms_db(mono_wav)
    total_dur_s = len(frame_rms_db) / FPS

    whisper_available = (not args.no_whisper) and args.model.is_file() and bool(shutil.which("whisper-cli"))
    seams_report: list[dict] = []
    flagged_count = 0

    for i in range(len(segments) - 1):
        seg_a = segments[i]
        seg_b = segments[i + 1]
        seam_f = int(seg_a["out_f"][1])
        seam_s = seam_f / FPS
        win_start = max(0.0, seam_s - 1.0)
        win_end = min(total_dur_s, seam_s + 1.0)
        win_dur = max(0.1, win_end - win_start)

        seam_wav = joins_dir / f"seam_{i + 1:02d}.wav"
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-ss", f"{win_start:.4f}", "-t", f"{win_dur:.4f}",
                "-i", str(args.assembled_wav),
                "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(seam_wav),
            ],
            check=True,
        )

        # Inspect RMS on frames immediately before/after the splice
        f_prev = max(0, min(len(frame_rms_db) - 1, seam_f - 1))
        f_next = max(0, min(len(frame_rms_db) - 1, seam_f))
        rms_prev = frame_rms_db[f_prev] if frame_rms_db else -120.0
        rms_next = frame_rms_db[f_next] if frame_rms_db else -120.0

        flags: list[str] = []
        doubled: list[dict] = []
        clipped_suspects: list[dict] = []
        transcript = ""

        if rms_prev > -18.0 and rms_next > -18.0:
            flags.append("hot_seam_no_quiet_dip")

        if whisper_available:
            seam_prefix = joins_dir / f"seam_{i + 1:02d}_words"
            subprocess.run(
                [
                    "whisper-cli", "-ng", "-m", str(args.model), "-l", "en",
                    "-f", str(seam_wav), "-ojf", "-of", str(seam_prefix),
                    "-sow", "-ml", "1", "-np",
                ],
                check=True,
            )
            seam_json = seam_prefix.with_suffix(".json")
            if seam_json.is_file():
                words = parse_whisper_words(seam_json)
                transcript = " ".join(w["raw"] for w in words)
                doubled, _ = detect_doubled_and_fillers(words)
                if doubled:
                    flags.append("doubled_word")
                seam_rel_ms = (seam_s - win_start) * 1000.0
                for w in words:
                    dist_ms = min(abs(w["start_ms"] - seam_rel_ms), abs(w["end_ms"] - seam_rel_ms))
                    if dist_ms <= 300.0 and (
                        (len(w["word"]) <= 2 and w["word"] not in VALID_SHORT_WORDS)
                        or w["raw"].endswith("-")
                        or w["raw"].startswith("-")
                    ):
                        clipped_suspects.append(w)
                if clipped_suspects:
                    flags.append("possible_clipped_word")

        ok = len(flags) == 0
        if not ok:
            flagged_count += 1
        seams_report.append({
            "seam_index": i + 1,
            "between_segments": [seg_a.get("index", i), seg_b.get("index", i + 1)],
            "out_frame": seam_f,
            "time_s": round(seam_s, 3),
            "window_start_s": round(win_start, 3),
            "window_end_s": round(win_end, 3),
            "wav_path": str(seam_wav),
            "seam_rms_db": {"before": rms_prev, "after": rms_next},
            "transcript": transcript,
            "doubled_words": doubled,
            "clipped_suspects": clipped_suspects,
            "flags": flags,
            "ok": ok,
        })

    audit = {
        "cuts_resolved": str(args.audit_joins.resolve()),
        "assembled_wav": str(args.assembled_wav.resolve()),
        "seam_count": len(seams_report),
        "whisper_ran": whisper_available,
        "flagged_count": flagged_count,
        "seams": seams_report,
    }
    out_json = args.out / "joins_audit.json"
    out_json.write_text(json.dumps(audit, indent=2) + "\n")
    print(f"Audited {len(seams_report)} splice seams ({flagged_count} flagged) -> {out_json}")
    for s in seams_report:
        status = "OK" if s["ok"] else "FLAG:" + ",".join(s["flags"])
        print(f"  Seam {s['seam_index']:02d} @ {s['time_s']:.3f}s (f={s['out_frame']}): [{status}] {s['transcript']!r}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, help="Input camera/audio media for dip analysis & draft cuts")
    p.add_argument("--out", type=Path, required=True, help="Output directory")
    p.add_argument("--silence-db", type=float, default=-40.0, help="Quiet dip threshold in dBFS (default -40.0)")
    p.add_argument("--min-pause-ms", type=float, default=200.0, help="Dead pause minimum duration in ms (default 200)")
    p.add_argument("--pad-frames", type=int, default=1, help="Breath buffer frames kept around cuts (default 1)")
    p.add_argument("--force-left", action="store_true", help="Force left-channel wireless mic centering")
    p.add_argument("--no-whisper", action="store_true", help="Skip Whisper medium.en analysis")
    p.add_argument(
        "--model",
        type=Path,
        default=Path(os.getenv(
            "WHISPER_MODEL",
            str(Path.home() / ".cache/hyperframes/whisper/models/ggml-medium.en.bin"),
        )),
    )
    p.add_argument("--audit-joins", type=Path, help="Join-audit mode: path to cuts_resolved.json")
    p.add_argument("--assembled-wav", type=Path, help="Join-audit mode: path to assembled voice_raw.wav")
    args = p.parse_args()

    if args.audit_joins:
        if not args.assembled_wav:
            p.error("--audit-joins requires --assembled-wav")
        run_join_audit_mode(args)
    elif args.source:
        run_analysis_mode(args)
    else:
        p.error("Specify either --source <media> (analysis mode) or --audit-joins <cuts_resolved.json> --assembled-wav <voice_raw.wav>")


if __name__ == "__main__":
    main()
