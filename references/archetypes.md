# Shot Archetypes — Copy-Paste HTML, CSS Classes & GSAP Patterns

Use this reference when authoring or customizing `index.html` manually (without `storyboard.json`). Every class below is pre-styled in `templates/window.css` for **Light Blueprint**, **Full Dark Blueprint**, **single-hex `--accent` rebranding**, and **Faceless mode** (`main.mode-faceless`).

> **Fast-track tip:** Prefer writing a declarative `storyboard.json` and compiling with `scripts/build_storyboard.py` — see [storyboard-schema.md](storyboard-schema.md). Reach for these snippets when hand-crafting custom beats or tweaking compiled HTML.

## Shared Timeline Helper

```js
// showScene(id, startF, endF, hasPip)
// - hasPip = true  -> split-screen with #pip-layer visible (auto-ignored in mode-faceless)
// - hasPip = false -> centered card with #pip-layer hidden
function showScene(id, startF, endF, hasPip) {
  tl.set(id, { visibility: 'visible', opacity: 1 }, F(startF));
  if (hasPipLayer) {
    tl.set('#pip-layer', { visibility: hasPip ? 'visible' : 'hidden', opacity: hasPip ? 1 : 0 }, F(startF));
  }
  tl.set(id, { visibility: 'hidden', opacity: 0 }, F(endF));
}
```

---

## 1. `#s1` Hero Product Card (`hero`)

Split-screen opener (`hasPip = true`). In `mode-faceless`, `.split-card` expands automatically to `952×972px`.

```html
<section id="s1" class="scene">
  <div class="split-card figma-box s1-card" id="s1-card">
    <div class="figma-tag">Tool Name</div>
    <span class="h tl"></span><span class="h tr"></span>
    <span class="h bl"></span><span class="h br"></span>
    <div class="s1-inner">
      <!-- Real product screenshot or logo: <img src="hero.jpg" alt="Product"> -->
      <div class="s1-title">Your Product</div>
      <div class="s1-sub">One-line capability subtitle</div>
      <div class="s1-badge" id="s1-badge">
        <span>Cleaned</span>
        <span class="num">4,200 emails</span>
      </div>
    </div>
    <svg class="cursor" id="s1-cursor" viewBox="0 0 32 32" style="right:36px;bottom:34px;">
      <path d="M6 3L25 16.5L16.2 18.2L20.5 27.2L16.8 29L12.5 20L6 24.5V3Z"
            fill="#0D0E12" stroke="#FFFFFF" stroke-width="2.2" stroke-linejoin="round"/>
    </svg>
  </div>
</section>
```

```js
showScene('#s1', 0, 90, true);
tl.from('#s1-card', { y: 36, scale: 0.94, duration: 0.34, ease: 'back.out(1.25)' }, F(0))
  .from('#s1-cursor', { x: 140, y: 110, opacity: 0, duration: 0.50, ease: 'power3.out' }, F(4))
  .from('#s1-badge', { y: 24, scale: 0.9, opacity: 0, duration: 0.30, ease: 'back.out(1.4)' }, F(16));
```

---

## 2. `#s2` Spotlight Proof Card (`spotlight`)

Centered card (`hasPip = false`). Always compute exact `.s2-zoom` dimensions, `.s2-focus-ring`, `.s2-dim`, and `transform-origin` via `scripts/prep_assets.py spotlight` — never use `object-fit: cover`.

```html
<section id="s2" class="scene">
  <div class="center-card figma-box" id="s2-card">
    <div class="figma-tag">Verified Proof</div>
    <span class="h tl"></span><span class="h tr"></span>
    <span class="h bl"></span><span class="h br"></span>
    <div class="mac-bar dark">
      <span class="dot r"></span><span class="dot y"></span><span class="dot g"></span>
      <span class="mac-title">app — dashboard</span>
    </div>
    <div class="s2-wrap">
      <div class="s2-zoom" id="s2-zoom" style="width:952px;height:595px;transform-origin:84% 16%;">
        <img src="proof.jpg" alt="Real proof screenshot">
        <div class="s2-dim" id="s2-dim"></div>
        <div class="s2-focus-ring" id="s2-ring"></div>
      </div>
      <div class="s2-callout" id="s2-callout">
        <div class="metric-pill">10,482</div>
        <div class="metric-sub">verified rows</div>
      </div>
    </div>
  </div>
</section>
```

