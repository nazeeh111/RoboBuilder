'use strict';
// Calibrations and pixels only. Each push owns one copy, even when several
// frames arrived in a single read. A missing pair is never interpolated.
const fs = require('node:fs');
const algorithms = {
  original: require('../../forge/viewer/repair/hubs.js'),
  search: require('../../forge/viewer/repair/locate.js'),
};
const pair = JSON.parse(process.argv[2]),
  stream = fs.readFileSync(0),
  stride = 480 * 270;
if (stream.length % stride || stream.length < stride) throw Error('Incomplete frame.');
const results = {};
for (const [key, reader] of Object.entries(algorithms)) {
  const readings = (results[key] = []);
  let client;
  for (let p = 0; p < stream.length; p += stride) {
    const im = Uint8Array.from(stream.subarray(p, p + stride));
    if (!p && pair) {
      try {
        client = reader.start(im, pair);
      } catch (e) {
        if (!/Pick contrast-rich|Place the points|Choose details|Choose points/.test(e.message)) throw e;
      }
    }
    const row = !client ? null : p ? client.push(im) : client.initial;
    readings.push(row);
    if (!row?.points && (key === 'original' || row?.reason.startsWith('Four frames'))) client = null;
  }
}
process.stdout.write(JSON.stringify(results));
