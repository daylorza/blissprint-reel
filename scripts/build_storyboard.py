"""Compile a declarative v1 storyboard.json into a clean, editable Blissprint Reel project."""
from __future__ import annotations

import argparse
import html
import json
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import color_tokens

ROOT_DIR = SCRIPTS_DIR.parent
TEMPLATES_DIR = ROOT_DIR / "templates"
ASSETS_DIR = ROOT_DIR / "assets"

BEAT_TYPES = (
    "hero",
    "spotlight",
    "workspace",
    "connector",
    "prompt",
    "reaction",
    "metrics_receipt",
    "checklist",
    "broll",
    "fullcam",
    "takeaway",
    "endcard",
)

DEFAULT_ID_PREFIX = {
    "hero": "s1",
    "spotlight": "s2",
    "workspace": "s3",
    "connector": "s4",
    "prompt": "s5",
    "reaction": "s6",
    "metrics_receipt": "s7",
    "checklist": "s8",
    "broll": "s9",
    "fullcam": "fullcam-wrap",
    "takeaway": "takeaway-wrap",
    "endcard": "endcard-wrap",
}

DEFAULT_BEAT_LAYOUT = {
    "hero": "split",
    "spotlight": "center",
    "workspace": "split",
    "connector": "center",
    "prompt": "split",
    "reaction": "center",
    "metrics_receipt": "center",
    "checklist": "split",
    "broll": "split",
    "fullcam": "full",
    "takeaway": "full",
    "endcard": "full",
}

DEFAULT_BEAT_SFX = {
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

VALID_SFX_SOUNDS = ("click", "pop", "whoosh", "chime")
VALID_SLOTS = ("mid", "below", "full")


def _esc(val: Any) -> str:
    return html.escape("" if val is None else str(val), quote=True)


def _probe_image_dims(path: Path) -> tuple[int, int] | None:
    if not path.is_file():
        return None
    try:
        out = subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=width,height",
                "-of",
                "json",
                str(path),
            ],
            stderr=subprocess.DEVNULL,
        )
        streams = json.loads(out).get("streams", [])
        if streams and streams[0].get("width") and streams[0].get("height"):
            return int(streams[0]["width"]), int(streams[0]["height"])
    except Exception:
        return None
    return None


def _probe_audio_duration(path: Path) -> float | None:
    if not path.is_file():
        return None
    try:
        out = subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration:stream=duration",
                "-select_streams",
                "a:0",
                "-of",
                "json",
                str(path),
            ],
            stderr=subprocess.DEVNULL,
        )
        data = json.loads(out)
        streams = data.get("streams") or []
        if streams and streams[0].get("duration") not in (None, "N/A"):
            return float(streams[0]["duration"])
        fmt = data.get("format") or {}
        if fmt.get("duration") not in (None, "N/A"):
            return float(fmt["duration"])
    except Exception:
        return None
    return None


def _resolve_asset(
    raw_ref: str | None,
    project_dir: Path,
    base_dir: Path | None,
) -> str | None:
    """Resolve an asset reference into a local filename inside project_dir, copying if external."""
    if not raw_ref:
        return None
    ref = str(raw_ref).strip()
    if not ref:
        return None
    if ref.startswith(("http://", "https://", "data:")):
        return ref

    src = Path(ref)
    if not src.is_absolute():
        direct_in_proj = project_dir / src
        if direct_in_proj.is_file():
            return ref

    candidates: list[Path] = []
    if src.is_absolute():
        candidates.append(src)
    else:
        if base_dir is not None:
            candidates.append((base_dir / src).resolve())
        candidates.append(src.resolve())

    for cand in candidates:
        if cand.is_file():
            dst = project_dir / cand.name
            if cand.resolve() != dst.resolve():
                shutil.copyfile(cand, dst)
            return cand.name

    # Fall back to basename if already copied or to be supplied later
    return src.name if src.is_absolute() else ref


def _beat_frames(beat: dict[str, Any]) -> tuple[int, int]:
    sf = beat.get("start_f", beat.get("start_frame"))
    ef = beat.get("end_f", beat.get("end_frame"))
    if sf is None or ef is None:
        raise ValueError(f"Beat {beat.get('type', '?')!r} requires start_f and end_f.")
    sf_i, ef_i = int(sf), int(ef)
    if sf_i < 0 or ef_i <= sf_i:
        raise ValueError(f"Invalid beat frame range [{sf_i}, {ef_i}) on beat {beat.get('type', '?')!r}.")
    return sf_i, ef_i


def _normalize_spotlight(beat: dict[str, Any], img_local: str | None, project_dir: Path) -> dict[str, Any]:
    """Support both flat spotlight beat fields and prep_assets.py spotlight JSON dicts."""
    sp = beat.get("spotlight") if isinstance(beat.get("spotlight"), dict) else {}

    width = int(beat.get("width") or sp.get("card_width") or sp.get("zoom_width") or 952)
    height = beat.get("height") or sp.get("height") or sp.get("zoom_height")
    if height is None and img_local:
        dims = _probe_image_dims(project_dir / img_local)
        if dims and dims[0] > 0:
            height = round(width * dims[1] / dims[0])
    height = int(height or 595)

    box = (
        beat.get("box")
        or beat.get("focus")
        or beat.get("focus_ring")
        or sp.get("focus_ring")
        or sp.get("box")
        or {"left": 75.0, "top": 13.0, "width": 10.0, "height": 6.0}
    )
    left = float(box.get("left", box.get("x", 75.0)))
    top = float(box.get("top", box.get("y", 13.0)))
    bw = float(box.get("width", box.get("w", 10.0)))
    bh = float(box.get("height", box.get("h", 6.0)))

    cx = left + bw / 2.0
    cy = top + bh / 2.0
    vig = beat.get("vignette") or beat.get("dim") or sp.get("vignette") or sp.get("dim") or {}
    vcx = float(vig.get("cx", cx))
    vcy = float(vig.get("cy", cy))
    vrx = float(vig.get("rx", max(14.0, bw * 1.8)))
    vry = float(vig.get("ry", max(10.0, bh * 1.9)))

    origin = beat.get("origin") or beat.get("transform_origin") or sp.get("transform_origin")
    if not origin:
        ox = max(5.0, min(95.0, cx + (4.0 if cx >= 50.0 else -4.0)))
        oy = max(5.0, min(95.0, cy + (3.0 if cy >= 50.0 else -3.0)))
        origin = f"{ox:.1f}% {oy:.1f}%"

    scale = float(beat.get("scale", sp.get("scale", 2.2)))
    zoom_delay_f = int(beat.get("zoom_delay_f", 10))
    return {
        "width": width,
        "height": height,
        "left": left,
        "top": top,
        "bw": bw,
        "bh": bh,
        "vcx": vcx,
        "vcy": vcy,
        "vrx": vrx,
        "vry": vry,
        "origin": str(origin),
        "scale": scale,
        "zoom_delay_f": zoom_delay_f,
    }


def _render_headline_with_highlight(text: str, highlight: str | None) -> str:
    if not highlight:
        return _esc(text)
    pos = text.find(highlight)
    if pos < 0:
        return _esc(text)
    before = _esc(text[:pos])
    mid = _esc(text[pos : pos + len(highlight)])
    after = _esc(text[pos + len(highlight) :])
    return f'{before}<span class="cap-pill">{mid}</span>{after}'


def _render_figma_handles() -> str:
    return (
        '      <span class="h tl"></span><span class="h tr"></span>\n'
        '      <span class="h bl"></span><span class="h br"></span>'
    )


