#!/usr/bin/env python3
"""Fast (<1s) pre-render static linter for Blissprint Reel HyperFrames projects."""
import argparse
from fractions import Fraction
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
import sys
import time
from typing import Optional

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}
MAX_IMAGE_BYTES = 2 * 1024 * 1024
PLACEHOLDER_ERRORS = [
    "Replace with your hook",
    "Show your real proof",
    "Show the exact prompt",
    "Deliver your takeaway line",
]
PLACEHOLDER_WARNINGS = [
    "Your one-line promise",
    "Your Product",
]
PRESET_CAPS = {"tight": 30.0, "deep": 60.0}
VALID_SLOTS = {"mid", "below", "full"}


class ProjectHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.main_attrs: Optional[dict[str, str]] = None
        self.clips: list[dict] = []
        self.asset_refs: list[tuple[str, str]] = []
        self.style_blocks: list[str] = []
        self.s2_zoom_imgs: list[dict] = []
        self._in_style = False
        self._style_buf: list[str] = []
        self._s2_zoom_depth = 0
        self._s2_zoom_style: Optional[str] = None
        self._stack: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        tag_l = tag.lower()
        classes = set(attr_map.get("class", "").split())

        if tag_l == "main" and self.main_attrs is None:
            self.main_attrs = attr_map

        if tag_l in {"video", "audio"} and "clip" in classes:
            self.clips.append({"tag": tag_l, "attrs": attr_map})

        if "src" in attr_map and attr_map["src"].strip():
            self.asset_refs.append((f"<{tag_l} src>", attr_map["src"].strip()))
        if tag_l == "link" and attr_map.get("href", "").strip():
            self.asset_refs.append(("<link href>", attr_map["href"].strip()))

        if "s2-zoom" in classes:
            self._s2_zoom_depth = 1
            self._s2_zoom_style = attr_map.get("style", "")
        elif self._s2_zoom_depth > 0:
            if tag_l not in {"img", "br", "hr", "input", "meta", "link", "source"}:
                self._s2_zoom_depth += 1
            if tag_l == "img":
                self.s2_zoom_imgs.append({
                    "src": attr_map.get("src", "").strip(),
                    "img_style": attr_map.get("style", ""),
                    "zoom_style": self._s2_zoom_style or "",
                })

        if tag_l == "style":
            self._in_style = True
            self._style_buf = []

    def handle_endtag(self, tag: str) -> None:
        tag_l = tag.lower()
        if tag_l == "style" and self._in_style:
            self._in_style = False
            self.style_blocks.append("".join(self._style_buf))
        if self._s2_zoom_depth > 0 and tag_l not in {"img", "br", "hr", "input", "meta", "link", "source"}:
            self._s2_zoom_depth -= 1
            if self._s2_zoom_depth == 0:
                self._s2_zoom_style = None

    def handle_data(self, data: str) -> None:
        if self._in_style:
            self._style_buf.append(data)


def is_local_ref(ref: str) -> bool:
    low = ref.strip().lower()
    return bool(low) and not low.startswith(("http://", "https://", "data:", "blob:", "#", "//"))


def clean_ref_path(ref: str) -> str:
    ref = ref.strip().strip("\"'")
    ref = ref.split("#", 1)[0].split("?", 1)[0]
    return ref


def extract_css_urls(css_text: str) -> list[str]:
    refs: list[str] = []
    for m in re.finditer(r"url\(\s*([^)]+?)\s*\)", css_text):
        cleaned = clean_ref_path(m.group(1))
        if cleaned:
            refs.append(cleaned)
    return refs


def ffprobe_stream(path: Path) -> Optional[dict]:
    try:
        out = subprocess.check_output(
            [
                "ffprobe", "-v", "error",
                "-select_streams", "v:0",
                "-show_entries", "stream=width,height,codec_name,avg_frame_rate,r_frame_rate",
                "-of", "json",
                str(path),
            ],
            stderr=subprocess.PIPE,
            text=True,
        )
        streams = json.loads(out).get("streams") or []
        return streams[0] if streams else None
    except (subprocess.CalledProcessError, json.JSONDecodeError):
        return None


