#!/usr/bin/env python3
"""Generate kinetic pill captions.js from Whisper -ojf word timestamps and optional storyboard."""
import argparse
import json
from pathlib import Path
import re
from typing import Optional

FPS = 30

STOPWORDS = {
    "a", "about", "after", "all", "am", "an", "and", "any", "are", "as", "at",
    "be", "been", "being", "but", "by", "can", "could", "did", "do", "does",
    "doing", "down", "for", "from", "get", "gets", "go", "going", "got", "had",
    "has", "have", "he", "her", "here", "hers", "him", "his", "how", "i", "if",
    "in", "into", "is", "it", "its", "it's", "just", "like", "make", "me",
    "more", "my", "no", "not", "now", "of", "off", "on", "one", "only", "or",
    "our", "out", "over", "really", "so", "some", "than", "that", "that's",
    "the", "their", "them", "then", "there", "these", "they", "this", "those",
    "to", "too", "uh", "um", "up", "us", "very", "was", "we", "were", "what",
    "when", "where", "which", "who", "why", "will", "with", "would", "you",
    "you're", "your", "yours",
}

SPLIT_BEATS = {"hero", "workspace", "prompt", "checklist", "broll"}
CENTER_BEATS = {"spotlight", "connector", "reaction", "metrics_receipt", "takeaway"}
SPECIAL_TOKEN_RE = re.compile(r"^(\[.*\]|\(.*\)|<\|.*\|>)$")


def parse_timestamp_ms(ts: str) -> int:
    """Parse HH:MM:SS,mmm or HH:MM:SS.mmm to milliseconds."""
    m = re.match(r"^\s*(\d+):(\d+):(\d+)[,.](\d+)\s*$", ts)
    if not m:
        return 0
    hh, mm, ss, ms = int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4))
    return ((hh * 3600 + mm * 60 + ss) * 1000) + ms


def extract_offsets_ms(item: dict) -> tuple[int, int]:
    offsets = item.get("offsets")
    if isinstance(offsets, dict) and "from" in offsets and "to" in offsets:
        return int(offsets["from"]), int(offsets["to"])
    ts = item.get("timestamps")
    if isinstance(ts, dict) and "from" in ts and "to" in ts:
        return parse_timestamp_ms(str(ts["from"])), parse_timestamp_ms(str(ts["to"]))
    if "start_ms" in item and "end_ms" in item:
        return int(item["start_ms"]), int(item["end_ms"])
    if "start" in item and "end" in item:
        return int(round(float(item["start"]) * 1000)), int(round(float(item["end"]) * 1000))
    return 0, 0


def clean_word_text(raw: str) -> str:
    txt = raw.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt


def is_special(raw: str) -> bool:
    s = raw.strip()
    return (not s) or bool(SPECIAL_TOKEN_RE.match(s))