```js
showScene('#s2', 90, 210, false);
tl.to('#s2-zoom', { scale: 2.2, duration: 0.55, ease: 'power3.inOut' }, F(98))
  .to('#s2-dim', { opacity: 1, duration: 0.40, ease: 'power2.out' }, F(104))
  .to('#s2-ring', { opacity: 1, duration: 0.25, ease: 'power2.out' }, F(108))
  .from('#s2-callout', { y: 28, opacity: 0, duration: 0.30, ease: 'back.out(1.3)' }, F(114));
```

---

## 3. `#s3` Workspace / Context Card (`workspace`)

Split-screen (`hasPip = true`) with a live green-dot status pill.

```html
<section id="s3" class="scene">
  <div class="split-card figma-box s3-card" id="s3-card">
    <div class="figma-tag">Workspace</div>
    <span class="h tl"></span><span class="h tr"></span>
    <span class="h bl"></span><span class="h br"></span>
    <div class="s3-inner">
      <div class="mac-bar">
        <span class="dot r"></span><span class="dot y"></span><span class="dot g"></span>
        <span class="mac-title">workspace — live</span>
      </div>
      <div class="s3-media">
        <img src="workspace.jpg" alt="Workspace">
        <div class="s3-status" id="s3-status">
          <span class="status-dot"></span><span>Connected</span>
        </div>
      </div>
    </div>
  </div>
</section>
```

```js
showScene('#s3', 210, 290, true);
tl.from('#s3-card', { y: 30, scale: 0.95, duration: 0.32, ease: 'back.out(1.25)' }, F(210))
  .from('#s3-status', { y: -14, opacity: 0, duration: 0.28, ease: 'power2.out' }, F(218));
```

---

## 4. `#s4` Native Connector Diagram (`connector`)

Centered illustrative diagram (`hasPip = false`). Clearly styled as a schematic diagram — never disguised as a fake screen recording.

```html
<section id="s4" class="scene">
  <div class="center-card figma-box s4-card" id="s4-card">
    <div class="figma-tag">Architecture</div>
    <span class="h tl"></span><span class="h tr"></span>
    <span class="h bl"></span><span class="h br"></span>
    <div class="s4-diagram">
      <div class="s4-eyebrow">NATIVE INTEGRATION</div>
      <div class="s4-nodes">
        <div class="conn-node active" id="s4-left">
          <div class="conn-icon">AI</div>
          <div class="conn-name">Assistant</div>
          <div class="conn-role">Local Agent</div>
        </div>
        <div class="conn-bridge" id="s4-bridge">
          <div class="conn-line"></div>
          <div class="conn-pill">CONNECTOR</div>
        </div>
        <div class="conn-node" id="s4-right">
          <div class="conn-icon">M</div>
          <div class="conn-name">Gmail</div>
          <div class="conn-role">Read / Archive</div>
        </div>
      </div>
      <div class="s4-toggle-row" id="s4-toggle">
        <div>
          <div class="s4-toggle-label">Native Connector Enabled</div>
          <div class="s4-toggle-sub">Scoped OAuth • Zero passwords shared</div>
        </div>
        <div class="toggle-track on"><div class="toggle-knob"></div></div>
      </div>
    </div>
  </div>
</section>
```