def parse_cues_from_js(js_text: str) -> list:
    """Safely parse `const cues = [...]` from captions.js without eval."""
    m = re.search(r"\b(?:const|let|var)\s+cues\s*=\s*\[", js_text)
    if not m:
        raise ValueError("Could not find `const cues = [...]` array in captions.js")

    start = m.end() - 1
    # Tokenize from '[' until matching ']'
    i = start
    n = len(js_text)
    tokens: list[tuple[str, object]] = []
    depth = 0
    while i < n:
        ch = js_text[i]
        if ch.isspace():
            i += 1
            continue
        if ch == "/" and i + 1 < n and js_text[i + 1] == "/":
            nl = js_text.find("\n", i)
            i = n if nl < 0 else nl + 1
            continue
        if ch == "/" and i + 1 < n and js_text[i + 1] == "*":
            end_c = js_text.find("*/", i + 2)
            if end_c < 0:
                raise ValueError("Unterminated block comment in captions.js")
            i = end_c + 2
            continue
        if ch in "[] ,":
            if ch == "[":
                depth += 1
                tokens.append(("LBRACK", "["))
            elif ch == "]":
                depth -= 1
                tokens.append(("RBRACK", "]"))
                if depth == 0:
                    break
            elif ch == ",":
                tokens.append(("COMMA", ","))
            i += 1
            continue
        if ch in ("'", '"'):
            quote = ch
            i += 1
            buf: list[str] = []
            while i < n:
                c = js_text[i]
                if c == "\\" and i + 1 < n:
                    nxt = js_text[i + 1]
                    escapes = {"n": "\n", "t": "\t", "r": "\r", "\\": "\\", "'": "'", '"': '"'}
                    buf.append(escapes.get(nxt, nxt))
                    i += 2
                    continue
                if c == quote:
                    i += 1
                    break
                buf.append(c)
                i += 1
            else:
                raise ValueError("Unterminated string literal in cues array")
            tokens.append(("STR", "".join(buf)))
            continue
        num_m = re.match(r"-?\d+(?:\.\d+)?", js_text[i:])
        if num_m:
            raw_num = num_m.group(0)
            val = float(raw_num) if "." in raw_num else int(raw_num)
            tokens.append(("NUM", val))
            i += len(raw_num)
            continue
        if js_text.startswith("null", i) and (i + 4 >= n or not js_text[i + 4].isalnum()):
            tokens.append(("NULL", None))
            i += 4
            continue
        raise ValueError(f"Unexpected token in captions.js cues near: {js_text[i:i+24]!r}")

    if depth != 0:
        raise ValueError("Unclosed cues array in captions.js")

    pos = 0

    def parse_array() -> list:
        nonlocal pos
        if tokens[pos][0] != "LBRACK":
            raise ValueError("Expected '[' in cues array")
        pos += 1
        arr: list = []
        while pos < len(tokens) and tokens[pos][0] != "RBRACK":
            kind, val = tokens[pos]
            if kind == "LBRACK":
                arr.append(parse_array())
            elif kind in {"STR", "NUM", "NULL"}:
                arr.append(val)
                pos += 1
            elif kind == "COMMA":
                pos += 1
                continue
            else:
                raise ValueError(f"Unexpected token {kind}")
            if pos < len(tokens) and tokens[pos][0] == "COMMA":
                pos += 1
        if pos >= len(tokens) or tokens[pos][0] != "RBRACK":
            raise ValueError("Expected ']' in cues array")
        pos += 1
        return arr

    return parse_array()


def extract_px_dim(style_text: str, prop: str) -> Optional[float]:
    m = re.search(rf"(?:^|[;\s{{]){prop}\s*:\s*(\d+(?:\.\d+)?)px", style_text)
    return float(m.group(1)) if m else None