def parse_whisper_words(data: object) -> list[dict]:
    """Parse whisper-cli -ojf JSON (or simple word list) into [{text, start_ms, end_ms}]."""
    words: list[dict] = []

    if isinstance(data, list):
        raw_items = data
    elif isinstance(data, dict) and isinstance(data.get("words"), list):
        raw_items = data["words"]
    elif isinstance(data, dict) and isinstance(data.get("transcription"), list):
        raw_items = None
    else:
        raise SystemExit("Unsupported words JSON format: expected whisper-cli -ojf 'transcription' array.")

    if raw_items is not None:
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            txt = clean_word_text(str(item.get("word", item.get("text", ""))))
            if is_special(txt):
                continue
            st, en = extract_offsets_ms(item)
            if en <= st:
                en = st + 100
            words.append({"text": txt, "start_ms": st, "end_ms": en})
        return words

    assert isinstance(data, dict)
    for seg in data["transcription"]:
        if not isinstance(seg, dict):
            continue
        seg_text = str(seg.get("text", ""))
        if is_special(seg_text):
            continue
        seg_st, seg_en = extract_offsets_ms(seg)

        tokens = seg.get("tokens")
        usable_tokens = []
        if isinstance(tokens, list):
            for tok in tokens:
                if not isinstance(tok, dict):
                    continue
                raw_t = str(tok.get("text", ""))
                if is_special(raw_t):
                    continue
                t_st, t_en = extract_offsets_ms(tok)
                usable_tokens.append((raw_t, t_st, t_en))

        has_tok_times = any(t_en > t_st for _, t_st, t_en in usable_tokens)
        if usable_tokens and has_tok_times:
            seg_words: list[dict] = []
            for raw_t, t_st, t_en in usable_tokens:
                starts_new = raw_t[0].isspace() or not seg_words
                piece = clean_word_text(raw_t)
                if not piece:
                    continue
                if t_st == 0 and t_en == 0 and seg_en > seg_st:
                    t_st, t_en = seg_st, seg_en
                if starts_new:
                    seg_words.append({"text": piece, "start_ms": t_st, "end_ms": max(t_st + 34, t_en)})
                else:
                    # Merge subword continuation or trailing punctuation onto previous word
                    seg_words[-1]["text"] += piece
                    seg_words[-1]["end_ms"] = max(seg_words[-1]["end_ms"], t_en)
            words.extend(seg_words)
        else:
            cleaned = clean_word_text(seg_text)
            if not cleaned:
                continue
            parts = cleaned.split()
            if len(parts) == 1:
                words.append({"text": parts[0], "start_ms": seg_st, "end_ms": max(seg_st + 34, seg_en)})
            else:
                dur = max(100, seg_en - seg_st)
                step = dur / len(parts)
                for idx, part in enumerate(parts):
                    st = int(round(seg_st + idx * step))
                    en = int(round(seg_st + (idx + 1) * step))
                    words.append({"text": part, "start_ms": st, "end_ms": max(st + 34, en)})

    # Filter stray punctuation-only artifacts by merging onto previous word
    merged: list[dict] = []
    for w in words:
        if re.fullmatch(r"[,.;:!?—\-]+", w["text"]):
            if merged:
                merged[-1]["text"] += w["text"]
                merged[-1]["end_ms"] = max(merged[-1]["end_ms"], w["end_ms"])
            continue
        merged.append(w)

    merged.sort(key=lambda x: (x["start_ms"], x["end_ms"]))
    return merged


def _beat_frame(b: dict, f_key: str, frame_key: str, s_key: str, default: int = 0) -> int:
    if f_key in b and b[f_key] is not None:
        return int(b[f_key])
    if frame_key in b and b[frame_key] is not None:
        return int(b[frame_key])
    if s_key in b and b[s_key] is not None:
        return int(round(float(b[s_key]) * FPS))
    return default


def parse_storyboard_beats(sb: Optional[dict]) -> tuple[list[dict], Optional[int], Optional[str]]:
    if not sb:
        return [], None, None
    beats = sb.get("beats") if isinstance(sb.get("beats"), list) else []
    mode = sb.get("mode") if isinstance(sb.get("mode"), str) else None

    cutoff_f: Optional[int] = None
    for b in beats:
        if isinstance(b, dict) and b.get("type") == "endcard":
            if any(k in b for k in ("start_f", "start_frame", "start_s")):
                cutoff_f = _beat_frame(b, "start_f", "start_frame", "start_s")
                break
    if cutoff_f is None and "total_frames" in sb:
        total_f = int(sb["total_frames"])
        ec_f = int(sb.get("end_card_frames", 120))
        cutoff_f = max(0, total_f - ec_f)

    return beats, cutoff_f, mode


def beat_boundary_frames(beats: list[dict]) -> set[int]:
    bounds: set[int] = set()
    for b in beats:
        if isinstance(b, dict) and any(k in b for k in ("start_f", "start_frame", "start_s")):
            bounds.add(_beat_frame(b, "start_f", "start_frame", "start_s"))
    return bounds


