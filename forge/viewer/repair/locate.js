/* Compare two patches at both the click and the surrounding scale. A predicted
 * location only centres the search. A gap cannot become a measured position. */
'use strict';
const Locate = (() => {
  const W = 480,
    H = 270;
  const round = (v) => Math.round(v * 100) / 100;
  const clip = (n, a, b) => Math.max(a, Math.min(n, b));
  const distance = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
  const angle = (a, b) => Math.atan2(b[1] - a[1], b[0] - a[0]);
  const wrap = (t) => Math.atan2(Math.sin(t), Math.cos(t));
  function sample(frame, x, y) {
    const a = Math.floor(x),
      b = Math.floor(y);
    if (a < 0 || b < 0 || a >= W - 1 || b >= H - 1) return NaN;
    const u = x - a,
      v = y - b,
      k = b * W + a;
    return (
      ((1 - u) * frame[k] + u * frame[k + 1]) * (1 - v) + ((1 - u) * frame[k + W] + u * frame[k + W + 1]) * v
    );
  }
  function patch(frame, p, radius, step, rotation, scale) {
    const indices = [],
      values = [];
    let sum = 0,
      sq = 0;
    const c = Math.cos(rotation) * scale,
      s = Math.sin(rotation) * scale;
    for (let y = -radius; y <= radius; y += step)
      for (let x = -radius; x <= radius; x += step) {
        if (x * x + y * y > radius * radius) continue;
        const z = sample(frame, p[0] + x * c + y * s, p[1] + y * c - x * s);
        if (!Number.isFinite(z)) continue;
        indices.push(y * W + x);
        values.push(z);
        sum += z;
        sq += z * z;
      }
    const n = values.length;
    if (n < 22 || sq - (sum * sum) / n < 64 * n) return null;
    const sd = Math.sqrt(sq - (sum * sum) / n);
    return {
      indices: Int32Array.from(indices),
      values: Float64Array.from(values, (v) => (v - sum / n) / sd),
      n,
      radius,
    };
  }
  function response(image, x, y, ref) {
    if (!ref) return null;
    const { n, indices, values, radius: r } = ref;
    if (x < r || x >= W - r || y < r || y >= H - r) return null;
    let m = 0,
      q = 0,
      t = 0;
    const k = y * W + x;
    for (let i = 0; i < n; i++) {
      const v = image[k + indices[i]];
      m += v;
      q += v * v;
      t += v * values[i];
    }
    const ss = q - (m * m) / n;
    return ss < 60 * n ? -1 : t / Math.sqrt(ss);
  }
  // Texture away from the robot helps distinguish a translated camera from a moving pair.
  function shake(first, image, points, initial) {
    let tested = 0,
      moved = 0,
      stable = 0,
      changed = 0,
      n = 0;
    const jump = [-5 * W - 5, -3 * W + 5, 4 * W + 4, 5 * W - 4, -W, -6, W + 3, 0];
    for (let y = 17; y < H - 14; y += 31)
      for (let x = 21; x < W - 14; x += 37) {
        const outside = (pair) =>
          Math.hypot((pair[0][0] + pair[1][0]) / 2 - x, (pair[0][1] + pair[1][1]) / 2 - y) >
          distance(...pair) * 0.64 + 42;
        if (!outside(points) || !outside(initial)) continue;
        const i = x + y * W;
        n++;
        if (Math.abs(first[i] - image[i]) > 50) changed++;
        const src = jump.map((j) => first[i + j]);
        if (Math.max(...src) - Math.min(...src) < 35) continue;
        tested++;
        const error = (offset) => {
          let sum = 0;
          for (let j = 0; j < jump.length; j++)
            sum += Math.min(60, Math.abs(src[j] - image[i + jump[j] + offset]));
          return sum;
        };
        const base = error(0);
        if (base < 100) {
          stable++;
          continue;
        }
        let best = base,
          d = 0;
        for (let a = -8; a <= 8; a++)
          for (let b = -8; b <= 8; b++) {
            const e = error(a * W + b);
            if (e < best) {
              best = e;
              d = a * a + b * b;
            }
          }
        if (best < 70 && d >= 9) moved++;
      }
    return (n >= 10 && changed > n * 0.48) || (tested >= 6 && stable < tested * 0.35 && moved >= tested * 0.48);
  }

  // Sample a belt along the segment in its own coordinates. Both clicks can
  // match the wrong repeated detail. The space between them has to move too.
  function belt(im, [p, q]) {
    const x = q[0] - p[0],
      y = q[1] - p[1],
      s = 1 / Math.hypot(x, y);
    const data = [];
    for (let i = -2; i <= 14; i++)
      for (let j = -12; j <= 12; j += 3) {
        data.push(sample(im, p[0] + (x * i) / 12 - y * j * s, p[1] + (y * i) / 12 + x * j * s));
      }
    return data;
  }
  function agree(a, b) {
    let m = 0,
      n = 0,
      xy = 0,
      u = 0,
      v = 0,
      c = 0;
    for (let i = 0; i < a.length; i++) {
      const x = a[i],
        y = b[i];
      if (!Number.isFinite(x + y)) continue;
      m += x;
      n += y;
      xy += x * y;
      u += x * x;
      v += y * y;
      c++;
    }
    if (c < 70) return 0;
    return (
      (xy - (m * n) / c) / Math.sqrt(Math.max(u - (m * m) / c, 80 * c) * Math.max(v - (n * n) / c, 80 * c))
    );
  }
  function start(frame, pair) {
    if (
      frame.length !== W * H ||
      !Array.isArray(pair) ||
      pair.length !== 2 ||
      !pair.every((p) => Array.isArray(p) && p.length === 2 && p.every(Number.isFinite))
    )
      throw Error('Use two visible points in a 480 × 270 frame.');
    const initial = pair.map((p) => p.map(round)),
      span = distance(...initial),
      direction = angle(...initial);
    if (
      span < 18 ||
      span > 260 ||
      !initial.every((p) => p[0] >= 9 && p[0] < W - 9 && p[1] >= 9 && p[1] < H - 9)
    )
      throw Error('Choose points 18 to 260 pixels apart, away from the image border.');
    const radius = clip(3 * Math.round(span * 0.12), 12, 21);
    const useful = (p) => patch(frame, p, 8, 2, 0, 1) || patch(frame, p, radius, 3, 0, 1);
    if (!initial.every(useful)) throw Error('Choose details with stronger contrast.');
    const seedBelt = belt(frame, initial);
    let lastBelt = seedBelt;
    let last = initial,
      old = frame,
      vx = 0,
      vy = 0,
      gap = 0;
    function peaks(image, i) {
      const p = last[i],
        a = initial[i],
        theta = wrap(angle(...last) - direction);
      const scale = clip(span / distance(...last), 0.85, 1.25);
      const small = patch(old, p, 8, 2, 0, 1),
        broad = patch(old, p, radius, 3, 0, 1);
      const seed = patch(frame, a, 8, 2, theta, scale),
        context = patch(frame, a, radius, 3, theta, scale);
      const cx = p[0] + vx * (1 + gap),
        cy = p[1] + vy * (1 + gap);
      const score = (x, y) => {
        const u = response(image, x, y, small),
          v = response(image, x, y, broad);
        const w = response(image, x, y, seed),
          z = response(image, x, y, context);
        if ((u === null && v === null) || (w === null && z === null)) return -2;
        const local = 0.48 * (u ?? v) + 0.52 * (v ?? u),
          anchor = 0.52 * (w ?? z) + 0.48 * (z ?? w);
        return 0.43 * local + 0.57 * anchor;
      };
      const refine = (a, b, c) =>
        a < b && c < b && a > -1 && c > -1 ? clip((a - c) / (2 * (a + c - 2 * b)), -0.5, 0.5) : 0;
      const rough = [],
        kept = [],
        scan = small ?? broad;
      if (!scan) return [];
      const cache = new Map();
      const cached = (x, y) => {
        if (x < 8 || x >= W - 8 || y < 8 || y >= H - 8) return -2;
        const k = x + y * W;
        if (!cache.has(k)) cache.set(k, score(x, y));
        return cache.get(k);
      };
      const rx = clip(Math.round(span * 0.38) + 18 + gap * 14, 68, 106),
        ry = 44 + gap * 7;
      for (let y = Math.round(cy) - ry; y <= cy + ry; y += 2)
        for (let x = Math.round(cx) - rx; x <= cx + rx; x += 2) {
          const q = response(image, x, y, scan);
          if (q > 0.1) rough.push({ x, y, q: q - 0.002 * Math.hypot(x - cx, y - cy) });
        }
      rough.sort((a, b) => b.q - a.q);
      for (const t of rough.slice(0, 112)) {
        if (kept.some((c) => Math.hypot(c.p[0] - t.x, c.p[1] - t.y) < 4.5)) continue;
        let q = -2,
          x,
          y;
        for (let j = t.y - 2; j <= t.y + 2; j++)
          for (let k = t.x - 2; k <= t.x + 2; k++) {
            const z = cached(k, j);
            if (z > q) {
              q = z;
              x = k;
              y = j;
            }
          }
        if (q < 0.27) continue;
        if (kept.some((c) => Math.hypot(c.p[0] - x, c.p[1] - y) < 2)) continue;
        const pt = [
          x + refine(cached(x - 1, y), q, cached(x + 1, y)),
          y + refine(cached(x, y - 1), q, cached(x, y + 1)),
        ];
        if (distance(pt, a) > 24) {
          let novel = 0;
          for (let j = -8; j <= 8; j += 2)
            for (let h = -8; h <= 8; h += 2) {
              const ix = x + h + (y + j) * W;
              if (Math.abs(image[ix] - frame[ix]) > 20) novel++;
            }
          if (novel < 7) continue;
        }
        kept.push({ p: pt, q, miss: Math.hypot(pt[0] - cx, pt[1] - cy) });
        if (kept.length === 16) break;
      }
      return kept;
    }
    function output(points, q, separation) {
      return {
        points: points.map((p) => p.map(round)),
        degrees: round((-wrap(angle(...points) - direction) * 180) / Math.PI),
        quality: round(q),
        separation: round(separation),
        afterGap: gap,
      };
    }
    function lost(reason) {
      gap++;
      return { points: null, reason };
    }
    function push(image) {
      if (image.length !== W * H) throw Error('Incomplete image.');
      if (gap >= 4) return lost('Four frames missing. Mark the next clear pair.');
      if (shake(frame, image, last, initial)) return lost('Check camera motion or a changed background.');
      const [left, right] = [0, 1].map((i) => peaks(image, i));
      const options = [];
      const length = distance(...last),
        heading = angle(...last);
      for (const a of left)
        for (const b of right) {
          const coords = [a.p, b.p],
            d = distance(...coords),
            turn = Math.abs(wrap(angle(...coords) - heading)),
            strain = Math.abs(d - length) / length,
            scale = Math.abs(d / span - 1);
          if (strain > 0.17 + 0.035 * gap || scale > 0.4 || turn > 0.6 + 0.06 * gap) continue;
          const relative = distance(
            [a.p[0] - b.p[0], a.p[1] - b.p[1]],
            [last[0][0] - last[1][0], last[0][1] - last[1][1]],
          );
          const body = belt(image, coords);
          const whole = 0.5 * agree(body, lastBelt) + 0.5 * agree(body, seedBelt);
          const score =
            (0.66 * (a.q + b.q)) / 2 +
            0.34 * whole -
            0.002 * relative -
            0.6 * strain -
            0.18 * turn -
            0.07 * scale -
            (0.0013 * (a.miss + b.miss)) / (1 + 0.35 * gap);
          options.push({
            points: coords,
            score,
            body,
            whole,
            quality: (a.q + b.q) / 2,
            min: Math.min(a.q, b.q),
          });
        }
      options.sort((a, b) => b.score - a.score);
      const best = options[0];
      if (
        !best ||
        best.quality < 0.48 + 0.015 * gap ||
        best.min < 0.3 ||
        best.score < 0.33 + 0.02 * gap ||
        best.whole < 0.19
      )
        return lost('Cannot confirm both features. Check motion blur or occlusion.');
      const rival = options.find((p) => p.points.some((q, i) => distance(q, best.points[i]) > 5));
      const separation = rival ? best.score - rival.score : 1;
      // Repeated high-contrast details can differ only in their surrounding background.
      const minimum = rival && Math.min(rival.quality, best.quality) >= 0.8 ? 0.085 : 0.035;
      if (separation < minimum + gap * 0.004) return lost('Two positions fit the marks. Check by eye.');
      const delta = (i) => (best.points[0][i] + best.points[1][i] - last[0][i] - last[1][i]) / (2 * (gap + 1));
      vx = 0.24 * vx + 0.76 * delta(0);
      vy = 0.24 * vy + 0.76 * delta(1);
      const row = output(best.points, best.quality, separation);
      old = image;
      last = best.points;
      lastBelt = best.body;
      gap = 0;
      return row;
    }
    return { initial: output(initial, 1, 1), push };
  }
  return { W, H, start };
})();
if (typeof module !== 'undefined' && module.exports) module.exports = Locate;