def lint_project(
    project_dir: Path,
    cuts_resolved_path: Optional[Path],
    preset: str,
) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    if not project_dir.is_dir():
        return [f"Project directory does not exist: {project_dir}"], warnings

    index_path = project_dir / "index.html"
    css_path = project_dir / "window.css"
    caps_path = project_dir / "captions.js"

    for req in (index_path, css_path, caps_path):
        if not req.is_file() or req.stat().st_size == 0:
            errors.append(f"Missing or empty required file: {req.name}")

    if errors:
        return errors, warnings

    html_text = index_path.read_text(encoding="utf-8")
    css_text = css_path.read_text(encoding="utf-8")
    caps_text = caps_path.read_text(encoding="utf-8")

    # 1. Template tokens & placeholder copy
    for fname, content in [("index.html", html_text), ("window.css", css_text), ("captions.js", caps_text)]:
        tokens = re.findall(r"\{\{[^}]+\}\}", content)
        if tokens:
            errors.append(f"Unreplaced template token(s) in {fname}: {', '.join(sorted(set(tokens)))}")
        for ph in PLACEHOLDER_ERRORS:
            if ph in content:
                errors.append(f"Leftover placeholder copy in {fname}: {ph!r}")
        for ph in PLACEHOLDER_WARNINGS:
            if ph in content:
                warnings.append(f"Possible starter placeholder copy in {fname}: {ph!r}")

    # 2. No setInterval
    if re.search(r"\bsetInterval\s*\(", html_text):
        errors.append("Forbidden setInterval() found in index.html (use deterministic GSAP tween proxy).")
    if re.search(r"\bsetInterval\s*\(", caps_text):
        errors.append("Forbidden setInterval() found in captions.js.")

    # 3. Parse index.html
    parser = ProjectHTMLParser()
    parser.feed(html_text)

    cap_sec = PRESET_CAPS[preset]
    comp_dur: Optional[float] = None
    total_frames: Optional[int] = None

    if parser.main_attrs is None:
        errors.append("Missing <main> composition element in index.html.")
    else:
        ma = parser.main_attrs
        try:
            comp_dur = float(ma.get("data-duration", ""))
            if comp_dur <= 0:
                errors.append(f"Invalid <main data-duration={comp_dur}> (must be > 0).")
            elif comp_dur > cap_sec + 1e-4:
                errors.append(
                    f"Composition duration {comp_dur:.3f}s exceeds '{preset}' cap ({cap_sec:.1f}s)."
                )
            else:
                total_frames = int(round(comp_dur * 30.0))
        except ValueError:
            errors.append(f"Invalid or missing numeric data-duration on <main>: {ma.get('data-duration')!r}")

        if ma.get("data-fps") != "30":
            errors.append(f"Expected <main data-fps=\"30\">, got {ma.get('data-fps')!r}.")
        if ma.get("data-width") != "1080" or ma.get("data-height") != "1920":
            errors.append(
                f"Expected 1080x1920 canvas on <main>, got {ma.get('data-width')}x{ma.get('data-height')}."
            )

    # 4. Compare against cuts_resolved.json if provided
    if cuts_resolved_path is not None:
        if not cuts_resolved_path.is_file():
            errors.append(f"cuts_resolved.json not found: {cuts_resolved_path}")
        else:
            try:
                cr = json.loads(cuts_resolved_path.read_text(encoding="utf-8"))
                cr_dur = float(cr.get("duration_s", cr.get("total_frames", 0) / 30.0))
                if comp_dur is not None and abs(comp_dur - cr_dur) > (1.0 / 30.0 + 1e-4):
                    errors.append(
                        f"index.html duration ({comp_dur:.3f}s) does not match cuts_resolved.json ({cr_dur:.3f}s)."
                    )
            except (json.JSONDecodeError, ValueError) as exc:
                errors.append(f"Invalid cuts_resolved.json: {exc}")

    # 5. Asset existence + image size (< 2 MB)
    all_refs: list[tuple[str, str]] = list(parser.asset_refs)
    for u in extract_css_urls(css_text):
        all_refs.append(("window.css url()", u))
    for blk in parser.style_blocks:
        for u in extract_css_urls(blk):
            all_refs.append(("index.html <style> url()", u))

    checked_images: set[Path] = set()
    for origin, raw_ref in all_refs:
        if not is_local_ref(raw_ref):
            continue
        rel = clean_ref_path(raw_ref)
        if not rel:
            continue
        target = (project_dir / rel).resolve()
        if not target.is_file():
            errors.append(f"Missing local asset referenced by {origin}: {rel}")
            continue
        if target.suffix.lower() in IMAGE_EXTS and target not in checked_images:
            checked_images.add(target)
            size = target.stat().st_size
            if size >= MAX_IMAGE_BYTES:
                errors.append(
                    f"Image {rel} is {size / (1024 * 1024):.2f} MB (>= 2.00 MB limit); optimize with prep_assets.py image."
                )

    # 6. Video & Audio clip checks (unique data-track-index, valid bounds, 30fps CFR)
    seen_tracks: dict[int, str] = {}
    probed_videos: dict[Path, Optional[dict]] = {}

    for idx, clip in enumerate(parser.clips):
        tag = clip["tag"]
        attrs = clip["attrs"]
        cid = attrs.get("id") or f"{tag}#{idx}"
        ti_raw = attrs.get("data-track-index")
        if ti_raw is None or ti_raw == "":
            errors.append(f"Clip <{tag} id={cid!r}> missing data-track-index.")
        else:
            try:
                ti = int(ti_raw)
                if ti in seen_tracks:
                    errors.append(
                        f"Duplicate data-track-index={ti} on <{tag} id={cid!r}> (already used by {seen_tracks[ti]})."
                    )
                else:
                    seen_tracks[ti] = f"<{tag} id={cid!r}>"
            except ValueError:
                errors.append(f"Non-integer data-track-index={ti_raw!r} on <{tag} id={cid!r}>.")

        try:
            st = float(attrs.get("data-start", ""))
            dur = float(attrs.get("data-duration", ""))
            if st < 0 or dur <= 0:
                errors.append(f"Clip <{tag} id={cid!r}> has invalid timing data-start={st}, data-duration={dur}.")
            elif comp_dur is not None and (st + dur) > comp_dur + (1.0 / 30.0 + 1e-4):
                errors.append(
                    f"Clip <{tag} id={cid!r}> end ({st + dur:.3f}s) exceeds composition duration ({comp_dur:.3f}s)."
                )
        except ValueError:
            errors.append(f"Clip <{tag} id={cid!r}> missing or non-numeric data-start / data-duration.")

        if tag == "video":
            src = clean_ref_path(attrs.get("src", ""))
            if src and is_local_ref(src):
                vpath = (project_dir / src).resolve()
                if vpath.is_file():
                    if vpath not in probed_videos:
                        probed_videos[vpath] = ffprobe_stream(vpath)
                    info = probed_videos[vpath]
                    if info is None:
                        errors.append(f"Could not probe video clip {src} with ffprobe.")
                    else:
                        avg_fps = Fraction(info["avg_frame_rate"])
                        r_fps = Fraction(info.get("r_frame_rate") or info["avg_frame_rate"])
                        if avg_fps != 30 or r_fps != 30:
                            errors.append(
                                f"Video clip {src} is not exact 30fps CFR (avg={info['avg_frame_rate']}, r={info.get('r_frame_rate')})."
                            )

    # 7. captions.js validation
    try:
        cues = parse_cues_from_js(caps_text)
    except ValueError as exc:
        errors.append(f"Failed to parse captions.js cues: {exc}")
        cues = []

    prev_ef: Optional[int] = None
    for idx, cue in enumerate(cues):
        if not isinstance(cue, list) or len(cue) != 5:
            errors.append(f"captions.js cue #{idx} must be [sf, ef, slot, text, pill], got {cue!r}")
            continue
        sf, ef, slot, text, pill = cue
        if not isinstance(sf, (int, float)) or not isinstance(ef, (int, float)):
            errors.append(f"captions.js cue #{idx} frame bounds must be numeric: {sf!r}, {ef!r}")
            continue
        if sf < 0 or ef <= sf:
            errors.append(f"captions.js cue #{idx} invalid frame range {sf}..{ef}")
        if total_frames is not None and ef > total_frames:
            errors.append(f"captions.js cue #{idx} end frame {ef} exceeds total_frames {total_frames}")
        if prev_ef is not None and sf < prev_ef:
            errors.append(f"captions.js cue #{idx} overlaps previous cue ({sf} < {prev_ef})")
        prev_ef = int(ef)

        if slot not in VALID_SLOTS:
            errors.append(f"captions.js cue #{idx} invalid slot {slot!r} (expected mid|below|full)")
        if not isinstance(text, str) or not text.strip():
            errors.append(f"captions.js cue #{idx} has empty text.")
        else:
            if len(text) > 42:
                warnings.append(f"captions.js cue #{idx} text is long ({len(text)} chars > 42): {text!r}")
            if pill is not None:
                if not isinstance(pill, str):
                    errors.append(f"captions.js cue #{idx} pill must be string or null.")
                elif pill and pill not in text:
                    warnings.append(
                        f"captions.js cue #{idx} pill {pill!r} not found in cue text {text!r}"
                    )

    # 8. Spotlight .s2-zoom sanity checks
    if re.search(r"\.s2-zoom\s+img\s*\{[^}]*object-fit\s*:\s*cover", css_text, re.DOTALL):
        errors.append("window.css sets object-fit: cover on .s2-zoom img (breaks spotlight alignment).")

    css_s2_block = ""
    m_s2 = re.search(r"\.s2-zoom\s*\{([^}]*)\}", css_text, re.DOTALL)
    if m_s2:
        css_s2_block = m_s2.group(1)

    for zimg in parser.s2_zoom_imgs:
        if re.search(r"object-fit\s*:\s*cover", zimg["img_style"]):
            errors.append("Inline style sets object-fit: cover on .s2-zoom img (breaks spotlight alignment).")
        src = clean_ref_path(zimg["src"])
        if src and is_local_ref(src):
            ipath = (project_dir / src).resolve()
            if ipath.is_file():
                info = ffprobe_stream(ipath)
                if info and info.get("width") and info.get("height"):
                    nat_ar = int(info["width"]) / int(info["height"])
                    zw = extract_px_dim(zimg["zoom_style"], "width") or extract_px_dim(css_s2_block, "width")
                    zh = extract_px_dim(zimg["zoom_style"], "height") or extract_px_dim(css_s2_block, "height")
                    if zw and zh:
                        box_ar = zw / zh
                        if abs(box_ar - nat_ar) / nat_ar > 0.04:
                            warnings.append(
                                f".s2-zoom container ({zw:g}x{zh:g}, AR={box_ar:.3f}) differs from "
                                f"{src} native AR ({info['width']}x{info['height']}, AR={nat_ar:.3f}); "
                                "use prep_assets.py spotlight."
                            )

    return errors, warnings


def main() -> None:
    t0 = time.monotonic()
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("project_dir", type=Path, help="HyperFrames project directory to lint")
    p.add_argument("--cuts-resolved", type=Path, help="Optional cuts_resolved.json to validate duration")
    p.add_argument("--preset", choices=["tight", "deep"], default="tight", help="Duration preset (tight=30s, deep=60s)")
    p.add_argument("--strict", action="store_true", help="Treat warnings as errors")
    args = p.parse_args()

    errors, warnings = lint_project(args.project_dir.resolve(), args.cuts_resolved, args.preset)
    elapsed_ms = (time.monotonic() - t0) * 1000.0

    for w in warnings:
        print(f"WARN:  {w}")
    for e in errors:
        print(f"ERROR: {e}")

    failed = bool(errors) or (args.strict and bool(warnings))
    status = "FAIL" if failed else "PASS"
    print(
        f"{status}: {args.project_dir} ({len(errors)} errors, {len(warnings)} warnings, "
        f"preset={args.preset}, {elapsed_ms:.0f}ms)"
    )
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