def slot_for_cue(sf: int, ef: int, beats: list[dict], mode: str) -> str:
    mid = (sf + ef) / 2.0
    matched: Optional[dict] = None
    best_overlap = -1
    for b in beats:
        if not isinstance(b, dict):
            continue
        b_st = _beat_frame(b, "start_f", "start_frame", "start_s", 0)
        b_en = _beat_frame(b, "end_f", "end_frame", "end_s", b_st)
        if b.get("type") == "endcard":
            continue
        if b_st <= mid <= b_en:
            matched = b
            break
        overlap = min(ef, b_en) - max(sf, b_st)
        if overlap > best_overlap and overlap > 0:
            best_overlap = overlap
            matched = b

    if matched:
        explicit = matched.get("caption_slot")
        if explicit in {"mid", "below", "full"}:
            return explicit
        btype = str(matched.get("type", "")).lower()
        if btype == "fullcam":
            return "full"
        if mode == "faceless":
            return "below"
        if "pip" in matched:
            return "mid" if matched["pip"] else "below"
        layout = str(matched.get("layout", "")).lower()
        if layout == "full":
            return "full"
        if layout == "split":
            return "mid"
        if layout == "center":
            return "below"
        if btype in SPLIT_BEATS:
            return "mid"
        if btype in CENTER_BEATS:
            return "below"
        if btype == "broll":
            return "below"

    return "below" if mode == "faceless" else "mid"


def choose_pill(text: str) -> Optional[str]:
    tokens = text.split()
    if not tokens:
        return None
    best_word: Optional[str] = None
    best_score = -1.0
    n = len(tokens)
    for idx, raw_tok in enumerate(tokens):
        clean = re.sub(r"^[^\w$#%]+|[^\w%+$]+$", "", raw_tok)
        if not clean or len(clean) < 2:
            continue
        low = clean.lower()
        if low in STOPWORDS:
            continue
        if clean not in text:
            continue
        score = float(min(len(clean), 12)) * 0.6
        if re.search(r"[\d$%]", clean):
            score += 5.0
        if idx > 0 and clean[0].isupper():
            score += 3.0
        elif clean.isupper() and len(clean) >= 2:
            score += 3.5
        # Slight boost for punchline words later in the phrase
        score += (idx / max(1, n - 1)) * 1.2
        if score > best_score:
            best_score = score
            best_word = clean
    return best_word


def group_words_into_cues(
    words: list[dict],
    max_words: int,
    max_chars: int,
    beat_bounds: set[int],
    pause_ms: int = 320,
) -> list[dict]:
    cues: list[dict] = []
    cur: list[dict] = []

    def flush() -> None:
        if not cur:
            return
        text = " ".join(w["text"] for w in cur)
        sf = int(round(cur[0]["start_ms"] * FPS / 1000.0))
        ef = int(round(cur[-1]["end_ms"] * FPS / 1000.0))
        cues.append({"sf": sf, "ef": max(sf + 1, ef), "text": text})
        cur.clear()

    for w in words:
        if not cur:
            cur.append(w)
            continue

        prev = cur[-1]
        gap = w["start_ms"] - prev["end_ms"]
        prev_txt = prev["text"]
        w_sf = int(round(w["start_ms"] * FPS / 1000.0))
        near_beat = any(abs(w_sf - b) <= 2 for b in beat_bounds)

        candidate_len = sum(len(x["text"]) for x in cur) + len(cur) + len(w["text"])

        should_break = False
        if len(cur) >= max_words:
            should_break = True
        elif candidate_len > max_chars:
            should_break = True
        elif gap >= pause_ms:
            should_break = True
        elif prev_txt.endswith((".", "!", "?", ";", ":", "—")):
            should_break = True
        elif prev_txt.endswith(",") and len(cur) >= 2:
            should_break = True
        elif near_beat and len(cur) >= 2:
            should_break = True

        if should_break:
            flush()
        cur.append(w)

    flush()
    return cues