```js
showScene('#s4', 290, 380, false);
tl.from('#s4-left', { x: -30, opacity: 0, duration: 0.30, ease: 'power2.out' }, F(292))
  .from('#s4-bridge', { scaleX: 0.4, opacity: 0, duration: 0.30, ease: 'power2.out' }, F(298))
  .from('#s4-right', { x: 30, opacity: 0, duration: 0.30, ease: 'power2.out' }, F(304))
  .from('#s4-toggle', { y: 20, opacity: 0, duration: 0.28, ease: 'back.out(1.3)' }, F(314));
```

---

## 5. `#s5` Dark Prompt / Terminal Window (`prompt`)

Split-screen (`hasPip = true`). **Always** drive typing via a deterministic GSAP proxy object (never `setInterval`, which breaks frame-accurate capture and fails `lint_project.py`).

```html
<section id="s5" class="scene">
  <div class="split-card figma-box s5-card" id="s5-card">
    <div class="figma-tag">Prompt</div>
    <span class="h tl"></span><span class="h tr"></span>
    <span class="h bl"></span><span class="h br"></span>
    <div class="mac-bar dark">
      <span class="dot r"></span><span class="dot y"></span><span class="dot g"></span>
      <span class="mac-title">agent — prompt</span>
    </div>
    <div class="s5-body">
      <div class="prompt-eyebrow"><span>●</span><span>PROMPT</span></div>
      <div class="prompt-box"><span id="s5-typed"></span><span class="prompt-caret"></span></div>
      <div class="chip-row">
        <div class="filter-chip" id="s5-chip1">scope:inbox</div>
        <div class="filter-chip" id="s5-chip2">older_than:90d</div>
        <div class="filter-chip" id="s5-chip3">action:trash</div>
      </div>
    </div>
  </div>
</section>
```

```js
showScene('#s5', 380, 500, true);
const promptText = 'Find unread promo emails older than 90 days and move them to Trash.';
const typer = { n: 0 };
const typedEl = document.getElementById('s5-typed');
tl.to(typer, {
  n: promptText.length, duration: 2.2, ease: 'none',
  onUpdate: () => { typedEl.textContent = promptText.slice(0, Math.round(typer.n)); }
}, F(384))
  .from('#s5-chip1', { scale: 0.85, opacity: 0, duration: 0.20, ease: 'back.out(1.6)' }, F(410))
  .from('#s5-chip2', { scale: 0.85, opacity: 0, duration: 0.20, ease: 'back.out(1.6)' }, F(430))
  .from('#s5-chip3', { scale: 0.85, opacity: 0, duration: 0.20, ease: 'back.out(1.6)' }, F(450));
```

---

## 6. `#s6` Reaction / Mascot Card (`reaction`)

Centered personality beat (`hasPip = false`), typically 1–2 seconds (30–60 frames).

```html
<section id="s6" class="scene">
  <div class="center-card figma-box s6-card" id="s6-card">
    <div class="figma-tag">Reaction</div>
    <span class="h tl"></span><span class="h tr"></span>
    <span class="h bl"></span><span class="h br"></span>
    <div class="s6-inner">
      <div class="s6-bubble" id="s6-bubble">Wait… it finished in 18 seconds?!</div>
      <div class="s6-avatar" id="s6-avatar">
        <!-- Or real avatar image: <img src="mascot.png" alt="Mascot"> -->
        <span>⚡</span>
      </div>
      <div class="s6-sub">Zero manual clicking</div>
    </div>
  </div>
</section>
```

```js
showScene('#s6', 500, 545, false);
tl.from('#s6-bubble', { y: 22, scale: 0.9, opacity: 0, duration: 0.28, ease: 'back.out(1.5)' }, F(502))
  .from('#s6-avatar', { scale: 0.85, opacity: 0, duration: 0.28, ease: 'back.out(1.4)' }, F(506));
```

---

## 7. `#s7` Metrics + Receipt Payoff Card (`metrics_receipt`)

