'use strict';
const test = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const moduleUnderTest = require('../../forge/viewer/repair/return.js');
// Exercise the same loss controls with no alterations to the old reader.
const old = require('../../forge/viewer/repair/hubs.js');
const source = fs.readFileSync(path.join(__dirname, 'track_controls.cjs'), 'utf8');
const transport = (key) => (key.endsWith('/hubs.js') ? { ...old, ...moduleUnderTest } : require(key));
require('node:vm').runInNewContext(source, { require: transport, console, Uint8Array });
const pair = (d) => ({
  points: [
    [15, 44 + d],
    [85, 44 + d],
  ],
  quality: 0.7,
});
for (const [a, b, ok] of [
  [null, null, false],
  [pair(1), null, true],
  [null, pair(3), true],
  [pair(1), pair(5), true],
  [pair(1), pair(6), false],
]) {
  const result = moduleUnderTest.combine(a, b, 9, 14);
  test.equal(Boolean(result.points), ok);
}
test.equal(moduleUnderTest.combine(pair(1), pair(2), 5, 18).points[0][1], 45);
test.equal(moduleUnderTest.combine(pair(1), pair(2), 12, 18).points[0][1], 46);
console.log('Opposed directions reject disagreement and keep missing frames.');