def _extract_sfx_cues(sb: dict[str, Any], beats: list[dict[str, Any]]) -> list[dict[str, Any]]:
    sfx_cfg = sb.get("sfx", {})
    if isinstance(sfx_cfg, bool):
        enabled = sfx_cfg
        default_vol = 0.11
    elif isinstance(sfx_cfg, dict):
        enabled = bool(sfx_cfg.get("enabled", True))
        default_vol = float(sfx_cfg.get("volume", 0.11))
    else:
        enabled = True
        default_vol = 0.11

    if not enabled:
        return []

    cues: list[dict[str, Any]] = []
    seen_frames: set[int] = set()
    for idx, beat in enumerate(beats):
        sf, _ = _beat_frames(beat)
        btype = beat["type"]
        override = beat.get("sfx")
        if override is False or override == "none":
            continue

        # Never trigger a default transition click at frame 0 unless explicitly requested
        if idx == 0 and sf == 0 and override is None:
            continue

        sound: str | None = None
        vol = default_vol
        frame = sf

        if isinstance(override, dict):
            if override.get("enabled") is False:
                continue
            sound = override.get("sound") or DEFAULT_BEAT_SFX.get(btype, "click")
            vol = float(override.get("volume", default_vol))
            frame = int(override.get("frame", sf))
        elif isinstance(override, str):
            sound = override
        else:
            sound = DEFAULT_BEAT_SFX.get(btype)

        if sound not in VALID_SFX_SOUNDS:
            continue
        if frame in seen_frames:
            continue
        seen_frames.add(frame)
        cues.append({"frame": frame, "sound": sound, "volume": round(vol, 4)})

    cues.sort(key=lambda item: item["frame"])
    return cues


def _render_captions_js(captions: list[Any], fps: int) -> str:
    rows: list[str] = []
    for item in captions:
        if isinstance(item, (list, tuple)) and len(item) >= 4:
            sf = int(item[0])
            ef = int(item[1])
            slot = str(item[2])
            text = str(item[3])
            pill = item[4] if len(item) > 4 else None
        elif isinstance(item, dict):
            sf = int(item.get("start_f", item.get("start_frame", 0)))
            ef = int(item.get("end_f", item.get("end_frame", 0)))
            slot = str(item.get("slot", "mid"))
            text = str(item.get("text", ""))
            pill = item.get("pill", item.get("accent"))
        else:
            raise ValueError(f"Unsupported caption entry: {item!r}")

        if slot not in VALID_SLOTS:
            raise ValueError(f"Invalid caption slot {slot!r}; expected one of {VALID_SLOTS}")
        if ef <= sf:
            raise ValueError(f"Invalid caption frame range [{sf}, {ef})")
        pill_js = "null" if not pill else json.dumps(str(pill))
        rows.append(
            f"  [{sf}, {ef}, {json.dumps(slot)}, {json.dumps(text)}, {pill_js}],"
        )

    body = "\n".join(rows)
    return (
        f"// Generated by build_storyboard.py ({fps} fps)\n"
        "// Format: [startFrame, endFrame, slot ('mid'|'below'|'full'), text, pillWordOrNull]\n"
        "const cues = [\n"
        f"{body}\n"
        "];\n\n"
        f"function addCaptions(timeline, container, duration, fps = {fps}) {{\n"
        "  if (!Array.isArray(cues) || !container) return;\n"
        "  cues.forEach(([sf, ef, slot, text, accent]) => {\n"
        "    const start = sf / fps;\n"
        "    const end = Math.min(duration, ef / fps);\n"
        "    if (start >= duration) return;\n"
        "    if (start < 0 || end <= start) throw Error(`Invalid caption range: ${sf}..${ef}`);\n\n"
        "    const line = document.createElement('div');\n"
        "    line.className = `cap-line slot-${slot}`;\n\n"
        "    const host = document.createElement('span');\n"
        "    if (slot === 'full') host.className = 'cap-bg';\n\n"
        "    const pos = accent ? text.indexOf(accent) : -1;\n"
        "    if (pos < 0) {\n"
        "      host.textContent = text;\n"
        "    } else {\n"
        "      const pill = document.createElement('span');\n"
        "      pill.className = 'cap-pill';\n"
        "      pill.textContent = accent;\n"
        "      host.append(text.slice(0, pos), pill, text.slice(pos + accent.length));\n"
        "    }\n"
        "    line.append(host);\n"
        "    container.append(line);\n\n"
        "    timeline.set(line, { visibility: 'visible', opacity: 1 }, start)\n"
        "      .from(line, { y: 12, scale: 0.96, duration: Math.min(0.10, end - start), ease: 'power2.out' }, start)\n"
        "      .set(line, { visibility: 'hidden', opacity: 0 }, end);\n"
        "  });\n"
        "}\n"
    )


