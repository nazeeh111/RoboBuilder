'use strict';
// The evaluator owns hashes, checks, labels and manual readings after frame 0.
// Only the starting pair and grayscale samples are available inside this process.
const fs = require('node:fs'),
  hub = require('../../forge/viewer/repair/hubs.js');
const b = fs.readFileSync(0),
  n = hub.W * hub.H;
let start = JSON.parse(process.argv[2]);
if (b.length % n || b.length < n) throw Error('wrong image length');
let result = [],
  client;
for (let i = 0; i < b.length; i += n) {
  let im = b.subarray(i, i + n);
  if (!i) {
    client = hub.start(im, start);
    result.push(client.initial);
  } else result.push(client.push(im));
  if (!result.at(-1).points) break;
}
process.stdout.write(JSON.stringify(result));
