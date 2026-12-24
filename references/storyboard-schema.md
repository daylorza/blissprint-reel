# Declarative `storyboard.json` Schema (v1)

Compile any v1 `storyboard.json` into clean, hand-editable `index.html`, themed `window.css`, `captions.js`, and optional `sfx.json` via:

```bash
# Direct compilation into an existing project folder
python3 <SKILL>/scripts/build_storyboard.py storyboard.json --project out/hf-demo-v01 [--emit-sfx work/sfx.json]

# Or one-shot via scaffold.py (copies fonts, gsap, mix.wav, camera/presenter, then compiles)
python3 <SKILL>/scripts/scaffold.py out/hf-demo-v01 \
  --voice work/mix.wav --theme dark --accent "#7C3AED" --mode faceless --preset deep \
  --storyboard work/storyboard.json
```

All asset paths referenced inside `storyboard.json` (`media.*`, `image`, `src`, `icon`) are resolved relative to the `storyboard.json` directory (or absolute paths) and automatically copied into the project folder.

## Top-Level Fields

| Field | Type | Default | Description |
|---|---|---|---|
| `version` | `int` | `1` | Schema version (must be `1`) |
| `title` | `string` | `"Blissprint Reel"` | HTML `<title>` |
| `preset` | `"tight" \| "deep"` | `"tight"` | Duration cap (`tight`: 30s, `deep`: 60s) |
| `theme` | `"light" \| "dark"` | `"light"` | Light Blueprint (`#F5F5F5`) or Full Dark Blueprint (`#0C1017`) |
| `accent` | `string` (`#RRGGBB`) | `"#0D99FF"` | Single brand hex; `color_tokens.py` derives all accent tokens automatically |
| `mode` | `"cutout" \| "raw-pip" \| "faceless"` | inferred | Presenter layout mode (`faceless` omits PIP & camera requirements) |
| `handle` | `string` | `"your_handle"` | Default handle used for auto-appended or omitted `endcard.handle` |
| `fps` | `int` | `30` | Composition frame rate (must be `30` for delivery gate) |
| `total_frames` | `int` | inferred | Exact total frames (`voice_frames + end_card_frames` from `cuts_resolved.json`) |
| `end_card_frames` | `int` | `120` | End-card duration in frames (`120` = `4.0s`); auto-appends `endcard` beat if omitted |
| `banner` | `object` | `null` | Persistent top banner: `{ "visible": true, "line1": "...", "pill": "..." }` |
| `media` | `object` | `{}` | `{ "voice": "mix.wav", "camera": "camera_cut_1080.mp4", "presenter": "cutout.mov" }` |
| `sfx` | `object \| bool` | `{"enabled": true, "volume": 0.11}` | Auto-SFX config for major beat transitions (never on captions); set `false` to disable |
| `beats` | `array` | *(required)* | Ordered list of beat objects (half-open `[start_f, end_f)` frame ranges) |
| `captions` | `array` | *(optional)* | Optional cues: `[start_f, end_f, slot, text, pillOrNull]` or `{start_f, end_f, slot, text, pill}`. If omitted, keep/generate `captions.js` via `gen_captions.py`. |

## Common Beat Properties (All Beat Types)

| Field | Type | Description |
|---|---|---|
| `type` | `string` | One of the 12 beat types below |
| `start_f`, `end_f` | `int` | Half-open 30 fps frame window `[start_f, end_f)` (aliases: `start_frame`, `end_frame`) |
| `id` | `string` | Optional custom DOM id (defaults to `s1`..`s9`, `fullcam-wrap`, `takeaway-wrap`, `endcard-wrap`) |
| `layout` | `"split" \| "center" \| "full"` | Override default card layout (`faceless` auto-promotes `"split"` → `"center"`) |
| `pip` | `bool` | Override presenter PIP visibility (always `false` in `faceless` mode) |
| `banner` | `bool` | Override top banner visibility (defaults `false` on `fullcam`, `takeaway`, `endcard`) |
| `caption_slot` | `"mid" \| "below" \| "full"` | Optional slot hint consumed by `scripts/gen_captions.py --storyboard` |
| `sfx` | `bool \| string \| object` | Per-beat SFX override: `false`/`"none"` to mute, `"click"\|"pop"\|"whoosh"\|"chime"`, or `{ "sound": "pop", "volume": 0.12, "frame": 90 }` |

## Beat Type Reference (All 11 Shot Components + End Card)

| `type` | Default Layout | Specific Fields |
|---|---|---|
| `hero` | `split` | `tag`, `image` *(or `title`, `subtitle`)*, `badge_label`, `badge_value` *(or `badge: {label, value}`)*, `cursor` (`true`) |
| `spotlight` | `center` | `window_title`, `image`, `spotlight` *(drop-in JSON from `prep_assets.py spotlight`)* — or flat fields: `width` (`952`), `height` *(auto-probed if omitted)*, `box: {left, top, width, height}` *(pct)*, `origin` *(e.g. `"84% 16%"`)*, `scale` (`2.2`), `vignette: {cx, cy, rx, ry}`, `zoom_delay_f` (`10`) — plus `metric_pill`, `metric_sub` |
| `workspace` | `split` | `tag`, `window_title`, `image` *(or `title`, `subtitle`)*, `status` (`"Connected"`) |
| `connector` | `center` | `tag`, `eyebrow`, `left: {name, role, icon}`, `right: {name, role, icon}`, `connector_label` (`"CONNECTOR"`), `toggle_label`, `toggle_sub`, `toggle_on` (`true`) |
| `prompt` | `split` | `tag`, `window_title`, `eyebrow` (`"PROMPT"`), `text` *(deterministic GSAP-proxy typed)*, `typing_frames`, `chips: [...]` |
| `reaction` | `center` | `tag`, `bubble` *(or `quote`)*, `image` *(or `emoji` / `monogram`)*, `subtitle` |
| `metrics_receipt` | `center` | `tag`, `stats: [{value, label, primary}, {value, label}]`, `image` *(real cropped receipt)*, `verify_text` |
| `checklist` | `split` | `tag`, `window_title` *(optional)*, `image` *(optional side visual)*, `items: [...]` *(up to 4 rows)* |
| `broll` | `split` *(or set `"layout": "center"`)* | `tag`, `window_title`, `src` *(muted 30fps CFR MP4 from `prep_assets.py broll`)*, `fit` (`"contain"\|"cover"`, default `"contain"`), `badge`, `clip_start_f`, `clip_duration_f` |
| `fullcam` | `full` | No extra fields (hard cuts to `media.camera`; talking-head modes only) |
| `takeaway` | `full` | `tag`, `eyebrow`, `headline`, `highlight` *(substring wrapped in accent `.cap-pill`)*, `subtitle`, `pills: [...]` |
| `endcard` | `full` | `tag` (`"AI Tips & Workflows"`), `title` (`"Follow for more"`), `handle`, `thanks` (`"Thanks for watching"`) |

