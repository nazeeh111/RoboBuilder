'use strict';
// The same first frame and the same legal menu initialize every candidate.
// Stop at an irrevocable decision. No target results are inputs.
const PreloadReader = (() => {
  const detector = typeof module === 'undefined' ? WheelReader : require('./passage-reader.js');
  const hex = Array.from({ length: 256 }, (_, i) => i.toString(16).padStart(2, '0'));
  function cover(lo, hi) {
    const values = [];
    for (let x = Math.floor(lo + 0.5 - 1e-7); x <= Math.floor(hi + 0.5 + 1e-7); x++) values.push(x);
    return values;
  }
  function view(cal, frame, guard) {
    const { a, b } = cal,
      span = { P88: 88, P96: 96 }[frame],
      e = 2;
    if (!span) throw Error('Match the exact P88 or P96 design.');
    const w = detector.window(cal, frame),
      nom = [...w.x, w.y[2], w.y[3] - w.y[2]],
      all = [nom];
    if (guard) {
      const s = (b[0] - a[0]) / 352,
        lo = Math.abs(s) - (2 * e) / 352,
        hi = Math.abs(s) + (2 * e) / 352;
      if (lo < 0.12 || hi > 0.4 || [a, b].some(([x, y]) => x < e || y < e || x >= 320 - e || y >= 180 - e))
        throw Error(
          'Leave room for two pixels of placement error around both marks and check the camera scale.',
        );
      const mid = (a[1] + b[1]) / 2,
        xs = [-75, 0, 98].map((d) => a[0] + s * (span + 16 + 31.32 + d)).map((x) => cover(x - e, x + e));
      const ys = cover(mid - e - hi * 31.32, mid + e - lo * 31.32),
        strides = new Set(cover((lo * 31.32) / 3, (hi * 31.32) / 3).map((v) => Math.max(1, v)));
      for (const x of xs[0])
        for (const m of xs[1])
          for (const b0 of xs[2])
            for (const y of ys)
              for (const t of strides) {
                if (y - 2 * t < 1 || y + 2 * t >= 179 || Math.min(x, m, b0) < 2 || Math.max(x, m, b0) >= 318)
                  throw Error('The uncertain strips extend outside the image.');
                const v = [x, m, b0, y, t];
                if (!v.every((q, j) => q === nom[j])) all.push(v);
              }
    }
    const locations = [],
      areas = [],
      ids = new Map(),
      strips = new Map();
    function area(x, y, t) {
      const k = [x, y, t].join(':');
      if (!strips.has(k)) {
        const strip = [];
        for (let i = -2; i <= 2; i++)
          for (let j = -1; j <= 1; j++) {
            const p = (y + i * t) * 320 + x + j;
            if (!ids.has(p)) {
              ids.set(p, locations.length);
              locations.push(p);
            }
            strip.push(ids.get(p));
          }
        strips.set(k, areas.length);
        areas.push(strip);
      }
      return strips.get(k);
    }
    const groups = all.map(([x, m, b0, y, t]) => [area(x, y, t), area(m, y, t), area(b0, y, t)]);
    return { locations, groups, areas };
  }
  function check(data, settings, frame, slots, mode, raw = false) {
    if (
      !['guard', 'first', 'live'].includes(mode) ||
      !slots.length ||
      slots.at(-1) !== 3050 ||
      slots.some((s, i) => ![2650, 2750, 2850, 2900, 3000, 3050].includes(s) || (i && s <= slots[i - 1]))
    )
      throw Error('Invalid preloaded menu.');
    const guarded = mode === 'guard',
      model = view(settings, frame, guarded);
    const { locations, areas, groups } = model;
    const last = mode === 'first' ? 24 : slots.length > 1 ? Math.floor(slots.at(-2) / 125) - 1 : 0;
    const active = groups.map(() => ({ patches: [], votes: [] })),
      samples = [],
      seen = [];
    let event = null;
    for (let f = 0; f <= last; f++) {
      const image = data[f];
      if (!image) throw Error('The recording ends before the camera decision.');
      if (!raw && image.length !== 320 * 180 * 4) throw Error('Unexpected frame size.');
      const values = raw
        ? Array.from(image)
        : locations.map((p) => {
            const j = p * 4;
            return (77 * image[j] + 150 * image[j + 1] + 29 * image[j + 2] + 128) >> 8;
          });
      if (values.length !== locations.length) throw Error('Unexpected sample count.');
      samples.push(values.map((v) => hex[v]).join(''));
      const strips = areas.map((ids) => ids.map((i) => values[i]));
      let reason = null;
      for (let k = 0; k < groups.length; k++) {
        const state = active[k];
        if (state.event) continue;
        const [i, j, b] = groups[k];
        detector.tick(state, [strips[i], strips[j], strips[b]], slots);
        if (state.event) {
          if (state.event.reason === 'crossing') seen.push(f);
          else reason = reason ?? state.event.reason;
        }
      }
      if (!reason && seen.length === groups.length) reason = 'all observed';
      if (!reason && f === last) reason = 'keep preloaded brake';
      if (reason) {
        const crossed = reason === 'all observed';
        const ms = crossed ? (slots.find((t) => t >= 125 * (f + 1)) ?? 3050) : 3050;
        event = {
          mode,
          frame: f,
          ms,
          reason,
          advanced: ms < 3050,
          crossed,
          earliest: seen[0] ?? null,
          latest: seen.at(-1) ?? null,
          events: seen.length,
          windows: groups.length,
        };
        break;
      }
    }
    return { frame, small: false, settings, event, samples, trials: [active[0]], nominal: event, ms: event.ms };
  }
  function record(frame, sha, tracks) {
    const observations = {};
    for (const [label, t] of Object.entries(tracks)) {
      const { a, b, go_frame } = t.settings;
      observations[label] = { sha256: t.sha256, a, b, go_frame, samples: t.samples, event: t.event };
    }
    return {
      format: 'preload-reading-1',
      dry_only: true,
      physical_pass: null,
      frame,
      design_sha256: sha,
      observations,
      program_ms: tracks.retry?.event.ms ?? null,
    };
  }
  return { view, check, record };
})();
if (typeof module !== 'undefined') module.exports = PreloadReader;
