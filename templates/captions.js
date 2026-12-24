// Replace with frame-exact cues from voice_words.json (30 fps)
// Format: [startFrame, endFrame, slot ('mid'|'below'|'full'), text, pillWordOrNull]
const cues = [
  [0,   60,  'mid',   'Replace with your hook',         'hook'],
  [60,  150, 'below', 'Show your real proof',           'proof'],
  [150, 240, 'mid',   'Show the exact prompt',          'prompt'],
  [240, 330, 'full',  'Deliver your takeaway line',     'takeaway'],
];

function addCaptions(timeline, container, duration, fps = 30) {
  if (!Array.isArray(cues) || !container) return;
  cues.forEach(([sf, ef, slot, text, accent]) => {
    const start = sf / fps;
    const end = Math.min(duration, ef / fps);
    if (start >= duration) return;
    if (start < 0 || end <= start) throw Error(`Invalid caption range: ${sf}..${ef}`);

    const line = document.createElement('div');
    line.className = `cap-line slot-${slot}`;

    const host = document.createElement('span');
    if (slot === 'full') host.className = 'cap-bg';

    const pos = accent ? text.indexOf(accent) : -1;
    if (pos < 0) {
      host.textContent = text;
    } else {
      const pill = document.createElement('span');
      pill.className = 'cap-pill';
      pill.textContent = accent;
      host.append(text.slice(0, pos), pill, text.slice(pos + accent.length));
    }
    line.append(host);
    container.append(line);

    timeline.set(line, { visibility: 'visible', opacity: 1 }, start)
      .from(line, { y: 12, scale: 0.96, duration: Math.min(0.10, end - start), ease: 'power2.out' }, start)
      .set(line, { visibility: 'hidden', opacity: 0 }, end);
  });
}