## Copy-Paste Example (`storyboard.json`)

```json
{
  "version": 1,
  "title": "Local AI Workflow Demo",
  "preset": "deep",
  "theme": "dark",
  "accent": "#7C3AED",
  "mode": "faceless",
  "handle": "your_handle",
  "fps": 30,
  "total_frames": 1350,
  "end_card_frames": 120,
  "banner": {
    "visible": true,
    "line1": "A local AI workflow that",
    "pill": "cleans 4,200 emails in 18s"
  },
  "media": {
    "voice": "mix.wav"
  },
  "sfx": {
    "enabled": true,
    "volume": 0.11
  },
  "beats": [
    {
      "type": "hero", "start_f": 0, "end_f": 90,
      "tag": "Local Agent", "image": "hero.jpg",
      "badge_label": "Cleaned", "badge_value": "4,200 emails"
    },
    {
      "type": "spotlight", "start_f": 90, "end_f": 210,
      "window_title": "inbox — verified count", "image": "proof.jpg",
      "width": 952, "height": 595,
      "box": { "left": 75.0, "top": 13.0, "width": 10.0, "height": 6.0 },
      "origin": "84% 16%", "scale": 2.2,
      "metric_pill": "4,200", "metric_sub": "unread promos",
      "sfx": "pop"
    },
    {
      "type": "workspace", "start_f": 210, "end_f": 300,
      "tag": "Workspace", "window_title": "agent — connected",
      "image": "workspace.jpg", "status": "Connected"
    },
    {
      "type": "connector", "start_f": 300, "end_f": 420,
      "tag": "Architecture", "eyebrow": "NATIVE INTEGRATION",
      "left": { "name": "Agent", "role": "Local Runner", "icon": "✦" },
      "right": { "name": "Gmail", "role": "Scoped OAuth", "icon": "M" },
      "connector_label": "CONNECTOR",
      "toggle_label": "Native connector enabled",
      "toggle_sub": "Illustrative diagram — zero passwords shared",
      "toggle_on": true
    },
    {
      "type": "prompt", "start_f": 420, "end_f": 570,
      "tag": "Prompt", "window_title": "agent — prompt",
      "text": "Move unread promo emails older than 90 days to Trash.",
      "chips": ["scope:inbox", "older_than:90d", "action:trash"]
    },
    {
      "type": "broll", "start_f": 570, "end_f": 750, "layout": "center",
      "tag": "Live Demo", "window_title": "terminal — 2x visual speed",
      "src": "broll_run.mp4", "fit": "contain", "badge": "Real Recording"
    },
    {
      "type": "reaction", "start_f": 750, "end_f": 810,
      "tag": "Speed", "bubble": "Done in 18 seconds flat.",
      "emoji": "⚡", "subtitle": "Zero manual clicking"
    },
    {
      "type": "metrics_receipt", "start_f": 810, "end_f": 960,
      "tag": "Verified Result",
      "stats": [
        { "value": "18s", "label": "ELAPSED TIME", "primary": true },
        { "value": "4,200", "label": "IN TRASH FOLDER" }
      ],
      "image": "receipt.jpg", "verify_text": "VERIFIED REAL RECEIPT"
    },
    {
      "type": "checklist", "start_f": 960, "end_f": 1080,
      "tag": "Why It Wins",
      "items": ["100% local execution", "Zero manual rules", "Reversible in Trash"]
    },
    {
      "type": "takeaway", "start_f": 1080, "end_f": 1230,
      "tag": "Key Takeaway", "eyebrow": "BOTTOM LINE",
      "headline": "Automate boring inbox triage in seconds",
      "highlight": "in seconds",
      "subtitle": "Keep full control with local tools.",
      "pills": ["1.0x Real Voice", "Zero Paid APIs"]
    },
    {
      "type": "endcard", "start_f": 1230, "end_f": 1350,
      "tag": "AI Tips & Workflows", "title": "Follow for more",
      "handle": "your_handle", "thanks": "Thanks for watching"
    }
  ],
  "captions": [
    [0, 88, "below", "This local workflow cleaned 4,200 emails", "4,200"],
    [90, 208, "below", "Here is the real inbox count before running", "real"]
  ]
}
```

> For talking-head reels (`"mode": "cutout"` or `"raw-pip"`), include `"camera": "camera_cut_1080.mp4"` (and `"presenter": "cutout.mov"` for cutout) inside `"media"`, omit `"captions"` if generating with `gen_captions.py --storyboard storyboard.json`, and swap the `takeaway` beat for `{"type": "fullcam", "start_f": 1080, "end_f": 1230}` with `"full"` captions.
