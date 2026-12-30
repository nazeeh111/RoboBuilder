'use strict';
// Input contains just the decoded gray frames and the authorized clicks.
const fs = require('node:fs');
const original = require('../../forge/viewer/repair/hubs.js');
const updated = require('../../forge/viewer/repair/return.js');
const { first, end } = JSON.parse(process.argv[2]);
const pixels = fs.readFileSync(0),
  stride = 480 * 270,
  n = pixels.length / stride;
if (!Number.isInteger(n) || n < 2) throw Error('Incomplete frame');
const sample = (i) => pixels.subarray(i * stride, (i + 1) * stride);
function trace(lib, seed, reverse) {
  const readings = Array(n).fill(null);
  if (!seed) return readings;
  const start = reverse ? n - 1 : 0,
    step = reverse ? -1 : 1;
  let tracker;
  try {
    tracker = lib.start(sample(start), seed);
  } catch (e) {
    if (!/Pick contrast-rich|Place the points/.test(e.message)) throw e;
    readings[start] = { points: null, reason: e.message };
    return readings;
  }
  readings[start] = tracker.initial;
  for (let i = start + step; i >= 0 && i < n; i += step) {
    const v = tracker.push(sample(i));
    readings[i] = v;
    if (!v.points) break;
  }
  return readings;
}
const results = {};
for (const [key, lib] of [
  ['original', original],
  ['review', updated],
]) {
  const forward = trace(lib, first, false),
    backward = trace(lib, first ? end : null, true);
  results[key] = { forward, backward, both: forward.map((v, i) => updated.combine(v, backward[i], i, n - 1)) };
}
process.stdout.write(JSON.stringify(results));