def compile_storyboard(
    storyboard: Path | dict[str, Any],
    project_dir: Path,
    emit_sfx: Path | None = None,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compile a v1 storyboard into index.html, themed window.css, optional captions.js and sfx.json."""
    base_dir: Path | None = None
    if isinstance(storyboard, Path):
        base_dir = storyboard.resolve().parent
        sb = json.loads(storyboard.read_text(encoding="utf-8"))
    elif isinstance(storyboard, str):
        p = Path(storyboard)
        base_dir = p.resolve().parent
        sb = json.loads(p.read_text(encoding="utf-8"))
    else:
        sb = json.loads(json.dumps(storyboard))

    overrides = overrides or {}
    version = sb.get("version", 1)
    if version != 1:
        raise ValueError(f"Unsupported storyboard version {version!r}; expected 1.")

    project_dir = Path(project_dir)
    project_dir.mkdir(parents=True, exist_ok=True)

    # Ensure core local assets exist in project_dir
    for asset in [ASSETS_DIR / "gsap.min.js", *(ASSETS_DIR / "fonts").glob("*.woff2")]:
        dst = project_dir / asset.name
        if not dst.exists():
            shutil.copyfile(asset, dst)

    title = str(overrides.get("title") or sb.get("title") or "Blissprint Reel")
    preset = str(overrides.get("preset") or sb.get("preset") or "tight")
    if preset not in ("tight", "deep"):
        raise ValueError(f"Invalid preset {preset!r}; expected 'tight' or 'deep'.")

    theme = str(overrides.get("theme") or sb.get("theme") or "light")
    if theme not in color_tokens.THEMES:
        raise ValueError(f"Invalid theme {theme!r}; expected one of {color_tokens.THEMES}.")

    accent = color_tokens.normalize_hex(str(overrides.get("accent") or sb.get("accent") or color_tokens.DEFAULT_ACCENT))
    fps = int(sb.get("fps", 30))
    if fps <= 0:
        raise ValueError(f"Invalid fps: {fps}")

    media = dict(sb.get("media") or {})
    mode = overrides.get("mode") or sb.get("mode")
    if not mode:
        if media.get("presenter"):
            mode = "cutout"
        elif media.get("camera"):
            mode = "raw-pip"
        else:
            mode = "faceless"
    if mode not in ("cutout", "raw-pip", "faceless"):
        raise ValueError(f"Invalid mode {mode!r}; expected cutout, raw-pip, or faceless.")

    raw_beats = list(sb.get("beats") or [])
    if not raw_beats:
        raise ValueError("Storyboard must define at least one beat in 'beats'.")

    for beat in raw_beats:
        btype = beat.get("type")
        if btype not in BEAT_TYPES:
            raise ValueError(f"Unsupported beat type {btype!r}; expected one of {BEAT_TYPES}.")

    # Determine voice/camera/presenter files
    voice_src = _resolve_asset(media.get("voice") or "mix.wav", project_dir, base_dir) or "mix.wav"
    camera_src = _resolve_asset(media.get("camera"), project_dir, base_dir)
    if mode != "faceless" and not camera_src:
        camera_src = "camera_cut_1080.mp4"
    presenter_src = _resolve_asset(media.get("presenter"), project_dir, base_dir)
    if mode == "cutout" and not presenter_src:
        presenter_src = "cutout.mov"
    elif mode == "raw-pip":
        presenter_src = camera_src

    # Determine total_frames
    end_card_frames = int(sb.get("end_card_frames", 120))
    max_beat_end = max(_beat_frames(b)[1] for b in raw_beats)
    total_frames = overrides.get("total_frames") or sb.get("total_frames")
    if total_frames is None:
        aud_dur = _probe_audio_duration(project_dir / voice_src)
        if aud_dur:
            total_frames = max(max_beat_end, round(aud_dur * fps))
        else:
            total_frames = max_beat_end
    total_frames = int(total_frames)
    if total_frames <= 0:
        raise ValueError("total_frames must be positive.")

    # Auto-append endcard beat if none provided and end_card_frames > 0
    has_endcard_beat = any(b["type"] == "endcard" for b in raw_beats)
    beats = list(raw_beats)
    default_handle = str(overrides.get("handle") or sb.get("handle") or "your_handle")
    if not has_endcard_beat and end_card_frames > 0:
        ec_start = max(0, total_frames - end_card_frames)
        if total_frames > ec_start:
            beats.append({
                "type": "endcard",
                "start_f": ec_start,
                "end_f": total_frames,
                "handle": default_handle,
            })

    total_duration = total_frames / float(fps)

    # Assign unique DOM IDs for every beat
    type_counts: dict[str, int] = {}
    used_ids: set[str] = set()
    beat_ids: list[str] = []
    for beat in beats:
        btype = beat["type"]
        custom_id = beat.get("id")
        if custom_id:
            bid = str(custom_id)
        else:
            count = type_counts.get(btype, 0) + 1
            type_counts[btype] = count
            base_id = DEFAULT_ID_PREFIX[btype]
            bid = base_id if count == 1 else f"{base_id}-{count}"
        while bid in used_ids:
            bid = f"{bid}-x"
        used_ids.add(bid)
        beat_ids.append(bid)

    # Build HTML sections and GSAP timeline statements
    scene_html_blocks: list[str] = []
    overlay_html_blocks: list[str] = []
    tl_lines: list[str] = []
    track_index = 0
    has_fullcam_beat = any(b["type"] == "fullcam" for b in beats)

    # Top banner
    banner = sb.get("banner") or {}
    banner_enabled = banner.get("visible", True) is not False
    banner_line1 = str(banner.get("line1", ""))
    banner_pill = str(banner.get("pill", banner.get("highlight", "")))
    if not banner_line1 and not banner_pill:
        banner_enabled = False

    for idx, (beat, bid) in enumerate(zip(beats, beat_ids)):
        btype = beat["type"]
        sf, ef = _beat_frames(beat)
        beat_dur_f = ef - sf
        layout = str(beat.get("layout") or DEFAULT_BEAT_LAYOUT[btype])
        if mode == "faceless" and layout == "split":
            layout = "center"
        card_cls = "center-card" if layout == "center" else "split-card"

        default_pip = (layout == "split") and (mode != "faceless")
        show_pip = False if mode == "faceless" else bool(beat.get("pip", default_pip))
        default_banner = btype not in ("fullcam", "takeaway", "endcard")
        show_banner = bool(beat.get("banner", default_banner)) and banner_enabled

        if btype == "hero":
            tag = beat.get("tag", "Featured Tool")
            img_local = _resolve_asset(beat.get("image"), project_dir, base_dir)
            hero_title = beat.get("title", "")
            hero_sub = beat.get("subtitle", "")
            badge = beat.get("badge") if isinstance(beat.get("badge"), dict) else {}
            badge_label = beat.get("badge_label", badge.get("label", ""))
            badge_value = beat.get("badge_value", badge.get("value", ""))
            show_cursor = beat.get("cursor", True) is not False

            inner_parts: list[str] = []
            if img_local:
                inner_parts.append(f'        <img src="{_esc(img_local)}" alt="{_esc(tag)}">')
            else:
                if hero_title:
                    inner_parts.append(f'        <div class="s1-title">{_esc(hero_title)}</div>')
                if hero_sub:
                    inner_parts.append(f'        <div class="s1-sub">{_esc(hero_sub)}</div>')
            if badge_label or badge_value:
                inner_parts.append(
                    f'        <div class="s1-badge" id="{bid}-badge">\n'
                    f'          <span>{_esc(badge_label)}</span>\n'
                    f'          <span class="num">{_esc(badge_value)}</span>\n'
                    f'        </div>'
                )
            cursor_html = ""
            if show_cursor:
                cursor_html = (
                    f'\n      <svg class="cursor" id="{bid}-cursor" viewBox="0 0 32 32" style="right:36px;bottom:34px;">\n'
                    f'        <path d="M6 3L25 16.5L16.2 18.2L20.5 27.2L16.8 29L12.5 20L6 24.5V3Z" fill="#0D0E12" stroke="#FFFFFF" stroke-width="2.2" stroke-linejoin="round"/>\n'
                    f'      </svg>'
                )

            scene_html_blocks.append(
                f'  <!-- BEAT {idx + 1}: Hero ({sf}..{ef}) -->\n'
                f'  <section id="{bid}" class="scene">\n'
                f'    <div class="{card_cls} figma-box s1-card" id="{bid}-card">\n'
                f'      <div class="figma-tag">{_esc(tag)}</div>\n'
                f'{_render_figma_handles()}\n'
                f'      <div class="s1-inner">\n'
                + "\n".join(inner_parts)
                + f'\n      </div>{cursor_html}\n'
                f'    </div>\n'
                f'  </section>'
            )
            tl_lines.append(f"showScene('#{bid}', {sf}, {ef}, {str(show_pip).lower()}, {str(show_banner).lower()});")
            tl_lines.append(f"tl.from('#{bid}-card', {{ y: 36, scale: 0.94, duration: 0.34, ease: 'back.out(1.25)' }}, F({sf}));")
            if badge_label or badge_value:
                tl_lines.append(f"tl.from('#{bid}-badge', {{ y: 20, scale: 0.9, opacity: 0, duration: 0.28, ease: 'back.out(1.4)' }}, F({sf + min(8, beat_dur_f // 3)}));")
            if show_cursor:
                tl_lines.append(f"tl.from('#{bid}-cursor', {{ x: 140, y: 110, opacity: 0, duration: 0.46, ease: 'power3.out' }}, F({sf + 4}));")

        elif btype == "spotlight":
            win_title = beat.get("window_title", "proof — screenshot")
            img_local = _resolve_asset(beat.get("image"), project_dir, base_dir)
            sp = _normalize_spotlight(beat, img_local, project_dir)
            metric_pill = beat.get("metric_pill", beat.get("pill", ""))
            metric_sub = beat.get("metric_sub", beat.get("sub", ""))

            img_tag = (
                f'<img src="{_esc(img_local)}" alt="{_esc(win_title)}" style="width:{sp["width"]}px;height:{sp["height"]}px;">'
                if img_local
                else '<div class="s7-receipt-placeholder">Attach proof screenshot</div>'
            )
            callout_parts: list[str] = []
            if metric_pill:
                callout_parts.append(f'          <div class="metric-pill" id="{bid}-pill">{_esc(metric_pill)}</div>')
            if metric_sub:
                callout_parts.append(f'          <div class="metric-sub" id="{bid}-sub">{_esc(metric_sub)}</div>')
            callout_html = (
                f'\n        <div class="s2-callout" id="{bid}-callout">\n' + "\n".join(callout_parts) + "\n        </div>"
                if callout_parts
                else ""
            )

            dim_bg = (
                f"radial-gradient(ellipse {sp['vrx']:.1f}% {sp['vry']:.1f}% at {sp['vcx']:.1f}% {sp['vcy']:.1f}%, "
                f"rgba(10, 12, 18, 0) 0%, rgba(10, 12, 18, 0.10) 45%, rgba(10, 12, 18, 0.82) 100%)"
            )
            scene_html_blocks.append(
                f'  <!-- BEAT {idx + 1}: Spotlight Proof ({sf}..{ef}) -->\n'
                f'  <section id="{bid}" class="scene">\n'
                f'    <div class="center-card" id="{bid}-card">\n'
                f'      <div class="mac-bar">\n'
                f'        <span class="dot r"></span><span class="dot y"></span><span class="dot g"></span>\n'
                f'        <span class="mac-title">{_esc(win_title)}</span>\n'
                f'      </div>\n'
                f'      <div class="s2-wrap">\n'
                f'        <div class="s2-zoom" id="{bid}-zoom" style="width:{sp["width"]}px;height:{sp["height"]}px;transform-origin:{_esc(sp["origin"])};">\n'
                f'          {img_tag}\n'
                f'          <div class="s2-dim" id="{bid}-dim" style="background:{dim_bg};"></div>\n'
                f'          <div class="s2-focus-ring" id="{bid}-ring" style="left:{sp["left"]:.2f}%;top:{sp["top"]:.2f}%;width:{sp["bw"]:.2f}%;height:{sp["bh"]:.2f}%;"></div>\n'
                f'        </div>{callout_html}\n'
                f'      </div>\n'
                f'    </div>\n'
                f'  </section>'
            )
            z_at = sf + min(sp["zoom_delay_f"], max(2, beat_dur_f // 4))
            tl_lines.append(f"showScene('#{bid}', {sf}, {ef}, {str(show_pip).lower()}, {str(show_banner).lower()});")
            tl_lines.append(f"tl.from('#{bid}-card', {{ y: 28, scale: 0.96, duration: 0.28, ease: 'power3.out' }}, F({sf}));")
            tl_lines.append(f"tl.to('#{bid}-zoom', {{ scale: {sp['scale']:.2f}, duration: 0.45, ease: 'power3.inOut' }}, F({z_at}));")
            tl_lines.append(f"tl.to('#{bid}-dim', {{ opacity: 1, duration: 0.34, ease: 'power2.out' }}, F({z_at + 4}));")
            tl_lines.append(f"tl.to('#{bid}-ring', {{ opacity: 1, duration: 0.24, ease: 'power2.out' }}, F({z_at + 8}));")
            if callout_parts:
                tl_lines.append(f"tl.from('#{bid}-callout', {{ y: 26, opacity: 0, duration: 0.30, ease: 'back.out(1.3)' }}, F({z_at + 10}));")

        elif btype == "workspace":
            tag = beat.get("tag", "Workspace")
            win_title = beat.get("window_title")
            img_local = _resolve_asset(beat.get("image"), project_dir, base_dir)
            ws_title = beat.get("title", "")
            ws_sub = beat.get("subtitle", "")
            status_txt = beat.get("status", "Connected")

            mac_html = ""
            if win_title:
                mac_html = (
                    f'        <div class="mac-bar">\n'
                    f'          <span class="dot r"></span><span class="dot y"></span><span class="dot g"></span>\n'
                    f'          <span class="mac-title">{_esc(win_title)}</span>\n'
                    f'        </div>\n'
                )
            media_inner: list[str] = []
            if img_local:
                media_inner.append(f'          <img src="{_esc(img_local)}" alt="{_esc(tag)}">')
            else:
                if ws_title:
                    media_inner.append(f'          <div class="s3-title">{_esc(ws_title)}</div>')
                if ws_sub:
                    media_inner.append(f'          <div class="s3-meta">{_esc(ws_sub)}</div>')
            if status_txt:
                media_inner.append(
                    f'          <div class="s3-status" id="{bid}-status"><span class="status-dot"></span><span>{_esc(status_txt)}</span></div>'
                )

            scene_html_blocks.append(
                f'  <!-- BEAT {idx + 1}: Workspace ({sf}..{ef}) -->\n'
                f'  <section id="{bid}" class="scene">\n'
                f'    <div class="{card_cls} figma-box s3-card" id="{bid}-card">\n'
                f'      <div class="figma-tag">{_esc(tag)}</div>\n'
                f'{_render_figma_handles()}\n'
                f'      <div class="s3-inner">\n'
                f'{mac_html}'
                f'        <div class="s3-media">\n'
                + "\n".join(media_inner)
                + "\n        </div>\n"
                f'      </div>\n'
                f'    </div>\n'
                f'  </section>'
            )
            tl_lines.append(f"showScene('#{bid}', {sf}, {ef}, {str(show_pip).lower()}, {str(show_banner).lower()});")
            tl_lines.append(f"tl.from('#{bid}-card', {{ y: 32, scale: 0.95, duration: 0.30, ease: 'back.out(1.2)' }}, F({sf}));")
            if status_txt:
                tl_lines.append(f"tl.from('#{bid}-status', {{ scale: 0.82, opacity: 0, duration: 0.28, ease: 'back.out(1.5)' }}, F({sf + 6}));")

        elif btype == "connector":
            tag = beat.get("tag", "Integration Diagram")
            eyebrow = beat.get("eyebrow", "NATIVE CONNECTOR")
            left = beat.get("left") or {"name": "Assistant", "role": "AI Agent", "icon": "✦"}
            right = beat.get("right") or {"name": "Target App", "role": "Workspace", "icon": "◎"}
            bridge_label = beat.get("connector_label", beat.get("bridge", "CONNECTOR"))
            toggle_label = beat.get("toggle_label", "Native connector enabled")
            toggle_sub = beat.get("toggle_sub", "Illustrative architecture diagram")
            toggle_on = beat.get("toggle_on", True) is not False

            def _render_icon(node: dict[str, Any]) -> str:
                icon = node.get("icon") or node.get("image")
                if icon and ("." in str(icon) or "/" in str(icon)):
                    resolved = _resolve_asset(str(icon), project_dir, base_dir)
                    if resolved:
                        return f'<img src="{_esc(resolved)}" alt="{_esc(node.get("name", ""))}">'
                glyph = str(icon or (node.get("name", "?")[:1].upper()))
                return _esc(glyph)

            scene_html_blocks.append(
                f'  <!-- BEAT {idx + 1}: Native Connector Diagram ({sf}..{ef}) -->\n'
                f'  <section id="{bid}" class="scene">\n'
                f'    <div class="center-card figma-box s4-card" id="{bid}-card">\n'
                f'      <div class="figma-tag">{_esc(tag)}</div>\n'
                f'{_render_figma_handles()}\n'
                f'      <div class="s4-diagram">\n'
                f'        <div class="s4-eyebrow">{_esc(eyebrow)}</div>\n'
                f'        <div class="s4-nodes">\n'
                f'          <div class="conn-node active" id="{bid}-left">\n'
                f'            <div class="conn-icon">{_render_icon(left)}</div>\n'
                f'            <div class="conn-name">{_esc(left.get("name", "Tool"))}</div>\n'
                f'            <div class="conn-role">{_esc(left.get("role", ""))}</div>\n'
                f'          </div>\n'
                f'          <div class="conn-bridge" id="{bid}-bridge">\n'
                f'            <div class="conn-line"></div>\n'
                f'            <div class="conn-pill">{_esc(bridge_label)}</div>\n'
                f'          </div>\n'
                f'          <div class="conn-node" id="{bid}-right">\n'
                f'            <div class="conn-icon">{_render_icon(right)}</div>\n'
                f'            <div class="conn-name">{_esc(right.get("name", "Target"))}</div>\n'
                f'            <div class="conn-role">{_esc(right.get("role", ""))}</div>\n'
                f'          </div>\n'
                f'        </div>\n'
                f'        <div class="s4-toggle-row" id="{bid}-toggle">\n'
                f'          <div>\n'
                f'            <div class="s4-toggle-label">{_esc(toggle_label)}</div>\n'
                f'            <div class="s4-toggle-sub">{_esc(toggle_sub)}</div>\n'
                f'          </div>\n'
                f'          <div class="toggle-track{" on" if toggle_on else ""}"><span class="toggle-knob"></span></div>\n'
                f'        </div>\n'
                f'      </div>\n'
                f'    </div>\n'
                f'  </section>'
            )
            tl_lines.append(f"showScene('#{bid}', {sf}, {ef}, {str(show_pip).lower()}, {str(show_banner).lower()});")
            tl_lines.append(f"tl.from('#{bid}-card', {{ y: 30, scale: 0.95, duration: 0.30, ease: 'power3.out' }}, F({sf}));")
            tl_lines.append(f"tl.from('#{bid}-left', {{ x: -24, opacity: 0, duration: 0.26, ease: 'power2.out' }}, F({sf + 4}));")
            tl_lines.append(f"tl.from('#{bid}-bridge', {{ scaleX: 0.5, opacity: 0, duration: 0.28, ease: 'power2.out' }}, F({sf + 9}));")
            tl_lines.append(f"tl.from('#{bid}-right', {{ x: 24, opacity: 0, duration: 0.26, ease: 'power2.out' }}, F({sf + 13}));")
            tl_lines.append(f"tl.from('#{bid}-toggle', {{ y: 18, opacity: 0, duration: 0.28, ease: 'back.out(1.25)' }}, F({sf + 18}));")

        elif btype == "prompt":
            tag = beat.get("tag", "Prompt")
            win_title = beat.get("window_title", "workflow — prompt")
            eyebrow = beat.get("eyebrow", "PROMPT")
            prompt_text = str(beat.get("text", beat.get("prompt", "")))
            chips = [str(c) for c in (beat.get("chips") or [])]
            default_type_f = max(12, min(int(beat_dur_f * 0.65), max(12, beat_dur_f - 10)))
            typing_f = max(1, int(beat.get("typing_frames", default_type_f)))

            chips_html = "\n".join(
                f'          <div class="filter-chip" id="{bid}-chip{ci + 1}">{_esc(chip)}</div>'
                for ci, chip in enumerate(chips)
            )
            scene_html_blocks.append(
                f'  <!-- BEAT {idx + 1}: Dark Prompt Window ({sf}..{ef}) -->\n'
                f'  <section id="{bid}" class="scene">\n'
                f'    <div class="{card_cls} figma-box s5-card" id="{bid}-card">\n'
                f'      <div class="figma-tag">{_esc(tag)}</div>\n'
                f'{_render_figma_handles()}\n'
                f'      <div class="mac-bar dark">\n'
                f'        <span class="dot r"></span><span class="dot y"></span><span class="dot g"></span>\n'
                f'        <span class="mac-title">{_esc(win_title)}</span>\n'
                f'      </div>\n'
                f'      <div class="s5-body">\n'
                f'        <div class="prompt-eyebrow"><span>●</span><span>{_esc(eyebrow)}</span></div>\n'
                f'        <div class="prompt-box"><span id="{bid}-typed"></span><span class="prompt-caret"></span></div>\n'
                f'        <div class="chip-row">\n'
                f'{chips_html}\n'
                f'        </div>\n'
                f'      </div>\n'
                f'    </div>\n'
                f'  </section>'
            )
            var_safe = bid.replace("-", "_")
            type_start = sf + min(5, max(1, beat_dur_f // 8))
            tl_lines.append(f"showScene('#{bid}', {sf}, {ef}, {str(show_pip).lower()}, {str(show_banner).lower()});")
            tl_lines.append(f"tl.from('#{bid}-card', {{ y: 32, scale: 0.95, duration: 0.30, ease: 'back.out(1.2)' }}, F({sf}));")
            tl_lines.append(f"const _txt_{var_safe} = {json.dumps(prompt_text)};")
            tl_lines.append(f"const _proxy_{var_safe} = {{ n: 0 }};")
            tl_lines.append(f"const _el_{var_safe} = document.getElementById('{bid}-typed');")
            tl_lines.append(
                f"tl.fromTo(_proxy_{var_safe}, {{ n: 0 }}, {{ n: _txt_{var_safe}.length, duration: F({typing_f}), "
                f"ease: 'none', immediateRender: false, onUpdate() {{ "
                f"_el_{var_safe}.textContent = _txt_{var_safe}.slice(0, Math.round(_proxy_{var_safe}.n)); }} }}, F({type_start}));"
            )
            if chips:
                chip_base = type_start + max(6, int(typing_f * 0.45))
                chip_step = max(4, min(10, max(4, (ef - chip_base - 6) // max(1, len(chips)))))
                for ci in range(len(chips)):
                    c_at = min(ef - 4, chip_base + ci * chip_step)
                    tl_lines.append(
                        f"tl.from('#{bid}-chip{ci + 1}', {{ y: 14, scale: 0.88, opacity: 0, duration: 0.22, ease: 'back.out(1.5)' }}, F({max(sf, c_at)}));"
                    )

        elif btype == "reaction":
            tag = beat.get("tag", "Reaction")
            bubble = beat.get("bubble", beat.get("quote", beat.get("text", "It actually worked.")))
            img_local = _resolve_asset(beat.get("image"), project_dir, base_dir)
            avatar_fallback = beat.get("emoji", beat.get("monogram", "✦"))
            sub = beat.get("subtitle", beat.get("caption", ""))

            avatar_inner = (
                f'<img src="{_esc(img_local)}" alt="{_esc(tag)}">'
                if img_local
                else _esc(avatar_fallback)
            )
            sub_html = f'\n        <div class="s6-sub">{_esc(sub)}</div>' if sub else ""
            scene_html_blocks.append(
                f'  <!-- BEAT {idx + 1}: Reaction / Mascot ({sf}..{ef}) -->\n'
                f'  <section id="{bid}" class="scene">\n'
                f'    <div class="center-card figma-box s6-card" id="{bid}-card">\n'
                f'      <div class="figma-tag">{_esc(tag)}</div>\n'
                f'{_render_figma_handles()}\n'
                f'      <div class="s6-inner">\n'
                f'        <div class="s6-bubble" id="{bid}-bubble">{_esc(bubble)}</div>\n'
                f'        <div class="s6-avatar" id="{bid}-avatar">{avatar_inner}</div>{sub_html}\n'
                f'      </div>\n'
                f'    </div>\n'
                f'  </section>'
            )
            tl_lines.append(f"showScene('#{bid}', {sf}, {ef}, {str(show_pip).lower()}, {str(show_banner).lower()});")
            tl_lines.append(f"tl.from('#{bid}-card', {{ scale: 0.94, opacity: 0, duration: 0.26, ease: 'back.out(1.25)' }}, F({sf}));")
            tl_lines.append(f"tl.from('#{bid}-bubble', {{ y: -18, scale: 0.86, opacity: 0, duration: 0.28, ease: 'back.out(1.5)' }}, F({sf + 3}));")
            tl_lines.append(f"tl.from('#{bid}-avatar', {{ scale: 0.88, opacity: 0, duration: 0.26, ease: 'back.out(1.3)' }}, F({sf + 6}));")

        elif btype == "metrics_receipt":
            tag = beat.get("tag", "Verified Result")
            stats = list(beat.get("stats") or [])[:2]
            while len(stats) < 2:
                stats.append({"value": "—", "label": "Metric"})
            img_local = _resolve_asset(beat.get("image", beat.get("receipt_image")), project_dir, base_dir)
            verify_text = beat.get("verify_text", beat.get("footer", "VERIFIED REAL OUTPUT"))

            tiles_html: list[str] = []
            for si, st in enumerate(stats):
                is_primary = bool(st.get("primary", si == 0))
                tiles_html.append(
                    f'          <div class="stat-tile{" primary" if is_primary else ""}" id="{bid}-stat{si + 1}">\n'
                    f'            <div class="stat-val">{_esc(st.get("value", ""))}</div>\n'
                    f'            <div class="stat-lbl">{_esc(st.get("label", ""))}</div>\n'
                    f'          </div>'
                )
            receipt_media = (
                f'          <img src="{_esc(img_local)}" alt="{_esc(verify_text)}">'
                if img_local
                else '          <div class="s7-receipt-placeholder">Real cropped receipt screenshot</div>'
            )
            scene_html_blocks.append(
                f'  <!-- BEAT {idx + 1}: Metrics + Receipt Payoff ({sf}..{ef}) -->\n'
                f'  <section id="{bid}" class="scene">\n'
                f'    <div class="center-card figma-box s7-card" id="{bid}-card">\n'
                f'      <div class="figma-tag">{_esc(tag)}</div>\n'
                f'{_render_figma_handles()}\n'
                f'      <div class="s7-body">\n'
                f'        <div class="s7-stats">\n'
                + "\n".join(tiles_html)
                + "\n        </div>\n"
                f'        <div class="s7-receipt" id="{bid}-receipt">\n'
                f'{receipt_media}\n'
                f'          <div class="s7-receipt-scrim"></div>\n'
                f'          <div class="s7-verify-bar"><span class="s7-verify-dot">✓</span><span>{_esc(verify_text)}</span></div>\n'
                f'        </div>\n'
                f'      </div>\n'
                f'    </div>\n'
                f'  </section>'
            )
            tl_lines.append(f"showScene('#{bid}', {sf}, {ef}, {str(show_pip).lower()}, {str(show_banner).lower()});")
            tl_lines.append(f"tl.from('#{bid}-card', {{ y: 28, scale: 0.96, duration: 0.28, ease: 'power3.out' }}, F({sf}));")
            tl_lines.append(f"tl.from('#{bid}-stat1', {{ y: 20, opacity: 0, duration: 0.24, ease: 'back.out(1.3)' }}, F({sf + 3}));")
            tl_lines.append(f"tl.from('#{bid}-stat2', {{ y: 20, opacity: 0, duration: 0.24, ease: 'back.out(1.3)' }}, F({sf + 7}));")
            tl_lines.append(f"tl.from('#{bid}-receipt', {{ y: 24, opacity: 0, duration: 0.30, ease: 'power2.out' }}, F({sf + 11}));")

        elif btype == "checklist":
            tag = beat.get("tag", "Advantages")
            win_title = beat.get("window_title")
            img_local = _resolve_asset(beat.get("image"), project_dir, base_dir)
            items = [str(x) for x in (beat.get("items") or [])][:4]

            mac_html = ""
            no_bar_cls = " no-bar"
            if win_title:
                no_bar_cls = ""
                mac_html = (
                    f'      <div class="mac-bar">\n'
                    f'        <span class="dot r"></span><span class="dot y"></span><span class="dot g"></span>\n'
                    f'        <span class="mac-title">{_esc(win_title)}</span>\n'
                    f'      </div>\n'
                )
            rows_html = "\n".join(
                f'        <div class="adv-item" id="{bid}-item{ii + 1}">\n'
                f'          <div class="adv-check">✓</div>\n'
                f'          <div class="adv-txt">{_esc(item)}</div>\n'
                f'        </div>'
                for ii, item in enumerate(items)
            )
            if img_local:
                body_html = (
                    f'      <div class="s8-layout{no_bar_cls}">\n'
                    f'        <div class="s8-visual"><img src="{_esc(img_local)}" alt="{_esc(tag)}"></div>\n'
                    f'        <div class="adv-list">\n'
                    f'{rows_html}\n'
                    f'        </div>\n'
                    f'      </div>'
                )
            else:
                body_html = (
                    f'      <div class="adv-list{no_bar_cls}">\n'
                    f'{rows_html}\n'
                    f'      </div>'
                )

            scene_html_blocks.append(
                f'  <!-- BEAT {idx + 1}: Advantages Checklist ({sf}..{ef}) -->\n'
                f'  <section id="{bid}" class="scene">\n'
                f'    <div class="{card_cls} figma-box s8-card" id="{bid}-card">\n'
                f'      <div class="figma-tag">{_esc(tag)}</div>\n'
                f'{_render_figma_handles()}\n'
                f'{mac_html}'
                f'{body_html}\n'
                f'    </div>\n'
                f'  </section>'
            )
            tl_lines.append(f"showScene('#{bid}', {sf}, {ef}, {str(show_pip).lower()}, {str(show_banner).lower()});")
            tl_lines.append(f"tl.from('#{bid}-card', {{ y: 30, scale: 0.95, duration: 0.28, ease: 'power3.out' }}, F({sf}));")
            step = max(5, min(10, max(5, (beat_dur_f - 10) // max(1, len(items)))))
            for ii in range(len(items)):
                tl_lines.append(
                    f"tl.from('#{bid}-item{ii + 1}', {{ x: -20, opacity: 0, duration: 0.24, ease: 'power2.out' }}, F({sf + 4 + ii * step}));"
                )

        elif btype == "broll":
            tag = beat.get("tag", "Screen Demo")
            win_title = beat.get("window_title", "demo — screen recording")
            vid_local = _resolve_asset(beat.get("src", beat.get("video")), project_dir, base_dir)
            if not vid_local:
                raise ValueError(f"Beat {bid!r} (broll) requires 'src' (or 'video') clip path.")
            fit = str(beat.get("fit", "contain"))
            if fit not in ("contain", "cover"):
                raise ValueError(f"Invalid broll fit {fit!r}; expected 'contain' or 'cover'.")
            badge_txt = beat.get("badge")

            clip_start_f = int(beat.get("clip_start_f", sf))
            clip_dur_f = int(beat.get("clip_duration_f", beat_dur_f))
            clip_start_s = max(0.0, min(total_duration, clip_start_f / float(fps)))
            clip_dur_s = max(1.0 / fps, min(clip_dur_f / float(fps), total_duration - clip_start_s))

            broll_track = track_index
            track_index += 1

            badge_html = (
                f'\n          <div class="s9-badge" id="{bid}-badge"><span class="rec-dot"></span><span>{_esc(badge_txt)}</span></div>'
                if badge_txt
                else ""
            )
            scene_html_blocks.append(
                f'  <!-- BEAT {idx + 1}: Screen Recording / B-Roll ({sf}..{ef}) -->\n'
                f'  <section id="{bid}" class="scene">\n'
                f'    <div class="{card_cls} figma-box s9-card" id="{bid}-card">\n'
                f'      <div class="figma-tag">{_esc(tag)}</div>\n'
                f'{_render_figma_handles()}\n'
                f'      <div class="s9-shell">\n'
                f'        <div class="mac-bar dark">\n'
                f'          <span class="dot r"></span><span class="dot y"></span><span class="dot g"></span>\n'
                f'          <span class="mac-title">{_esc(win_title)}</span>\n'
                f'        </div>\n'
                f'        <div class="s9-wrap">\n'
                f'          <video class="clip s9-video fit-{fit}" id="{bid}-video" data-start="{clip_start_s:.8f}" data-duration="{clip_dur_s:.8f}" data-track-index="{broll_track}" src="{_esc(vid_local)}" muted playsinline></video>{badge_html}\n'
                f'        </div>\n'
                f'      </div>\n'
                f'    </div>\n'
                f'  </section>'
            )
            tl_lines.append(f"showScene('#{bid}', {sf}, {ef}, {str(show_pip).lower()}, {str(show_banner).lower()});")
            tl_lines.append(f"tl.from('#{bid}-card', {{ y: 28, scale: 0.96, duration: 0.28, ease: 'power3.out' }}, F({sf}));")
            if badge_txt:
                tl_lines.append(f"tl.from('#{bid}-badge', {{ y: -12, opacity: 0, duration: 0.24, ease: 'power2.out' }}, F({sf + 6}));")

        elif btype == "fullcam":
            if mode == "faceless" and not camera_src:
                raise ValueError("Cannot use 'fullcam' beat in faceless mode without media.camera.")
            tl_lines.append(f"// BEAT {idx + 1}: Full-Frame Speaker Close ({sf}..{ef})")
            tl_lines.append(f"setChrome(false, {str(show_banner).lower()}, {sf});")
            tl_lines.append(f"tl.set('#fullcam-wrap', {{ visibility: 'visible', opacity: 1 }}, F({sf}));")
            tl_lines.append(f"tl.set('#fullcam-wrap', {{ visibility: 'hidden', opacity: 0 }}, F({ef}));")

        elif btype == "takeaway":
            tag = beat.get("tag", "Key Takeaway")
            eyebrow = beat.get("eyebrow", "BOTTOM LINE")
            headline = str(beat.get("headline", beat.get("title", "")))
            highlight = beat.get("highlight")
            sub = str(beat.get("subtitle", beat.get("body", "")))
            pills = [str(p) for p in (beat.get("pills", beat.get("points")) or [])]

            pills_html = ""
            if pills:
                inner_pills = "\n".join(
                    f'        <div class="takeaway-pill" id="{bid}-pill{pi + 1}">{_esc(p)}</div>'
                    for pi, p in enumerate(pills)
                )
                pills_html = f'\n      <div class="takeaway-pills">\n{inner_pills}\n      </div>'
            sub_html = f'\n      <div class="takeaway-sub" id="{bid}-sub">{_esc(sub)}</div>' if sub else ""
            eyebrow_html = f'\n      <div class="takeaway-eyebrow">{_esc(eyebrow)}</div>' if eyebrow else ""

            overlay_html_blocks.append(
                f'  <!-- BEAT {idx + 1}: Closing Takeaway Card ({sf}..{ef}) -->\n'
                f'  <div id="{bid}" class="takeaway-wrap">\n'
                f'    <div class="takeaway-box figma-box" id="{bid}-box">\n'
                f'      <div class="figma-tag">{_esc(tag)}</div>\n'
                f'{_render_figma_handles()}{eyebrow_html}\n'
                f'      <div class="takeaway-headline" id="{bid}-hl">{_render_headline_with_highlight(headline, highlight)}</div>{sub_html}{pills_html}\n'
                f'    </div>\n'
                f'  </div>'
            )
            tl_lines.append(f"// BEAT {idx + 1}: Takeaway Card ({sf}..{ef})")
            tl_lines.append(f"setChrome(false, {str(show_banner).lower()}, {sf});")
            tl_lines.append(f"tl.set('#{bid}', {{ visibility: 'visible', opacity: 1 }}, F({sf}));")
            tl_lines.append(f"tl.from('#{bid}-box', {{ y: 34, scale: 0.94, opacity: 0, duration: 0.34, ease: 'back.out(1.25)' }}, F({sf}));")
            tl_lines.append(f"tl.from('#{bid}-hl', {{ y: 16, opacity: 0, duration: 0.28, ease: 'power2.out' }}, F({sf + 5}));")
            for pi in range(len(pills)):
                tl_lines.append(f"tl.from('#{bid}-pill{pi + 1}', {{ y: 12, scale: 0.9, opacity: 0, duration: 0.22, ease: 'back.out(1.4)' }}, F({sf + 10 + pi * 5}));")
            tl_lines.append(f"tl.set('#{bid}', {{ visibility: 'hidden', opacity: 0 }}, F({ef}));")

        elif btype == "endcard":
            ec_tag = beat.get("tag", "AI Tips & Workflows")
            ec_title = beat.get("title", "Follow for more")
            ec_handle = beat.get("handle", default_handle)
            ec_thanks = beat.get("thanks", "Thanks for watching")

            overlay_html_blocks.append(
                f'  <!-- Universal End Card ({sf}..{ef}) -->\n'
                f'  <div id="{bid}" class="endcard-wrap">\n'
                f'    <div class="endcard-box figma-box" id="{bid}-box">\n'
                f'      <div class="figma-tag">{_esc(ec_tag)}</div>\n'
                f'{_render_figma_handles()}\n'
                f'      <div class="endcard-title" id="{bid}-title">{_esc(ec_title)}</div>\n'
                f'      <div class="endcard-handle" id="{bid}-handle">{_esc(ec_handle)}</div>\n'
                f'      <div class="endcard-thanks" id="{bid}-thanks">{_esc(ec_thanks)}</div>\n'
                f'    </div>\n'
                f'  </div>'
            )
            tl_lines.append(f"// Universal End Card ({sf}..{ef})")
            tl_lines.append(f"setChrome(false, false, {sf});")
            tl_lines.append(f"tl.set('#{bid}', {{ visibility: 'visible', opacity: 1 }}, F({sf}));")
            tl_lines.append(f"tl.from('#{bid}-box', {{ y: 36, scale: 0.93, opacity: 0, duration: 0.36, ease: 'back.out(1.3)' }}, F({sf}));")
            tl_lines.append(f"tl.from('#{bid}-title', {{ y: 18, opacity: 0, duration: 0.28, ease: 'power2.out' }}, F({sf + 6}));")
            tl_lines.append(f"tl.from('#{bid}-handle', {{ scale: 0.85, opacity: 0, duration: 0.32, ease: 'back.out(1.5)' }}, F({sf + 14}));")
            tl_lines.append(f"tl.from('#{bid}-thanks', {{ y: 12, opacity: 0, duration: 0.28, ease: 'power2.out' }}, F({sf + 24}));")

    # Media tracks: presenter PIP, fullcam, and mastered audio (all with unique data-track-index)
    media_blocks: list[str] = []
    if mode != "faceless":
        pip_cls = "raw-pip" if mode == "raw-pip" else ""
        person_track = track_index
        track_index += 1
        media_blocks.append(
            f'  <!-- Presenter PIP ({mode}) -->\n'
            f'  <div id="pip-layer" class="{pip_cls}">\n'
            f'    <div id="panel">\n'
            f'      <span class="h tl"></span><span class="h tr"></span>\n'
            f'      <span class="h bl"></span><span class="h br"></span>\n'
            f'    </div>\n'
            f'    <video class="clip" id="person" data-start="0" data-duration="{total_duration:.8f}" data-track-index="{person_track}" src="{_esc(presenter_src)}" muted playsinline></video>\n'
            f'  </div>'
        )
    if (mode != "faceless" or has_fullcam_beat) and camera_src:
        fullcam_track = track_index
        track_index += 1
        media_blocks.append(
            f'  <!-- Full-Frame Speaker Close -->\n'
            f'  <div id="fullcam-wrap">\n'
            f'    <video class="clip" id="fullcam" data-start="0" data-duration="{total_duration:.8f}" data-track-index="{fullcam_track}" src="{_esc(camera_src)}" muted playsinline></video>\n'
            f'    <div class="fullcam-scrim"></div>\n'
            f'  </div>'
        )

    voice_track = track_index
    track_index += 1
    media_blocks.append(
        f'  <!-- Mastered Audio -->\n'
        f'  <audio class="clip" id="voice" data-start="0" data-duration="{total_duration:.8f}" data-track-index="{voice_track}" src="{_esc(voice_src)}"></audio>'
    )

    banner_html = ""
    if banner_enabled:
        line1_html = f"{_esc(banner_line1)}<br>\n      " if banner_line1 else ""
        pill_html = f'<span class="pill-inline">{_esc(banner_pill)}</span>' if banner_pill else ""
        banner_html = (
            '  <!-- Persistent Top Banner -->\n'
            '  <header id="top-banner">\n'
            '    <div class="headline">\n'
            f'      {line1_html}{pill_html}\n'
            '    </div>\n'
            '  </header>\n\n'
        )

    mode_class = f"mode-{mode}"
    accent_style = color_tokens.format_inline_accent_style(accent)
    accent_attr = f" {accent_style}" if accent_style else ""

    html_doc = (
        "<!doctype html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        f"<title>{_esc(title)}</title>\n"
        '<link rel="stylesheet" href="window.css">\n'
        '<script src="gsap.min.js"></script>\n'
        '<script src="captions.js"></script>\n'
        "<style>\n"
        "@font-face{font-family:Space;src:url(space-grotesk.woff2);font-weight:400 700}\n"
        "@font-face{font-family:Jet;src:url(jetbrains-mono.woff2);font-weight:400 700}\n"
        "</style>\n"
        "</head>\n"
        "<body>\n"
        f'<main data-composition-id="blissprint" data-start="0" data-duration="{total_duration:.8f}" '
        f'data-fps="{fps}" data-width="1080" data-height="1920" data-theme="{_esc(theme)}" '
        f'class="{_esc(mode_class)}"{accent_attr}>\n\n'
        "  <!-- Blueprint Grid & Compass Arcs -->\n"
        '  <div class="blueprint-bg"></div>\n'
        '  <svg class="compass-svg" viewBox="0 0 1080 1920" fill="none" xmlns="http://www.w3.org/2000/svg">\n'
        '    <circle class="compass-ring-1" cx="540" cy="560" r="460" stroke-width="1.5" stroke-dasharray="6 10"/>\n'
        '    <circle class="compass-ring-2" cx="540" cy="560" r="680" stroke-width="1.2"/>\n'
        '    <circle class="compass-ring-2" cx="540" cy="1480" r="420" stroke-width="1.2" stroke-dasharray="4 8"/>\n'
        '    <line class="compass-axis" x1="540" y1="0" x2="540" y2="1920" stroke-width="1"/>\n'
        "  </svg>\n\n"
        f"{banner_html}"
        + "\n\n".join(scene_html_blocks)
        + ("\n\n" if scene_html_blocks else "")
        + "\n\n".join(media_blocks)
        + "\n\n"
        + "\n\n".join(overlay_html_blocks)
        + ("\n\n" if overlay_html_blocks else "")
        + '  <!-- Kinetic Captions -->\n'
        '  <div id="words"></div>\n'
        "</main>\n\n"
        "<script>\n"
        f"const FPS = {fps};\n"
        "const F = (n) => n / FPS;\n"
        "const mainEl = document.querySelector('main');\n"
        "const duration = Number(mainEl.dataset.duration);\n"
        "const hasPipLayer = Boolean(document.getElementById('pip-layer')) && !mainEl.classList.contains('mode-faceless');\n"
        "const hasBanner = Boolean(document.getElementById('top-banner'));\n"
        "const tl = gsap.timeline({ paused: true });\n"
        "window.__timelines = { blissprint: tl };\n\n"
        "function setChrome(showPip, showBanner, atF) {\n"
        "  if (hasPipLayer) {\n"
        "    tl.set('#pip-layer', { visibility: showPip ? 'visible' : 'hidden', opacity: showPip ? 1 : 0 }, F(atF));\n"
        "  }\n"
        "  if (hasBanner) {\n"
        "    tl.set('#top-banner', { visibility: showBanner ? 'visible' : 'hidden', opacity: showBanner ? 1 : 0 }, F(atF));\n"
        "  }\n"
        "}\n\n"
        "function showScene(id, startF, endF, hasPip, showBanner = true) {\n"
        "  tl.set(id, { visibility: 'visible', opacity: 1 }, F(startF));\n"
        "  setChrome(hasPip, showBanner, startF);\n"
        "  tl.set(id, { visibility: 'hidden', opacity: 0 }, F(endF));\n"
        "}\n\n"
        + ("if (hasPipLayer && document.getElementById('panel')) {\n  tl.from('#panel', { y: 160, duration: 0.40, ease: 'power3.out' }, F(0));\n}\n\n" if mode != "faceless" else "")
        + "\n".join(tl_lines)
        + "\n\n"
        "if (typeof addCaptions === 'function') {\n"
        "  addCaptions(tl, document.getElementById('words'), duration, FPS);\n"
        "}\n"
        "</script>\n"
        "</body>\n"
        "</html>\n"
    )

    # Write themed window.css
    base_css = (TEMPLATES_DIR / "window.css").read_text(encoding="utf-8")
    themed_css = color_tokens.apply_tokens_to_css(base_css, accent_hex=accent, theme=theme)
    (project_dir / "window.css").write_text(themed_css, encoding="utf-8")

    # Write index.html
    (project_dir / "index.html").write_text(html_doc, encoding="utf-8")

    # Write captions.js if captions provided in storyboard; otherwise preserve existing or copy template
    captions_written = False
    if "captions" in sb and sb["captions"] is not None:
        cap_js = _render_captions_js(sb["captions"], fps=fps)
        (project_dir / "captions.js").write_text(cap_js, encoding="utf-8")
        captions_written = True
    elif not (project_dir / "captions.js").exists():
        shutil.copyfile(TEMPLATES_DIR / "captions.js", project_dir / "captions.js")

    # Optional SFX cue manifest
    sfx_cues = _extract_sfx_cues(sb, beats)
    if emit_sfx is not None:
        emit_path = Path(emit_sfx)
        emit_path.parent.mkdir(parents=True, exist_ok=True)
        emit_path.write_text(json.dumps(sfx_cues, indent=2) + "\n", encoding="utf-8")

    return {
        "project": str(project_dir),
        "title": title,
        "preset": preset,
        "theme": theme,
        "accent": accent,
        "mode": mode,
        "fps": fps,
        "total_frames": total_frames,
        "duration_s": round(total_duration, 4),
        "beats": len(beats),
        "tracks": track_index,
        "captions_written": captions_written,
        "sfx_cues": len(sfx_cues),
    }


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("storyboard", type=Path, help="Path to v1 storyboard.json")
    p.add_argument("--project", type=Path, required=True, help="Target HyperFrames project directory")
    p.add_argument("--emit-sfx", type=Path, help="Optional path to write scene-transition sfx.json")
    args = p.parse_args()

    if not args.storyboard.is_file():
        raise SystemExit(f"Storyboard file not found: {args.storyboard}")

    summary = compile_storyboard(args.storyboard, args.project, emit_sfx=args.emit_sfx)
    print(
        f"Built {summary['project']} ({summary['total_frames']} frames = {summary['duration_s']:.3f}s, "
        f"theme={summary['theme']}, accent={summary['accent']}, mode={summary['mode']}, "
        f"beats={summary['beats']}, tracks={summary['tracks']}, sfx_cues={summary['sfx_cues']})."
    )


if __name__ == "__main__":
    main()
