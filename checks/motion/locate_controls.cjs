'use strict';
const test = require('node:assert/strict');
const reader = require('../../forge/viewer/repair/locate.js');
const click = [
  [207, 151],
  [260, 151],
];
function render(dx, angle = 0, { missing = 0, pan = 0, ambiguous = false } = {}) {
  const frame = Uint8Array.from({ length: reader.W * reader.H }, (_, i) => {
    const x = (i % reader.W) - pan,
      y = Math.floor(i / reader.W);
    return Math.round(160 + 21 * Math.cos(x * 0.71 + y * 0.42) + 26 * Math.sin(x * 0.15 - y * 0.69));
  });
  const points = click.map(([x, y], i) => [
    Math.round(x + dx + 53 * i * (Math.cos(angle) - 1)),
    Math.round(y - 53 * i * Math.sin(angle)),
  ]);
  for (let i = 0; i < 2; i++) {
    if (missing & (1 << i)) continue;
    for (const shift of ambiguous ? [-34, 34] : [0]) {
      const [x, y] = points[i];
      for (let j = -15; j <= 15; j++)
        for (let k = -15; k <= 15; k++) {
          const d = Math.hypot(k, j);
          if (d < 15) frame[x + k + (y + j + shift) * reader.W] = d < 4 ? 120 + i * 46 : d < 10 ? 52 : 28;
        }
    }
  }
  return { frame, points };
}
const begin = () => reader.start(render(0).frame, click);
const active = begin();
let worst = 0;
for (let i = 1; i <= 26; i++) {
  const { frame, points } = render(i * 4, 0.34 * Math.sin(i / 7)),
    r = active.push(frame);
  test.ok(r.points, JSON.stringify(r));
  for (let j = 0; j < 2; j++)
    worst = Math.max(worst, Math.hypot(...points[j].map((q, k) => q - r.points[j][k])));
}
test.ok(worst < 2);
for (const problem of [{ missing: 1 }, { missing: 2 }, { missing: 3 }, { pan: 7 }, { ambiguous: true }]) {
  const client = begin();
  const row = client.push(render(4, 0, problem).frame);
  test.equal(row.points, null, JSON.stringify([problem, row]));
  const recovered = client.push(render(8).frame);
  test.ok(recovered.points && recovered.afterGap === 1);
  test.equal(row.points, null);
}
const lost = begin();
for (let i = 0; i < 4; i++) test.equal(lost.push(render(4, 0, { missing: 3 }).frame).points, null);
test.equal(lost.push(render(16).frame).points, null);
test.throws(() => begin().push(new Uint8Array(8)));
test.throws(() =>
  reader.start(render(0).frame, [
    [0, 0],
    [1, 1],
  ]),
);
test.throws(() => reader.start(new Uint8Array(480 * 270), click));
console.log(
  'Pair search',
  worst,
  'px worst. Refused ambiguity, a moving background, missing points and a long gap.',
);
