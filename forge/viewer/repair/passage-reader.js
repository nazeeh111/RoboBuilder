'use strict';
// This module gets drawing dimensions and pixels only. There are no simulation records.
const WheelReader = (() => {
  const spans = { B88: 88, D112: 112, SF104: 104, P88: 88, P96: 96 };
  function window(cal, frame, small = false) {
    const { a, b } = cal,
      span = spans[frame];
    if (!span || (small && frame === 'B88')) throw Error('Choose a supported frame and wheel.');
    for (const p of [a, b])
      if (
        !p ||
        p.length !== 2 ||
        !p.every(Number.isFinite) ||
        p[0] < 0 ||
        p[0] >= 320 ||
        p[1] < 0 ||
        p[1] >= 180
      )
        throw Error('Place A and B on the level landing.');
    const s = (b[0] - a[0]) / 352;
    if (Math.abs(s) < 0.12 || Math.abs(s) > 0.4 || Math.abs(a[1] - b[1]) > 3)
      throw Error(
        'Use a level 352 mm landing spanning 43 to 140 pixels. Mount the camera square to the course.',
      );
    function make(r) {
      const x = a[0] + (span + 16 + r) * s,
        y = (a[1] + b[1]) / 2 - Math.abs(s) * r,
        step = Math.max(1, Math.round((Math.abs(s) * r) / 3));
      const xs = [-75, 0, 98].map((d) => Math.round(x + d * s)),
        ys = [-2, -1, 0, 1, 2].map((d) => Math.round(y) + step * d);
      if (xs.some((v) => v < 2 || v >= 318) || ys[0] < 1 || ys[4] >= 179)
        throw Error('Leave room around the wheel and landing in the picture.');
      return { x: xs, y: ys };
    }
    const large = make(31.32);
    return small ? make(21.6) : large;
  }
  function pixels(data, w) {
    if (data.length !== 320 * 180 * 4) throw Error('Use a 320 × 180 camera image.');
    return w.x.map((x) =>
      w.y.flatMap((y) =>
        [-1, 0, 1].map((d) => {
          let p = 4 * (y * 320 + x + d);
          return (77 * data[p] + 150 * data[p + 1] + 29 * data[p + 2] + 128) >> 8;
        }),
      ),
    );
  }
  const median = (x) => x.slice().sort((a, b) => a - b)[7];
  function tick(trial, patch, slots) {
    if (trial.event || trial.invalid) return;
    const f = trial.patches.length;
    trial.patches.push(patch);
    const diff = trial.patches[0].map((row, r) => row.map((v, i) => v - patch[r][i]));
    const shift = median(diff[2]),
      votes = diff.slice(0, 2).map((row) => row.filter((d) => d - shift >= 36).length);
    trial.votes.push([...votes, shift]);
    let reason;
    if (f === 0 && Math.min(median(patch[0]), median(patch[1])) < 68) reason = 'dark background';
    else if (Math.abs(shift) > 30 || diff[2].filter((v) => Math.abs(v - shift) > 42).length >= 7)
      reason = 'background changed';
    else if (f > 0 && votes[1] >= 5)
      reason = f >= 3 && trial.votes.slice(-5).some((n) => n[0] >= 5) ? 'crossing' : 'unconfirmed approach';
    else if (f === 31) reason = 'timeout';
    if (reason)
      trial.event = {
        frame: f,
        reason,
        ms: reason === 'crossing' ? (slots.find((t) => t >= (f + 1) * 125) ?? null) : null,
      };
  }
  function resolve(settings, frame, small, trials) {
    const actions = trials.map((t) =>
      t.invalid
        ? 'outside'
        : t.event.ms !== null
          ? t.event.ms
          : t.event.reason === 'timeout' && !small && frame !== 'B88'
            ? 'inspect'
            : 'stop',
    );
    const changed = trials.filter((t, i) => actions[i] !== actions[0]);
    const labels = ['start', 'end', 'height'],
      recheck = [];
    if (changed.length)
      for (const group of [[0], [1], [2], [0, 1], [0, 2], [1, 2], [0, 1, 2]]) {
        if (recheck.length && group.length > recheck[0].length) break;
        if (changed.every((t) => group.some((i) => t.offset[i] !== 0)))
          recheck.push(group.map((i) => labels[i]));
      }
    const nominal = trials[0].event;
    return {
      frame,
      small,
      settings,
      trials,
      nominal,
      status: changed.length ? 'remeasure' : typeof actions[0] === 'number' ? 'time' : actions[0],
      ms: changed.length ? null : nominal.ms,
      sensitive: changed.length,
      recheck,
      options_ms: [...new Set(actions.filter(Number.isFinite))].sort((a, b) => a - b),
    };
  }
  function analyze(images, settings, frame, small, slots) {
    const { a, b, error_px: p, go_frame: g } = settings;
    if (
      !Number.isInteger(p) ||
      p < 0 ||
      p > 3 ||
      !Number.isInteger(g) ||
      g < 0 ||
      g > 448 ||
      images.length !== 32
    )
      throw Error('Check GO, four seconds of film and pixel uncertainty.');
    window(settings, frame, small);
    const values = p ? [0, -p, p] : [0],
      trials = [];
    for (const i of values)
      for (const j of values)
        for (const k of values) {
          const offset = [i, j, k];
          let w;
          try {
            w = window({ a: [a[0] + i, a[1] + k], b: [b[0] + j, b[1] + k] }, frame, small);
          } catch {
            trials.push({ offset, invalid: true });
            continue;
          }
          const t = { offset, votes: [], patches: [] };
          for (const im of images) {
            tick(t, pixels(im, w), slots);
            if (t.event) break;
          }
          trials.push(t);
        }
    return resolve(settings, frame, small, trials);
  }
  function next(frame, r, rise, intact, available) {
    if (r.status === 'remeasure') return 'remeasure';
    if (r.status === 'time') return 'watch';
    if (r.nominal.reason !== 'timeout' || frame === 'B88') return 'stop';
    if (!intact) return 'inspect';
    if (rise !== null && (!Number.isFinite(rise) || rise < 1 || rise > 500))
      throw Error('Measure a rise between 1 and 500 mm.');
    if (rise === null || (rise >= 197 && rise < 203)) return 'height';
    return rise >= 203 ? (available ? 'wheel' : 'stock') : 'watch';
  }
  // Gate only a chosen clock. The reference bank never enters the pixel reader.
  function decision(frame, tracks, book, rise, intact, reasons) {
    const { first, retry } = tracks;
    if ((intact || rise !== null) && !(intact && first.status === 'inspect'))
      throw Error('A rise follows a timeout and a joint inspection.');
    const initial = next(frame, first, rise, intact, book.small_available),
      small = initial === 'wheel';
    let action = initial,
      slot = null,
      ms = null;
    if (retry) {
      if (!['watch', 'wheel'].includes(initial) || retry.small !== small)
        throw Error('Resolve the first decision before reading a restart.');
      if (retry.sha256 === first.sha256) throw Error('Choose a different recording of the restart.');
      ms = retry.ms;
      if (ms === null) action = retry.status === 'remeasure' ? 'remeasure' : 'stop';
      else {
        slot = book[small ? 'small' : 'large'][ms];
        action = small
          ? 'radius'
          : ms === 3050
            ? 'unchanged'
            : slot.stock_crossed && slot.stock_holds === 3
              ? 'patch'
              : 'review';
      }
    }
    return {
      format: 'passage-1',
      frame,
      dry_only: true,
      physical_pass: null,
      target_pass: null,
      source_sha256: book.sha256,
      target_sha256: slot?.sha256 ?? null,
      initial,
      action,
      reason: reasons[action],
      small,
      ms,
      stock_crossed: slot?.stock_crossed ?? null,
      stock_holds: slot?.stock_holds ?? null,
      tight_holds: slot?.tight_holds ?? null,
      rise_mm: rise,
      intact,
    };
  }
  return { window, pixels, tick, resolve, analyze, next, decision };
})();
if (typeof module !== 'undefined') module.exports = WheelReader;
