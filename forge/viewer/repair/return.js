/* Retrospective image measurement only. Never supplies inputs to a brake.
   A second direction uses actual image matches. Missing images stay missing. */
'use strict';
const ReturnTrack = ((base) => {
  const { W, H, geometry } = base;
  const far = (a, b) => Math.max(...a.map((p, i) => Math.hypot(p[0] - b[i][0], p[1] - b[i][1])));
  const gap = (reason) => ({ points: null, reason });
  // A gradient view accentuates edges that persist through a brightness change.
  function edges(image) {
    const g = new Uint8Array(W * H);
    for (let i = W + 1; i < g.length - W - 1; i++) {
      const a = image[i + 1] - image[i - 1],
        b = image[i + W] - image[i - W];
      g[i] = Math.min(255, Math.abs(a) + Math.abs(b));
    }
    return g;
  }
  function pair(a, b, points) {
    try {
      return base.start(a, points).push(b);
    } catch {
      return gap('Unusable patch.');
    }
  }
  function start(first, anchors) {
    let tracker = base.start(first, anchors);
    const initial = tracker.initial,
      span = geometry(...initial.points).d;
    let prev = initial.points,
      old = first,
      stopped = null,
      retries = 0;
    function push(image) {
      if (stopped) return stopped;
      let row = tracker.push(image);
      if (!row.points) {
        const stop = () => (stopped = row);
        if (/background|incomplete/i.test(row.reason) || retries >= 4) return stop();
        // On a broken track ask whether short-term intensity and edge matches
        // still agree, then attempt the inverse correspondence. Neither test
        // is an extrapolation from velocity.
        const a = pair(old, image, prev);
        if (!a.points) return stop();
        const b = pair(edges(old), edges(image), prev);
        if (!b.points || far(a.points, b.points) > 2.75) return stop();
        const reverse = pair(image, old, a.points);
        if (!reverse.points || far(prev, reverse.points) > 2.5) return stop();
        const now = geometry(...a.points);
        if (Math.abs(now.d / span - 1) > 0.16) return stop();
        try {
          tracker = base.start(image, a.points);
        } catch {
          return stop();
        }
        retries++;
        row = { ...a, recovered: true, quality: Math.min(a.quality, b.quality, reverse.quality) };
      }
      const g = geometry(...row.points);
      if (Math.abs(g.d / span - 1) > 0.16) return (stopped = gap('Distance between the two details changed.'));
      const delta = g.theta - geometry(...initial.points).theta;
      prev = row.points;
      old = image;
      return {
        ...row,
        degrees: Math.round((-Math.atan2(Math.sin(delta), Math.cos(delta)) * 18000) / Math.PI) / 100,
      };
    }
    return { initial, push };
  }
  function combine(a, b, i, last) {
    if (a?.points && b?.points) {
      const residual = far(a.points, b.points);
      if (residual > 4)
        return { ...gap('Directions disagree. Mark this frame by eye.'), difference: +residual.toFixed(2) };
      return { ...(i * 2 <= last ? a : b), direction: 'both', difference: +residual.toFixed(2) };
    }
    if (a?.points) return { ...a, direction: 'forward' };
    if (b?.points) return { ...b, direction: 'backward' };
    return gap(a?.reason || b?.reason || 'Neither direction reached this frame.');
  }
  return { start, combine };
})(typeof module !== 'undefined' ? require('./hubs.js') : HubPair);
if (typeof module !== 'undefined') module.exports = ReturnTrack;
