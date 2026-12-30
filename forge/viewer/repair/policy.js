/* Local inference from the measured first track only. The application passes no example IDs. */
'use strict';
const RepairPolicy = (() => {
  const mean = (a) => a.reduce((x, y) => x + y, 0) / a.length;
  const median = (a) => a.sort((x, y) => x - y)[Math.floor(a.length / 2)];
  function even(n) {
    const f = Math.floor(n);
    return n - f === 0.5 ? f + Math.abs(f % 2) : Math.round(n);
  }
  function compare(a, b) {
    for (let i = 0; i < a.length; i++) {
      if (a[i] !== b[i]) return a[i] < b[i] ? -1 : 1;
    }
    return 0;
  }
  function box(m, draw) {
    const [crest] = draw.points.at(-1);
    const left = crest + 10 + 1000 * m.back,
      right = crest + draw.landing_mm - 1000 * m.front;
    return { left, right, edge: crest + draw.landing_mm };
  }
  function metrics(x, target) {
    let frame = x.findIndex((p) => p >= 40);
    const peak = Math.max(...x),
      last = x.at(-1);
    return {
      frame: frame < 0 ? null : frame,
      peak: peak * 5,
      last: last * 5,
      top: x.indexOf(peak),
      back: (peak - last) * 5,
      cue: peak > target / 5 + 10 ? 'long' : peak > target / 5 - 24 ? 'short' : 'blocked',
      before: [4, 8, 10, 12, 14, 16].map((i) => x[Math.min(i, x.length - 1)]),
      after: [peak, last, peak - last],
    };
  }
  function stop(why, extra = {}) {
    return { action: 'stop', chosen: null, why, ...extra };
  }
  function duration(item) {
    return item.program
      .slice(0, -1)
      .reduce((s, e, i) => s + (item.program[i + 1].t - e.t) * (e.level / 7) ** 0.87411069, 0);
  }
  function changes(first, item) {
    let pieces = 0;
    for (const [k, v] of Object.entries(item.bill)) pieces += Math.max(0, v - (first.bill[k] || 0));
    const a = new Map(first.program.map((e) => [e.t, e.level]));
    const b = new Map(item.program.map((e) => [e.t, e.level]));
    const times = new Set([...a.keys(), ...b.keys()]);
    const edits = [...times].filter((t) => a.get(t) !== b.get(t)).length;
    return [
      +(item.hardware !== first.hardware),
      pieces,
      Math.abs(item.model.base - first.model.base),
      +(item.gap !== first.gap),
      edits,
      Math.abs(item.brake - first.brake),
    ];
  }
  function retime(first, x, bounds, s) {
    if (x.length < 49 && s.peak < bounds.right - 12 && s.cue !== 'long')
      return stop('Recover the last seconds of the clip before estimating a new brake time.');
    if (s.peak - x[0] * 5 < 20)
      return stop('The marker moved less than 20 mm. Check the drive train and the camera.');
    const xs = x.map((v) => 5 * v),
      t = first.brake;
    const aim = bounds.left + 0.4 * (bounds.right - bounds.left);
    const info = { aim };
    let target;
    if (s.peak >= aim) {
      const i = xs.findIndex((v) => v >= aim);
      if (i < 1 || xs[i] <= xs[i - 1]) return stop('Check the starting position and scale.');
      info.cross = (i - 1 + (aim - xs[i - 1]) / (xs[i] - xs[i - 1])) / 8;
      target = info.cross - 0.12;
    } else {
      const end = Math.min(Math.floor(t * 8), xs.length - 1);
      const late = median([4, 6, 8].map((j) => ((xs[end] - xs[end - j]) * 8) / j));
      const average = (s.peak - xs[0]) / t;
      if (late < 45 || average < 70)
        return stop('The marker slowed before the brake. The camera cannot justify more drive time.');
      info.speed = 0.6 * late + 0.4 * average;
      info.remaining = aim - s.peak;
      target = t + info.remaining / info.speed;
    }
    const limit = Math.min(1.2, 0.35 * t);
    const when =
      50 *
      Math.max(
        Math.ceil((t - limit) * 20 - 1e-8),
        Math.min(Math.floor((t + limit) * 20 + 1e-8), Math.floor(target * 20 + 0.5 + 1e-9)),
      );
    if (Math.abs(when - 1000 * t) < 25) return stop('The change is below the timing resolution.');
    return {
      action: 'patch',
      chosen: first.key + '@' + when,
      ...info,
      why: 'Keep every piece and the start gap. Change only the command timing.',
    };
  }
  function fixed(first, x, draw, pool, model, fit, s, bounds) {
    const options = Object.keys(pool)
      .sort()
      .filter((k) => k !== first.key);
    if (!options.length) return stop('No other checked program fits this inventory.');
    if (x.length < 49 && s.peak < bounds.right - 12 && s.cue !== 'long')
      return stop('Include the last seconds of the recording or a visible exit.');
    if (s.peak < x[0] * 5 + 20)
      return stop(
        'Too little motion to identify a repair. Check the drive and the marker with power isolated.',
      );
    const observed = [0, -1, 1].map((offset) =>
      metrics(
        x.map((u) => u + offset),
        bounds.left,
      ),
    );
    const matches = [];
    const squared = (a, b) => mean(a.map((v, i) => (v - b[i]) ** 2));
    for (const row of model[draw.surface]) {
      const own = row.forecasts[first.key];
      if (own.edge != null && own.edge <= bounds.edge) continue;
      let cut = own.x.findIndex((v) => v >= bounds.right / 5);
      if (cut < 0) cut = own.x.length - 1;
      if (cut < 9) continue;
      const expected = metrics(own.x.slice(0, cut + 1), bounds.left);
      const d = observed.map(
        (v) => 0.4 * squared(v.before, expected.before) + 0.6 * squared(v.after, expected.after),
      );
      matches.push({ d, p: row.forecasts });
    }
    if (!matches.length) return stop('No comparable approach. Verify the scale before spending parts.');
    const w = [],
      near = [];
    let residual;
    for (let j = 0; j < 3; j++) {
      const sorted = matches.map((m) => m.d[j]).sort((a, b) => a - b);
      if (!j) residual = even(1000 * Math.sqrt(sorted[0])) / 1000;
      const cutoff = sorted[Math.min(3, sorted.length - 1)];
      const weights = matches.map((m) => Math.exp((-0.5 * (m.d[j] - sorted[0])) / fit.width.motion ** 2));
      const total = weights.reduce((a, b) => a + b, 0);
      w.push(weights.map((v) => v / total));
      near.push(matches.filter((m) => m.d[j] <= cutoff + 1e-9));
    }
    if (residual > fit.distance_limit)
      return stop(
        'The closest model is too far from this motion. Check the marker calibration and wheel contact.',
      );
    const viable = [];
    let strongest = 0;
    for (const key of options) {
      const useful = (m) => m.p[key].edge != null && m.p[key].edge <= bounds.edge;
      const scores = w.map(
        (col) => even(col.reduce((a, v, i) => a + (useful(matches[i]) ? v : 0), 0) * 1e6) / 1e6,
      );
      const local = Math.min(...near.map((n) => n.filter(useful).length / Math.max(4, n.length)));
      const min = Math.min(...scores),
        delta = changes(first, pool[key]),
        rebuild = delta[0],
        fee = rebuild ? 1 : 0.2;
      strongest = Math.max(strongest, min);
      if (rebuild && local < fit.rebuild_floor) continue;
      if (min <= fee / 5 || (!rebuild && min < fit.patch_floor)) continue;
      viable.push({ key, local, min, delta, utility: 5 * min - fee });
    }
    if (!viable.length)
      return stop(
        (s.back >= 15 ? 'The marker rolled back ' + s.back + ' mm. ' : '') +
          'No checked change clears the evidence threshold across a ±5 mm origin shift. Inspect tyre contact and drive engagement.',
        { strongest },
      );
    const best = Math.max(...viable.map((v) => v.utility));
    const close = viable.filter((v) => v.utility >= best - fit.tolerance);
    close.sort((a, b) => compare([...a.delta, -a.min, a.key], [...b.delta, -b.min, b.key]));
    const q = close[0];
    return {
      chosen: q.key,
      action: q.delta[0] ? 'rebuild' : 'patch',
      min: q.min,
      local: q.local,
      matches: matches.length,
      why: q.delta[0]
        ? 'The timing choices have less support. This is the smallest exchange among the leading checked candidates.'
        : 'Keep the chassis and apply the next reference-qualified schedule.',
    };
  }
  function tangent(d, x, r) {
    let highest = -200;
    for (const [[a, z], [b, w]] of d.lines) {
      if (x < a - r || x > b + r) continue;
      const m = (w - z) / (b - a),
        point = Math.min(b, Math.max(a, x + (r * m) / Math.sqrt(1 + m * m)));
      highest = Math.max(highest, z + m * (point - a) + Math.sqrt(Math.max(0, r * r - (x - point) ** 2)));
    }
    for (const [c, h] of d.bumps)
      if (Math.abs(x - c) <= r + h)
        highest = Math.max(highest, Math.sqrt(Math.max(0, (r + h) ** 2 - (x - c) ** 2)));
    return highest;
  }
  function sweep(draw, shape) {
    const [x, z] = draw.points.at(-1);
    const pts = [[-500, 0], ...draw.points, [x + draw.landing_mm, z]];
    const board = { lines: pts.slice(1).map((p, i) => [pts[i], p]), bumps: draw.bumps };
    const { radius: r, span, points } = shape;
    let lowest = Infinity,
      answer = null;
    for (let rear = -even(span) - 25; rear <= even(x); rear += 2) {
      const height = tangent(board, rear, r);
      let a = 0;
      for (let i = 0; i < 10; i++) {
        const y = tangent(board, rear + span * Math.cos(a), r);
        const next = Math.asin(Math.max(-1, Math.min(1, (y - height) / span)));
        if (Math.abs(next - a) < 1e-6) break;
        a = next;
      }
      const c = Math.cos(a),
        s = Math.sin(a);
      for (const [u, v, name] of points) {
        const p = rear + c * u - s * v,
          top = height + s * u + c * v,
          gap = top - tangent(board, p, 0);
        if (gap < lowest) {
          lowest = gap;
          answer = {
            gap: even(gap * 100) / 100,
            part: name,
            center: even((rear + c * shape.rear_distance) * 100) / 100,
            station: even(p * 100) / 100,
            pose: { rear, height, c, s, top },
          };
        }
      }
    }
    return answer;
  }
  function clearance(first, x, draw, pool, model, s) {
    if (x.length < 49 && s.cue !== 'long') return stop('Recover the missing end of the video.');
    const frame = first.key.split('-')[0],
      small = frame + '-small',
      large = frame + '-large';
    const before = sweep(draw, model[small]),
      larger = sweep(draw, model[large]);
    const end = Math.min(x.length - 1, Math.floor(8 * (first.brake - 0.1)));
    let locked = false;
    for (let i = 4; i <= end; i++) {
      if (Math.abs(x[i] - x[i - 4]) <= 3 && Math.abs(x[i] * 5 - before.center) <= 65) locked = true;
    }
    const swap = locked && before.gap < -0.5,
      info = { before, larger, locked };
    if (swap && larger.gap < 1)
      return stop(
        'Even the larger wheels leave less than 1 mm of predicted clearance. Measure the underside before rebuilding.',
        info,
      );
    const candidates = Object.values(pool).filter(
      (v) => v.chassis === (swap ? large : small) && v.key !== first.key,
    );
    if (!candidates.length)
      return stop(
        swap
          ? 'The predicted snag has no qualified large-wheel repair in stock. Check the motor mounts.'
          : 'No alternative schedule is available.',
        info,
      );
    const factor = (first.program[0].level / 7) ** 0.87411069;
    let speed = median([3, 4, 5].map((j) => (5 * (x[j] - x[0]) * 8) / j));
    if (speed < 55)
      return stop('Insufficient approach speed. Check the camera scale and drive engagement.', info);
    speed /= factor;
    if (!locked) {
      const elapsed = Math.min(duration(first), ((x.length - 1) / 8) * factor);
      speed = (0.75 * (s.peak - 5 * x[0])) / elapsed + 0.25 * speed;
    }
    function error(r) {
      const v = (speed * r.model.radius) / first.model.radius,
        zone = box(r.model, draw);
      const aim = (zone.left + zone.right) / 2 + r.model.front * 1000 + r.gap;
      return [Math.abs(aim - v * (duration(r) + 0.06)), r.key];
    }
    candidates.sort((a, b) => compare(error(a), error(b)));
    return {
      chosen: candidates[0].key,
      action: swap ? 'rebuild' : 'patch',
      ...info,
      speed,
      why: swap
        ? 'The powered stall lines up with a predicted collision. Swap four complete wheels.'
        : 'The approach speed supports a closer stop on the same wheel set.',
    };
  }
  function salvage(first, x, draw, pool, model, s) {
    if (x.length < 49 && s.cue !== 'long') return stop('The end of the failed run is missing.');
    const frame = first.key.split('-')[0],
      large = frame + '-large',
      small = first.chassis !== large;
    const options = Object.values(pool).filter((o) => o.key !== first.key && o.chassis === large && o.approved);
    if (!options.length)
      return stop('There is no reference-qualified target in stock. Include four matching 32020c01 wheels.');
    const before = sweep(draw, model[first.chassis]),
      larger = small ? sweep(draw, model[large]) : before;
    let locked = false;
    const end = Math.min(x.length - 1, Math.floor(8 * (first.brake - 0.1)));
    for (let i = 4; i <= end; i++)
      if (Math.abs(x[i] - x[i - 4]) <= 3 && Math.abs(5 * x[i] - before.center) <= 65) locked = true;
    const info = { before, larger, locked };
    const initial = median([3, 4, 5].map((i) => (5 * (x[i] - x[0]) * 8) / i));
    if (initial < 55)
      return stop('The approach is too slow to infer braking. Check the scale and drive coupling.', info);
    const rate = (s.peak - 5 * x[0]) / Math.min((x.length - 1) / 8, first.brake + 0.06);
    const speed = (locked ? initial : 0.8 * rate + 0.2 * initial) / (first.program[0].level / 7) ** 0.87411069;
    function estimate(item) {
      const zone = box(item.model, draw);
      const v = (speed * item.model.radius) / first.model.radius;
      const p = v * duration(item) * (1 + 0.06 / item.brake) - 1000 * item.model.front - item.gap;
      return [Math.abs(p - (zone.left + 0.45 * (zone.right - zone.left))), item.key, p, zone.left, zone.right];
    }
    const [, key, p, left, right] = options.map(estimate).sort(compare)[0];
    if (small && locked && larger.gap < 1)
      return stop(
        'The larger wheels still leave less than a millimetre of clearance near the stall. Measure the underside first.',
        info,
      );
    if (small && (p < left - 15 || p > right + 15))
      return stop(
        'No approved wheel program targets the landing within 15 mm. Measure the approach speed again.',
        info,
      );
    return {
      chosen: key,
      action: small ? 'rebuild' : 'patch',
      ...info,
      speed,
      estimate: p,
      why: !small
        ? 'Keep the large wheels and change the timing to target the landing.'
        : locked && before.gap < -0.5
          ? 'The powered stall lines up with an interference. Exchange four complete wheels and adjust timing.'
          : 'Only the large wheel set passed Ramp 1. The measured speed supports a timed wheel exchange.',
    };
  }
  function advise(lib, firstKey, x, draw, mode = 'auto', stock = null) {
    const { menu, model, fit, times, group } = lib;
    const first = menu[firstKey];
    if (!first) return stop('Choose a qualified starting program.');
    const pool = Object.fromEntries(
      Object.entries(menu).filter(
        ([, m]) => !stock || Object.entries(m.bill).every(([id, v]) => (stock[id] || 0) >= v),
      ),
    );
    if (!pool[firstKey]) return stop('Include the pieces already mounted on the robot in your inventory.');
    if (!Array.isArray(x) || x.length < 10 || x.length > 49 || !x.every(Number.isInteger))
      return stop('Recover a continuous recording with a single red marker from GO.');
    if (x.some((v, i) => i && Math.abs(v - x[i - 1]) > 20))
      return stop(
        'The marker jumps more than 100 mm in one frame. Check the scale and look for another red object.',
      );
    if (Math.abs(x[0] * 5 + first.gap + first.model.front * 1000) > 24)
      return stop(
        'The start is over 24 mm from the drawing. Check GO, scale, direction and the marker position.',
      );
    const zone = box(first.model, draw),
      s = metrics(x, zone.left);
    let answer;
    if (group === 'compact' || group === 'field') answer = salvage(first, x, draw, pool, model, s);
    else if (group === 'wheel') answer = clearance(first, x, draw, pool, model, s);
    else {
      if (mode !== 'motion') {
        const patch = retime(first, x, zone, s);
        if (patch.chosen && times.includes(patch.chosen)) answer = patch;
        else if (mode === 'retime')
          answer = patch.chosen
            ? stop('No exact three-run Ramp 1 pass for this time. Do not substitute a nearby brake time.')
            : patch;
      }
      if (!answer) answer = fixed(first, x, draw, pool, model, fit, s, zone);
    }
    return { ...answer, motion: s, zone };
  }
  function readMarker(rgba) {
    let n = 0,
      minX = 320,
      maxX = -1,
      minY = 180,
      maxY = -1,
      total = 0;
    for (let i = 0; i < rgba.length; i += 4) {
      const r = rgba[i],
        g = rgba[i + 1],
        b = rgba[i + 2];
      if (r <= 120 || r - g <= 68 || r - b <= 64 || g >= 150 || b >= 150) continue;
      const x = (i / 4) % 320,
        y = Math.floor(i / 1280);
      minX = Math.min(minX, x);
      maxX = Math.max(maxX, x);
      minY = Math.min(minY, y);
      maxY = Math.max(maxY, y);
      n++;
      total += x;
    }
    return n < 5 || n > 600 || maxX - minX > 32 || maxY - minY > 32 ? null : even((100 * total) / n) / 100;
  }
  function calibrate(points, cal) {
    const sign = cal.direction === 'right' ? 1 : -1;
    if (
      points.length < 10 ||
      points.some((p) => p === null || !Number.isFinite(p)) ||
      cal.pixels_per_m < 100 ||
      cal.pixels_per_m > 400 ||
      cal.origin_fraction <= 0 ||
      cal.origin_fraction >= 1
    )
      return [];
    return points.map((p) => even((sign * (p - cal.origin_fraction * 320) * 200) / cal.pixels_per_m));
  }
  return { advise, readMarker, calibrate, even, sweep };
})();
if (typeof module !== 'undefined' && typeof module.exports !== 'undefined') module.exports = RepairPolicy;