Centered proof payoff (`hasPip = false`) with two stat tiles (`.stat-tile.primary` + `.stat-tile`) above a cropped real receipt preview + dark scrim + monospace verification bar.

```html
<section id="s7" class="scene">
  <div class="center-card figma-box s7-card" id="s7-card">
    <div class="figma-tag">Payoff</div>
    <span class="h tl"></span><span class="h tr"></span>
    <span class="h bl"></span><span class="h br"></span>
    <div class="s7-body">
      <div class="s7-stats">
        <div class="stat-tile primary" id="s7-stat1">
          <div class="stat-val">18s</div>
          <div class="stat-lbl">ELAPSED TIME</div>
        </div>
        <div class="stat-tile" id="s7-stat2">
          <div class="stat-val">4,200</div>
          <div class="stat-lbl">IN TRASH FOLDER</div>
        </div>
      </div>
      <div class="s7-receipt">
        <img src="receipt.jpg" alt="Real verification screenshot">
        <div class="s7-receipt-scrim"></div>
        <div class="s7-verify-bar">
          <span class="s7-verify-dot">✓</span>
          <span>VERIFIED • REAL SCREENSHOT RECEIPT</span>
        </div>
      </div>
    </div>
  </div>
</section>
```

```js
showScene('#s7', 545, 635, false);
tl.from('#s7-stat1', { y: 20, opacity: 0, duration: 0.26, ease: 'back.out(1.4)' }, F(547))
  .from('#s7-stat2', { y: 20, opacity: 0, duration: 0.26, ease: 'back.out(1.4)' }, F(553));
```

---

## 8. `#s8` Advantages Checklist Card (`checklist`)

Split-screen (`hasPip = true`) with optional side visual (`.s8-layout` + `.s8-visual`) or full-width `.adv-list.no-bar` and 3–4 checkmark rows.

```html
<section id="s8" class="scene">
  <div class="split-card figma-box s8-card" id="s8-card">
    <div class="figma-tag">Why It Wins</div>
    <span class="h tl"></span><span class="h tr"></span>
    <span class="h bl"></span><span class="h br"></span>
    <div class="s8-layout no-bar">
      <!-- Optional side visual: <div class="s8-visual"><img src="thumb.jpg" alt=""></div> -->
      <div class="adv-list no-bar">
        <div class="adv-item" id="s8-i1"><span class="adv-check">✓</span><span class="adv-txt">Runs 100% locally</span></div>
        <div class="adv-item" id="s8-i2"><span class="adv-check">✓</span><span class="adv-txt">Zero manual filters</span></div>
        <div class="adv-item" id="s8-i3"><span class="adv-check">✓</span><span class="adv-txt">Reversible via Trash</span></div>
      </div>
    </div>
  </div>
</section>
```

```js
showScene('#s8', 635, 725, true);
tl.from('#s8-i1', { x: -26, opacity: 0, duration: 0.24, ease: 'power2.out' }, F(638))
  .from('#s8-i2', { x: -26, opacity: 0, duration: 0.24, ease: 'power2.out' }, F(652))
  .from('#s8-i3', { x: -26, opacity: 0, duration: 0.24, ease: 'power2.out' }, F(666));
```

---

## 9. `#s9` Screen-Recording / B-Roll Card (`broll`)

Centered (`hasPip = false`) or split (`hasPip = true`) muted 30fps CFR video inside macOS window chrome. Always normalize with `scripts/prep_assets.py broll` and assign a **unique `data-track-index`** across all `<video class="clip">` / `<audio class="clip">` tags.

- Use `.fit-contain` (default) for app/terminal recordings so edges never clip.
- Use `.fit-cover` for edge-to-edge fill.

