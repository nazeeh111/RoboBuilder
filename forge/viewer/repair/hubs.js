/* Two points on a single rigid body. Works on unmarked, fixed side views.
 * The only data retained are templates from the first frame and the previous
 * observation. Loss of either anchor is a reason to ask for a new click. */
'use strict';
const HubPair = (() => {
  const W = 480,
    H = 270,
    R = Math.round,
    magnitude = Math.hypot;
  const r2 = (x) => R(100 * x) / 100,
    clamp = (x, a, b) => Math.min(b, Math.max(a, x));
  function geometry(a, b) {
    const dx = b[0] - a[0],
      dy = b[1] - a[1];
    return { d: magnitude(dx, dy), x: (a[0] + b[0]) / 2, y: (a[1] + b[1]) / 2, theta: Math.atan2(dy, dx) };
  }
  function turn(x) {
    return Math.atan2(Math.sin(x), Math.cos(x));
  }
  function gray(rgba) {
    if (rgba.length !== W * H * 4) throw Error('Use 480 by 270 RGBA pixels.');
    let out = new Uint8Array(W * H);
    for (let i = 0; i < out.length; i++)
      out[i] = (77 * rgba[4 * i] + 150 * rgba[4 * i + 1] + 29 * rgba[4 * i + 2] + 128) >> 8;
    return out;
  }
  function point(p) {
    return [r2(p[0]), r2(p[1])];
  }
  function sample(f, x, y) {
    if (x < 0 || y < 0 || x >= W - 1 || y >= H - 1) return NaN;
    const a = x | 0,
      b = y | 0,
      u = x - a,
      v = y - b,
      k = b * W + a;
    return f[k] * (1 - u) * (1 - v) + f[k + 1] * u * (1 - v) + f[k + W] * (1 - u) * v + f[k + W + 1] * u * v;
  }
  function field(radius, step = 2) {
    const q = [];
    for (let y = 0; y <= radius; y += step)
      for (let x = 0; x <= radius; x += step)
        if (x * x + y * y <= radius * radius)
          for (let i of x ? [x, -x] : [0]) for (let j of y ? [y, -y] : [0]) q.push([i, j]);
    return q;
  }
  function kernel(frame, p, rays, angle = 0, scale = 1) {
    // Inverse warp only an image patch, never the estimated position.
    const a = Math.cos(angle) / scale,
      b = Math.sin(angle) / scale,
      v = new Float64Array(rays.length);
    let mean = 0,
      s = 0;
    for (let i = 0; i < v.length; i++) {
      const [x, y] = rays[i];
      mean += v[i] = sample(frame, p[0] + x * a + y * b, p[1] - x * b + y * a);
    }
    mean /= v.length;
    for (let i = 0; i < v.length; i++) {
      v[i] -= mean;
      s += v[i] * v[i];
    }
    if (!(s >= v.length * 11 * 11)) return null;
    s = Math.sqrt(s);
    for (let i = 0; i < v.length; i++) v[i] /= s;
    return v;
  }
  function response(image, k, offsets, a, b) {
    let m = 0,
      v = 0,
      f = 0,
      p = 0;
    for (let i = 0; i < offsets.length; i++) {
      const x = image[k + offsets[i]];
      m += x;
      v += x * x;
      f += x * a[i];
      p += x * b[i];
    }
    v -= (m * m) / offsets.length;
    if (v < offsets.length * 85) return -2;
    return (f * 0.67 + p * 0.33) / Math.sqrt(v);
  }
  function background(a, b, start, body) {
    // A majority of well-separated background patches must stay put when
    // enough texture exists. Brightness shifts cancel in local comparisons.
    let moved = [],
      n = 0,
      diff = [],
      tested = 0;
    const skip = 0.88 * start.d + 24;
    for (let y = 18; y < H - 18; y += 32)
      for (let x = 18; x < W - 18; x += 39) {
        if (Math.hypot(x - start.x, y - start.y) < skip || Math.hypot(x - body.x, y - body.y) < skip) continue;
        const k = x + y * W;
        diff.push(Math.abs(a[k] - b[k]));
        const hints = [-4 * W - 5, -5 * W + 4, -W - 4, 2 * W + 4, 6 * W - 2, 6 * W + 4, -2 * W + 6, 0];
        let lo = 255,
          hi = 0;
        for (const j of hints) {
          lo = Math.min(lo, a[k + j]);
          hi = Math.max(hi, a[k + j]);
        }
        if (hi - lo < 38) continue;
        tested++;
        const delta = (d) => {
          let sum = 0;
          for (let t of hints) sum += Math.min(54, Math.abs(a[k + t] - b[k + t + d]));
          return sum / hints.length;
        };
        const cost = delta(0);
        if (cost < 13) {
          n++;
          continue;
        }
        let best = cost,
          shift = 0;
        for (let i = -9; i <= 9; i++)
          for (let j = -9; j <= 9; j++) {
            const u = delta(i + j * W);
            if (u < best) {
              best = u;
              shift = magnitude(i, j);
            }
          }
        if (best < 10 && shift >= 2.5) moved.push(shift);
      }
    if (
      (tested >= 5 && moved.length >= 0.48 * tested && n < 0.35 * tested) ||
      (diff.length >= 8 && diff.filter((x) => x > 42).length > 0.52 * diff.length)
    )
      return 'The background moved or changed. Realign the view before measuring.';
    return null;
  }
  function start(frame, anchors) {
    if (
      frame.length !== W * H ||
      !Array.isArray(anchors) ||
      anchors.length !== 2 ||
      !anchors.every((p) => p?.length === 2 && p.every(Number.isFinite))
    )
      throw Error('Choose two visible points on the same rigid part.');
    const origin = anchors.map(point),
      base = geometry(...origin);
    if (base.d < 18 || base.d > 260) throw Error('Place the points 18 to 260 pixels apart in the 480 px view.');
    const r = clamp(R(base.d * 0.43), 11, 22);
    const rays = field(r),
      offsets = rays.map(([i, j]) => j * W + i);
    const valid = (p) => p[0] >= r + 1 && p[0] < W - r - 1 && p[1] >= r + 1 && p[1] < H - r - 1;
    if (!origin.every((p) => valid(p) && kernel(frame, p, rays)))
      throw Error('Pick contrast-rich features farther from the border.');
    let old = frame,
      prev = origin,
      body = base,
      vx = 0,
      vy = 0,
      lost = null;
    const report = (points, match, angle) => ({
      points: points.map(point),
      quality: r2(match),
      degrees: r2((-turn(angle - base.theta) * 180) / Math.PI),
    });
    function find(image, index) {
      const p = prev[index],
        dx = p[0] + vx,
        dy = p[1] + vy;
      const a = kernel(frame, origin[index], rays, turn(body.theta - base.theta), body.d / base.d),
        b = kernel(old, p, rays);
      if (!a || !b) return [];
      const size = R(clamp(base.d * 0.82, 29, 64)),
        cx = R(dx),
        cy = R(dy);
      const val = (x, y) =>
        x < r + 1 || x >= W - r - 1 || y < r + 1 || y >= H - r - 1
          ? -2
          : response(image, x + W * y, offsets, a, b);
      const pool = [];
      for (let j = -size; j <= size; j += 2)
        for (let i = -size; i <= size; i += 2) {
          const x = cx + i,
            y = cy + j,
            q = val(x, y);
          if (q > 0.17) pool.push({ x, y, q });
        }
      pool.sort((u, v) => v.q - u.q);
      const peaks = [];
      for (const c of pool) {
        if (peaks.some((u) => magnitude(c.x - u.x, c.y - u.y) < Math.max(r * 0.52, 5))) continue;
        let best = c;
        for (let i = -2; i <= 2; i++)
          for (let j = -2; j <= 2; j++) {
            const x = c.x + i,
              y = c.y + j,
              q = val(x, y);
            if (q > best.q) best = { x, y, q };
          }
        if (best.q < 0.29) continue;
        const refine = (a, b, c) => (b > a && b > c ? clamp((0.5 * (a - c)) / (a - 2 * b + c), -0.5, 0.5) : 0);
        const { x, y, q } = best;
        const pt = [x + refine(val(x - 1, y), q, val(x + 1, y)), y + refine(val(x, y - 1), q, val(x, y + 1))];
        if (!valid(pt)) continue;
        peaks.push({ ...best, pt });
        if (peaks.length >= 12) break;
      }
      return peaks;
    }
    function stop(reason) {
      return (lost = { points: null, reason });
    }
    function push(image) {
      if (lost) return lost;
      if (image.length !== W * H) return stop('Incomplete image.');
      const shift = background(frame, image, base, body);
      if (shift) return stop(shift);
      const [left, right] = [0, 1].map((i) => find(image, i));
      const pairs = [];
      for (const a of left)
        for (const b of right) {
          const g = geometry(a.pt, b.pt);
          const stretch = Math.abs(g.d / body.d - 1),
            absolute = Math.abs(g.d / base.d - 1),
            rotation = Math.abs(turn(g.theta - body.theta));
          if (stretch > 0.155 || absolute > 0.16 || rotation > 0.49) continue;
          const miss = magnitude(g.x - body.x - vx, g.y - body.y - vy);
          const quality = (a.q + b.q) / 2;
          const score = quality - 0.54 * stretch - 0.6 * absolute - 0.11 * rotation - 0.0017 * miss;
          pairs.push({ a, b, g, quality, score });
        }
      if (!pairs.length) return stop('Two matching details are no longer visible. Check occlusion and blur.');
      pairs.sort((a, b) => b.score - a.score);
      const { a, b, g, score, quality } = pairs[0];
      if (score < 0.405 || quality < 0.485 || Math.min(a.q, b.q) < 0.33)
        return stop('The appearance changed. Check this pair by eye.');
      const rival = pairs.find(
        (u) => magnitude(a.x - u.a.x, a.y - u.a.y) > 5 || magnitude(b.x - u.b.x, b.y - u.b.y) > 5,
      );
      if (rival && score - rival.score < 0.045)
        return stop('Another pair looks equally plausible. Re-mark the same two points.');
      vx = 0.7 * (g.x - body.x) + 0.3 * vx;
      vy = 0.7 * (g.y - body.y) + 0.3 * vy;
      old = image;
      body = g;
      prev = [a.pt, b.pt];
      return report(prev, quality, g.theta);
    }
    return { initial: report(origin, 1, base.theta), push };
  }
  return { gray, start, geometry, W, H };
})();
if (typeof module !== 'undefined' && module.exports) module.exports = HubPair;
