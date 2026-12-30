/* Deterministic measurement controls, independent of the real spot checks. */
'use strict';
const assert = require('node:assert/strict');
const body = require('../../forge/viewer/repair/hubs.js');
const anchors = [
  [94, 151],
  [147, 151],
];
function sample(step, { rotate = 0, absent = 0, shift = 0 } = {}) {
  let f = Uint8Array.from({ length: body.W * body.H }, (_, n) => {
    const x = (n % body.W) - shift,
      y = (n / body.W) | 0;
    return (
      162 +
      Math.round(
        24 * Math.cos(0.72 * x + 0.3 * y) + 24 * Math.cos(0.16 * x - 0.67 * y) + 12 * Math.sin(0.16 * y),
      )
    );
  });
  let pairs = anchors.map(([x, y], i) => [
    Math.round(94 + step * 4 + 53 * i * Math.cos(rotate)),
    Math.round(y - 53 * i * Math.sin(rotate)),
  ]);
  for (let h = 0; h < 2; h++) {
    if (absent & (1 << h)) continue;
    const [x, y] = pairs[h];
    for (let j = -17; j <= 17; j++)
      for (let i = -17; i <= 17; i++) {
        const r = Math.hypot(i, j);
        if (r < 16) f[x + i + (j + y) * body.W] = r < 5 ? 120 + h * 50 : r < 10 ? 50 : 25;
      }
  }
  return { f, pairs };
}
const begin = () => body.start(sample(0).f, anchors);
const c = begin();
let worst = 0;
for (let i = 1; i <= 26; i++) {
  const { f, pairs } = sample(i, { rotate: 0.34 * Math.sin(i / 7) });
  const r = c.push(f);
  assert(r.points, JSON.stringify(r));
  for (let j = 0; j < 2; j++)
    worst = Math.max(worst, Math.hypot(pairs[j][0] - r.points[j][0], pairs[j][1] - r.points[j][1]));
}
assert(worst < 2, 'poor registration ' + worst);
for (const opts of [{ absent: 1 }, { absent: 2 }, { absent: 3 }, { shift: 7 }]) {
  const subject = begin(),
    v = subject.push(sample(1, opts).f);
  assert(!v.points, JSON.stringify([opts, v]));
  assert.deepEqual(subject.push(sample(2).f), v);
}
assert.throws(() => body.start(new Uint8Array(body.W * body.H), anchors));
assert.throws(() =>
  body.start(sample(0).f, [
    [3, 12],
    [9, 12],
  ]),
);
console.log(
  'Unmarked controls',
  worst,
  'px worst error. Stopped on both occlusions, disappearance and camera shift.',
);