def finalize_cues(
    raw_cues: list[dict],
    beats: list[dict],
    mode: str,
    cutoff_f: Optional[int],
) -> list[list]:
    """Clamp to end-card boundary, assign slots + pills, and guarantee zero frame overlaps."""
    prepared: list[dict] = []
    for i, c in enumerate(raw_cues):
        sf = max(0, int(c["sf"]))
        ef = max(sf + 1, int(c["ef"]))
        # Hold cue up to 4 frames past last spoken phoneme for legibility,
        # without crossing the next cue or end-card start.
        next_sf = int(raw_cues[i + 1]["sf"]) if i + 1 < len(raw_cues) else None
        ef_pad = ef + 4
        if next_sf is not None:
            ef_pad = min(ef_pad, max(ef, next_sf))
        ef = ef_pad

        if cutoff_f is not None:
            if sf >= cutoff_f:
                continue
            ef = min(ef, cutoff_f)
        if ef <= sf:
            continue
        prepared.append({"sf": sf, "ef": ef, "text": c["text"]})

    # Strictly enforce non-overlapping sorted ranges
    prepared.sort(key=lambda x: (x["sf"], x["ef"]))
    cleaned: list[dict] = []
    for item in prepared:
        if cleaned and item["sf"] < cleaned[-1]["ef"]:
            # Clamp previous cue end to current start if it still has >= 1 frame
            if item["sf"] > cleaned[-1]["sf"]:
                cleaned[-1]["ef"] = item["sf"]
            else:
                item["sf"] = cleaned[-1]["ef"]
                if item["ef"] <= item["sf"]:
                    continue
        if cutoff_f is not None and item["ef"] > cutoff_f:
            item["ef"] = cutoff_f
        if item["ef"] <= item["sf"]:
            continue
        cleaned.append(item)

    # Final assertion: zero overlaps and strictly < cutoff_f
    for i in range(1, len(cleaned)):
        if cleaned[i]["sf"] < cleaned[i - 1]["ef"]:
            raise RuntimeError(
                f"Internal overlap error: {cleaned[i-1]} vs {cleaned[i]}"
            )

    rows: list[list] = []
    for item in cleaned:
        slot = slot_for_cue(item["sf"], item["ef"], beats, mode)
        pill = choose_pill(item["text"])
        rows.append([item["sf"], item["ef"], slot, item["text"], pill])
    return rows