```html
<section id="s9" class="scene">
  <div class="center-card figma-box s9-card" id="s9-card">
    <div class="figma-tag">Live Demo</div>
    <span class="h tl"></span><span class="h tr"></span>
    <span class="h bl"></span><span class="h br"></span>
    <div class="s9-shell">
      <div class="mac-bar dark">
        <span class="dot r"></span><span class="dot y"></span><span class="dot g"></span>
        <span class="mac-title">terminal — 2x visual speed</span>
      </div>
      <div class="s9-wrap">
        <video class="clip s9-video fit-contain" id="s9-video"
               data-start="12.0" data-duration="4.5" data-track-index="3"
               src="broll_demo.mp4" muted playsinline></video>
        <div class="s9-badge"><span class="rec-dot"></span><span>Real Recording</span></div>
      </div>
    </div>
  </div>
</section>
```

```js
showScene('#s9', 360, 495, false);
tl.from('#s9-card', { y: 32, scale: 0.95, duration: 0.30, ease: 'back.out(1.25)' }, F(360));
```

---

## 10. `#fullcam-wrap` Full-Frame Speaker Close (`fullcam`)

Talking-head pattern-interrupt hard cut right before the end card. Hides `#top-banner` and `#pip-layer`; pair with `.slot-full` captions.

```html
<div id="fullcam-wrap">
  <video class="clip" id="fullcam" data-start="0" data-duration="{{duration}}"
         data-track-index="1" src="camera_cut_1080.mp4" muted playsinline></video>
  <div class="fullcam-scrim"></div>
</div>
```

```js
tl.set('#top-banner', { visibility: 'hidden', opacity: 0 }, F(725))
  .set('#pip-layer', { visibility: 'hidden', opacity: 0 }, F(725))
  .set('#fullcam-wrap', { visibility: 'visible', opacity: 1 }, F(725))
  .set('#fullcam-wrap', { visibility: 'hidden', opacity: 0 }, F(endCardStart));
```

---

## 11. `#takeaway-wrap` Bold Closing Takeaway Card (`takeaway`)

Faceless / voiceover pattern-interrupt close right before the 4.0s end card (replaces `#fullcam-wrap` when there is no camera footage).

```html
<div id="takeaway-wrap">
  <div class="takeaway-box figma-box" id="takeaway-box">
    <div class="figma-tag">Key Takeaway</div>
    <span class="h tl"></span><span class="h tr"></span>
    <span class="h bl"></span><span class="h br"></span>
    <div class="takeaway-eyebrow">BOTTOM LINE</div>
    <div class="takeaway-headline">
      Ship reels in <span class="cap-pill">half the time</span> with local tools
    </div>
    <div class="takeaway-sub">Zero cloud uploads. 100% deterministic frames.</div>
    <div class="takeaway-pills">
      <span class="takeaway-pill">1080×1920 @ 30fps</span>
      <span class="takeaway-pill">Zero APIs</span>
    </div>
  </div>
</div>
```

```js
tl.set('#top-banner', { visibility: 'hidden', opacity: 0 }, F(725))
  .set('#takeaway-wrap', { visibility: 'visible', opacity: 1 }, F(725))
  .from('#takeaway-box', { y: 34, scale: 0.94, opacity: 0, duration: 0.34, ease: 'back.out(1.3)' }, F(725))
  .set('#takeaway-wrap', { visibility: 'hidden', opacity: 0 }, F(endCardStart));
```

---

## 12. `#endcard-wrap` Universal 4.0s End Card (`endcard`)

Holds for the final **4.00 seconds (120 frames)** while sidechain-ducked background music swells and fades out over the last `1.1s`.

```html
<div id="endcard-wrap">
  <div class="endcard-box figma-box" id="endcard-box">
    <div class="figma-tag">AI Tips &amp; Workflows</div>
    <span class="h tl"></span><span class="h tr"></span>
    <span class="h bl"></span><span class="h br"></span>
    <div class="endcard-title" id="ec-title">Follow for more</div>
    <div class="endcard-handle" id="ec-handle">your_handle</div>
    <div class="endcard-thanks" id="ec-thanks">Thanks for watching</div>
  </div>
</div>
```