def render_captions_js(rows: list[list]) -> str:
    cue_lines = []
    for sf, ef, slot, text, pill in rows:
        pill_js = "null" if pill is None else json.dumps(pill, ensure_ascii=False)
        cue_lines.append(
            f"  [{sf:>4d}, {ef:>4d}, {json.dumps(slot):<7s}, {json.dumps(text, ensure_ascii=False)}, {pill_js}],"
        )
    cues_body = "\n".join(cue_lines)
    return f"""// Frame-exact kinetic pill cues generated from voice_words.json (30 fps)
// Format: [startFrame, endFrame, slot ('mid'|'below'|'full'), text, pillWordOrNull]
const cues = [
{cues_body}
];

function addCaptions(timeline, container, duration, fps = 30) {{
  cues.forEach(([sf, ef, slot, text, accent]) => {{
    const start = sf / fps;
    const end = Math.min(duration, ef / fps);
    if (start >= duration) return;
    if (start < 0 || end <= start) throw Error(`Invalid caption range: ${{sf}}..${{ef}}`);

    const line = document.createElement('div');
    line.className = `cap-line slot-${{slot}}`;

    const host = document.createElement('span');
    if (slot === 'full') host.className = 'cap-bg';

    const pos = accent ? text.indexOf(accent) : -1;
    if (pos < 0) {{
      host.textContent = text;
    }} else {{
      const pill = document.createElement('span');
      pill.className = 'cap-pill';
      pill.textContent = accent;
      host.append(text.slice(0, pos), pill, text.slice(pos + accent.length));
    }}
    line.append(host);
    container.append(line);

    timeline.set(line, {{ visibility: 'visible', opacity: 1 }}, start)
      .from(line, {{ y: 12, scale: 0.96, duration: Math.min(0.10, end - start), ease: 'power2.out' }}, start)
      .set(line, {{ visibility: 'hidden', opacity: 0 }}, end);
  }});
}}
"""


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--words", type=Path, required=True, help="Whisper -ojf voice_words.json")
    p.add_argument("--out", type=Path, required=True, help="Output captions.js path")
    p.add_argument("--storyboard", type=Path, help="Optional storyboard.json for layout slots & end-card cutoff")
    p.add_argument("--mode", choices=["cutout", "raw-pip", "faceless"], help="Presenter mode (overrides storyboard default)")
    p.add_argument("--max-words", type=int, default=5, help="Maximum words per caption cue (default 5)")
    p.add_argument("--max-chars", type=int, default=34, help="Maximum characters per caption cue (default 34)")
    p.add_argument("--end-card-sec", type=float, default=4.0, help="End-card seconds when computing cutoff (default 4.0)")
    args = p.parse_args()

    if not args.words.is_file():
        raise SystemExit(f"Words file not found: {args.words}")
    if args.max_words < 1 or args.max_chars < 6:
        raise SystemExit("--max-words must be >= 1 and --max-chars >= 6.")
    if args.end_card_sec < 0:
        raise SystemExit("--end-card-sec must be >= 0.")

    words_data = json.loads(args.words.read_text(encoding="utf-8"))
    words = parse_whisper_words(words_data)
    if not words:
        raise SystemExit(f"No spoken words found in {args.words}")

    sb_data = None
    if args.storyboard:
        if not args.storyboard.is_file():
            raise SystemExit(f"Storyboard not found: {args.storyboard}")
        sb_data = json.loads(args.storyboard.read_text(encoding="utf-8"))

    beats, sb_cutoff, sb_mode = parse_storyboard_beats(sb_data)
    mode = args.mode or sb_mode or "cutout"

    # Determine end-card frame cutoff without erroneously cropping standalone voice-only transcripts
    cutoff_f: Optional[int] = sb_cutoff
    if cutoff_f is None and sb_data and "total_frames" in sb_data:
        cutoff_f = max(0, int(sb_data["total_frames"]) - int(round(args.end_card_sec * FPS)))
    if cutoff_f is None:
        cuts_resolved = args.words.resolve().parent / "cuts_resolved.json"
        if cuts_resolved.is_file():
            try:
                cr = json.loads(cuts_resolved.read_text(encoding="utf-8"))
                if "voice_frames" in cr:
                    cutoff_f = int(cr["voice_frames"])
                elif "total_frames" in cr:
                    ec_f = int(cr.get("end_card_frames", round(args.end_card_sec * FPS)))
                    cutoff_f = max(0, int(cr["total_frames"]) - ec_f)
            except (json.JSONDecodeError, ValueError):
                pass

    raw_cues = group_words_into_cues(
        words,
        max_words=args.max_words,
        max_chars=args.max_chars,
        beat_bounds=beat_boundary_frames(beats),
    )
    rows = finalize_cues(raw_cues, beats=beats, mode=mode, cutoff_f=cutoff_f)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(render_captions_js(rows), encoding="utf-8")

    last_ef = rows[-1][1] if rows else 0
    cutoff_desc = str(cutoff_f) if cutoff_f is not None else "unbounded"
    print(
        f"Generated {args.out} ({len(rows)} cues, frames 0..{last_ef}, cutoff={cutoff_desc}, mode={mode})"
    )


if __name__ == "__main__":
    main()
