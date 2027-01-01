'use strict';
const Timing = (() => {
  const { el, assets, text, line, curve, label, checkVideo, eventOnce, clear, seek } = Room;
  const state = assets.timing;
  let demo = 'measure',
    record = null,
    result = null,
    serial = 0;
  const s = (t) => (t / 1000).toFixed(2) + ' s';
  function graph() {
    let h = '';
    const X = (i) => 65 + (524 * i) / 32,
      Y = (y) => 213 - (180 * (y + 150)) / 775;
    for (const n of [-100, 0, 200, 400, 600])
      h += line(65, Y(n), 589, Y(n), '#dbe7dd') + label(54, Y(n) + 5, n, 'end');
    for (let j = 0; j <= 4; j++) h += label(X(8 * j), 240, j + 's', 'middle');
    h += label(16, 16, 'mm');
    if (result) {
      const y = Y(result.line_mm);
      h +=
        line(65, y, 589, y, '#3b645a', 1.6, 'stroke-dasharray="4 4"') +
        label(584, y - 8, result.line_mm + ' mm', 'end');
      for (const [xs, event, color] of [
        [record.x, result.first, '#006951'],
        [record.retry, result.retry, '#c75427'],
      ]) {
        if (!event) continue;
        const valid = xs.slice(0, event.frame + (event.reason === 'invalid marker' ? 0 : 1));
        const points = valid.map((x, i) => [X(i), Y(5 * x)]);
        h += curve(points, color);
        for (const [x, y] of points)
          h += '<circle fill="' + color + '" cx="' + x + '" cy="' + y + '" r="2.3"/>';
        if (points.length) {
          const [x, y] = points.at(-1);
          h +=
            '<circle stroke="#fff" stroke-width="2" r="6" fill="' + color + '" cx="' + x + '" cy="' + y + '"/>';
        }
      }
    }
    el('timeGraph').innerHTML = h;
  }
  function show() {
    const id = result?.action;
    const rejected = (demo === 'early' && !!result?.brake_ms) || (demo === 'drift' && id === 'patch');
    text(
      'watchAdvice',
      el('timeMode').value === 'watch'
        ? 'Wait for a fresh camera signal on every readable start.'
        : 'Use the first film unless the marker times out.',
    );
    text('timeFrame', record?.frame || 'Raised drives');
    text('timeOrigin', demo === 'mine' ? 'Local · unverified' : 'Simulation');
    text(
      'timeTag',
      { measure: 'More evidence', stop: 'Stop', patch: 'Dry proposal', event: 'Measured retry' }[id] ||
        'No command',
    );
    el('timeTag').dataset.warn = id === 'stop' || rejected;
    text(
      'timeHeading',
      {
        measure: 'Measure the retry',
        stop: 'Recover a clear view',
        patch: rejected
          ? 'Reject the ' + s(result.brake_ms) + ' timer'
          : 'Review a ' + s(result?.brake_ms) + ' brake',
        event: rejected
          ? 'Reject the ' + s(result?.brake_ms) + ' timer'
          : 'The trigger chose ' + s(result?.brake_ms),
      }[id] || 'Check the first film',
    );
    text(
      'timeWhy',
      {
        measure:
          result?.first.reason === 'crossing'
            ? 'Leave the robot unchanged. The first measurement may be stale on the next run. Use an independent retry recording.'
            : 'The first run never reached the line in time. Keep all 31 parts. Measure the hub position again during the retry.',
        stop:
          result?.retry?.reason === 'timeout'
            ? 'The retry missed its deadline. Inspect the approach and contact. No command is issued.'
            : 'The marker was missing, ambiguous or out of range. Keep power isolated. Recover a continuous view from GO.',
        patch:
          'Keep all 31 pieces, the 25 mm gap and drive level 6. Only the brake time changes. Review the complete dry schedule.',
        event:
          'The new measurement selected a slot with one sample of processing time. Never reuse this time as a preset.',
      }[id] || 'Use the exact raised frame and a calibrated hub marker file. No recommendation has been made.',
    );
    text('timeGoal', result ? 'Trigger at ' + result.line_mm + ' mm' : '');
    el('timeValues').hidden = !result;
    el('timeValues').innerHTML = result
      ? [
          ['Start brake', '3.05 s'],
          ['Observed', ((result.retry || result.first).frame / 8).toFixed(3) + ' s'],
          ['Proposal', result.brake_ms ? s(result.brake_ms) : 'None'],
        ]
          .map(([k, v]) => '<div>' + k + '<b>' + v + '</b></div>')
          .join('')
      : '';
    const signal = (e) =>
      e.reason === 'crossing' ? 'line reached' : e.reason === 'timeout' ? 'no crossing by deadline' : e.reason;
    text(
      'timeSignal',
      result
        ? 'First film · frame ' +
            result.first.frame +
            ' · ' +
            signal(result.first) +
            (result.retry ? '   /   Retry · frame ' + result.retry.frame + ' · ' + signal(result.retry) : '')
        : 'No trace loaded.',
    );
    el('lineKey').lastElementChild.hidden = !result?.retry;
    el('timeEvidence').hidden = !(
      rejected ||
      ((demo === 'measure' || demo === 'drift') && id === 'event') ||
      (demo === 'mine' && result?.brake_ms)
    );
    el('timeEvidence').dataset.warn = rejected || demo === 'mine';
    text(
      'timeEvidence',
      demo === 'drift'
        ? id === 'event'
          ? 'The camera held in this simulated restart. The first-film timer stopped short. Compare both runs below.'
          : 'Rejected on this simulated retry. Try Watch every retry to inspect the new measurement.'
        : demo === 'early'
          ? 'Rejected in the simulated replay. Even the earliest qualified timer missed this stop. Keep the robot unpowered.'
          : demo === 'measure'
            ? 'This retry held for five seconds in simulation. The first-film comparison at 3.35 s failed.'
            : 'There is no independent stop check for this recording. Do not run the proposal.',
    );
    el('timeReveal').hidden = !state.samples[demo]?.retry || id !== 'measure';
    el('timeRecord').hidden = !result;
    text(
      'timeRecord',
      !result?.brake_ms ? 'Save decision ↓' : rejected ? 'Save dry comparison ↓' : 'Save motor files ↓',
    );
    el('timeAgain').hidden = demo !== 'mine' || !(id === 'measure' || result?.retry);
    graph();
  }
  function packet() {
    if (!result) throw Error('Read a recording first.');
    const files = {},
      json = (o) => JSON.stringify(o, null, 2) + '\n';
    const tracks = { first: record.x };
    if (result.retry) tracks.retry = record.retry;
    for (const [k, v] of Object.entries(tracks))
      files[k + '.jsonl'] =
        v
          .slice(0, result[k].frame + 1)
          .map((x, i) => JSON.stringify({ frame: i, x_5mm: x }))
          .join('\n') + '\n';
    files['decision.json'] = json({
      ...result,
      origin: demo === 'mine' ? 'local, unverified' : 'simulation',
      frame: record.frame,
      crest_mm: record.crest_mm,
      calibration: record.calibration || null,
      policy: el('timeMode').value,
    });
    files['READ-ME.txt'] = [
      el('timeHeading').textContent,
      el('timeWhy').textContent,
      el('timeEvidence').hidden ? '' : el('timeEvidence').textContent,
      result.brake_ms
        ? 'Dry comparison only. Keep every piece. Inspect ASSEMBLY.md and program.json. The 25 mm gap and level 6 are unchanged. A measured retry time must never be used as a preset.'
        : 'Measurement only. This file contains no command for a retry.',
      '',
    ].join('\n\n');
    const parts = state.branches;
    for (const filename of ['LICENSE', 'LICENSE-BSD', 'LICENSE-DATA', 'NOTICE.md'])
      files[filename] = parts[filename];
    if (result.brake_ms) {
      const prefix = 'frames/' + record.frame + '/';
      for (const filename of ['ASSEMBLY.md', 'assembly.json', 'paths.json', 'inventory.csv'])
        files[filename] = parts[prefix + filename];
      for (const filename of ['design.json', 'program.json', 'reference.json'])
        files[filename] = parts[prefix + result.brake_ms + '/' + filename];
      files['before.json'] = state.designs[record.frame];
      files['TEST.md'] = parts['TEST.md'];
      if (Object.values(files).some((v) => typeof v !== 'string')) throw Error('Incomplete dry schedule.');
    }
    return files;
  }
  function compute() {
    const base = state.profiles[record.frame];
    result = Retry.advise(
      el('timeMode').value === 'watch' ? { ...base, cutoff: 0 } : base,
      record.crest_mm,
      record.x,
      record.retry || null,
    );
    show();
  }
  function dataset(key) {
    serial++;
    demo = key;
    el('timeMode').value = 'learned';
    for (const btn of document.querySelectorAll('[data-source]'))
      btn.setAttribute('aria-pressed', btn.dataset.source === key);
    el('customTime').hidden = key !== 'mine';
    result = null;
    record = null;
    if (key === 'mine') {
      resetInput();
      show();
      return;
    }
    const { frame, crest_mm, x } = state.samples[key];
    record = { frame, crest_mm, x };
    compute();
  }
  function reveal() {
    if (state.samples[demo]?.retry && result.action === 'measure') {
      record.retry = state.samples[demo].retry;
      compute();
    }
  }
  const fields = ['retryDesign', 'retryCrest', 'timeFile', 'againFile', 'timeConfirm'];
  function resetInput() {
    for (const k of fields) {
      if (k === 'timeConfirm') el(k).checked = false;
      else el(k).value = '';
    }
    for (const name of ['time', 'again']) {
      clear(el(name + 'Video'));
      el(name + 'Cal').hidden = true;
      text(name + 'Log', '');
    }
  }
  function invalidate(name) {
    serial++;
    if (name === 'time') {
      record = result = null;
      el('timeConfirm').checked = false;
      el('againFile').value = '';
      clear(el('againVideo'));
      el('againCal').hidden = true;
      text('timeLog', '');
    } else if (record) {
      delete record.retry;
      if (record.calibration) delete record.calibration.retry;
      compute();
    }
    text('againLog', '');
    show();
  }
  function config(name) {
    const time = +el(name + 'Go').value,
      origin = +el(name + 'Zero').value / 100,
      scale = +el(name + 'Scale').value,
      direction = el(name + 'Sign').value;
    if (
      !el(name + 'Go').value ||
      !Number.isFinite(time) ||
      time < 0 ||
      time >= 60 ||
      !Number.isInteger(8 * time) ||
      !(origin > 0 && origin < 1) ||
      !(scale >= 100 && scale <= 400)
    )
      throw Error('Set GO in 125 ms steps. Check the origin and image scale.');
    return { go_s: time, origin_fraction: origin, pixels_per_m: scale, direction };
  }
  async function setupFilm(name, file) {
    const video = el(name + 'Video'),
      box = el(name + 'Cal'),
      token = serial;
    clear(video);
    box.hidden = true;
    if (!file || !file.name.toLowerCase().endsWith('.mp4')) return;
    try {
      const loaded = eventOnce(video, 'loadeddata');
      video.src = URL.createObjectURL(file);
      await loaded;
      if (token !== serial) return;
      checkVideo(video);
      box.hidden = false;
      el(name + 'Go').value = 0;
      el(name + 'Scale').value = '';
      el(name + 'Zero').value = '';
      text(name + 'Log', 'Set the ruler and GO before reading this film.');
    } catch (e) {
      if (token === serial) text(name + 'Log', e.message);
    }
  }
  for (const n of ['time', 'again']) {
    const panel = el(n + 'Cal');
    panel.hidden = true;
    const field = (k, title, attrib) =>
      '<label>' + title + '<input type="number" id="' + n + k + '" ' + attrib + '></label>';
    panel.innerHTML =
      '<div class="calGuide"><video id="' +
      n +
      'Video" muted playsinline preload="auto"></video><p id="' +
      n +
      'Help">Enter the horizontal ruler length. Click the foot of the panel, then your second ruler point in the direction of travel.</p></div>' +
      '<div class="fileGrid">' +
      field('Go', 'GO (s)', 'min="0" max="59.875" step="0.125" value="0"') +
      field('Length', 'Ruler length (mm)', 'min="50" max="1500" value="200"') +
      field('Zero', 'Origin (% of width)', 'min="0.01" max="99.99" step="any"') +
      field('Scale', 'Pixels/m at 320 px', 'min="100" max="400" step="any"') +
      '<label>Travel<select id="' +
      n +
      'Sign"><option value="right">To the right</option><option value="left">To the left</option></select></label></div>';
    let first = null;
    panel.oninput = (e) => {
      invalidate(n);
      if (e.target === el(n + 'Go') && Number.isFinite(+e.target.value))
        el(n + 'Video').currentTime = Math.min(el(n + 'Video').duration, Math.max(0, +e.target.value));
      first = null;
    };
    el(n + 'Video').onclick = (e) => {
      invalidate(n);
      const box = e.target.getBoundingClientRect(),
        frac = (e.clientX - box.left) / box.width;
      if (first === null) {
        first = frac;
        el(n + 'Zero').value = +(100 * frac).toFixed(4);
        el(n + 'Scale').value = '';
        text(n + 'Help', 'Now select the second point downstream.');
      } else {
        const span = +el(n + 'Length').value;
        if (!(span >= 50 && span <= 1500)) {
          first = null;
          text(n + 'Help', 'Check the ruler length and mark both points again.');
          return;
        }
        el(n + 'Scale').value = +((320000 * Math.abs(first - frac)) / span).toFixed(3);
        el(n + 'Sign').value = first > frac ? 'left' : 'right';
        first = null;
        text(
          n + 'Help',
          'Ruler set. Confirm the scale and set GO. Click the image to mark both positions again.',
        );
      }
    };
    el(n + 'File').onchange = (e) => {
      first = null;
      invalidate(n);
      setupFilm(n, e.target.files[0]);
    };
  }
  for (const id of ['retryCrest', 'retryDesign']) el(id).oninput = () => invalidate('time');
  el('timeConfirm').onchange = () => {
    if (!el('timeConfirm').checked) invalidate('time');
  };
  async function samples(name, profile, crest, token) {
    const video = el(name + 'Video'),
      f = el(name + 'File').files[0];
    if (!f) throw Error('Choose an MP4 or a JSONL series.');
    const xs = [];
    if (f.name.toLowerCase().endsWith('.jsonl')) {
      if (f.size > 1e6) throw Error('Choose a short measurement series.');
      for (const line of (await f.text()).trimEnd().split('\n')) {
        const row = JSON.parse(line);
        if (
          !row ||
          Object.keys(row).sort().join(',') !== 'frame,x_5mm' ||
          row.frame !== xs.length ||
          !(row.x_5mm === null || Number.isInteger(row.x_5mm))
        )
          throw Error('Supply frame and x_5mm from frame zero with no gaps.');
        xs.push(row.x_5mm);
        if (Retry.event(profile, crest, xs).reason !== 'incomplete') break;
      }
      return { xs, cal: null };
    }
    if (el(name + 'Cal').hidden) throw Error('Load a 16∶9 MP4 or a JSONL series.');
    checkVideo(video);
    const cal = config(name),
      canvas = document.createElement('canvas');
    canvas.width = 320;
    canvas.height = 180;
    const reader = canvas.getContext('2d', { willReadFrequently: true });
    const count = Math.min(32, Math.round((video.duration - cal.go_s) * 8));
    const sign = cal.direction === 'right' ? 1 : -1;
    for (let i = 0; i < count; i++) {
      if (token !== serial) throw Error('Cancelled.');
      await seek(video, cal.go_s + (i + 0.5) / 8);
      if (token !== serial) throw Error('Cancelled.');
      reader.drawImage(video, 0, 0, 320, 180);
      const u = RepairPolicy.readMarker(reader.getImageData(0, 0, 320, 180).data);
      xs.push(
        u === null
          ? null
          : RepairPolicy.even(((u - cal.origin_fraction * 320) * sign * 200) / cal.pixels_per_m),
      );
      text(name + 'Log', 'Measuring frame ' + i + '…');
      if (Retry.event(profile, crest, xs).reason !== 'incomplete') break;
    }
    return { xs, cal };
  }
  async function analyze(name) {
    if (demo !== 'mine') return;
    const token = ++serial,
      first = name === 'time';
    const btn = el(name + 'Analyze');
    if (first) record = result = null;
    else if (!record || (!result?.retry && result?.action !== 'measure')) return;
    if (!first) {
      delete record.retry;
      delete record.calibration.retry;
      compute();
    }
    show();
    btn.disabled = true;
    try {
      const design = el('retryDesign').files[0];
      if (!design || design.size > 1e6)
        throw Error('Use the original 3050/design.json from a supported frame.');
      const bin = new Uint8Array(await design.arrayBuffer());
      const frame = Object.keys(state.designs).find((f) => {
        const target = new TextEncoder().encode(state.designs[f]);
        return target.length === bin.length && target.every((v, i) => v === bin[i]);
      });
      if (!frame) throw Error('Unknown starting bytes. Verify the 3.05 s file, the frame and the gap.');
      if (!el('timeConfirm').checked) throw Error('Confirm the failed start.');
      const crest = +el('retryCrest').value;
      Retry.event(state.profiles[frame], crest, []);
      if (!first) {
        const f1 = el('timeFile').files[0],
          f2 = el('againFile').files[0];
        if (
          !f2 ||
          f1 === f2 ||
          (f1.name === f2.name && f1.lastModified === f2.lastModified && f1.size === f2.size)
        )
          throw Error('Use an independently recorded retry.');
      }
      const data = await samples(name, state.profiles[frame], crest, token);
      if (serial !== token) return;
      if (first) record = { frame, crest_mm: crest, x: data.xs, calibration: { first: data.cal } };
      else {
        record.retry = data.xs;
        record.calibration.retry = data.cal;
      }
      compute();
      text(name + 'Log', frame + ' · ' + data.xs.length + ' samples. Local evidence only.');
    } catch (e) {
      if (token === serial) text(name + 'Log', e.message);
    } finally {
      btn.disabled = false;
    }
  }
  function prices() {
    const rows = state.scores;
    const p = +el('timeBudget').value;
    const names = {
      live: 'Watch every retry',
      prior_live: 'Prior clock',
      first_film: 'First film',
      selective: 'Ask selectively',
      unchanged: 'Unchanged',
    };
    text('unit', p.toFixed(2));
    const ordered = ['unchanged', 'first_film', 'prior_live', 'selective', 'live'];
    const cost = (k) => (rows[k].cost + p * rows[k].observed_retries) / rows[k].held;
    const best = ordered.reduce((a, b) => (cost(b) < cost(a) ? b : a));
    const row = (cells, extra = '') =>
      '<div class="costRow ' + extra + '">' + cells.map((x) => '<span>' + x + '</span>').join('') + '</div>';
    el('policyResults').innerHTML =
      row(['Policy', 'Rescues', 'Reads', 'Cost / win']) +
      ordered
        .map((k) =>
          row(
            [
              names[k],
              '<div class="barTotal"><b style="width:' +
                (100 * rows[k].rescues) / 76 +
                '%"></b><strong>' +
                rows[k].rescues +
                '</strong></div>',
              rows[k].observed_retries,
              cost(k).toFixed(3),
            ],
            k === best ? 'winner' : '',
          ),
        )
        .join('');
    text(
      'preferred',
      names[best] +
        ' has the lowest cost per success at this price. Watching every retry rescued 64 failures. Asking selectively rescued 61 with 51 fewer readings.',
    );
  }
  let playing = null;
  const sync = el('syncFrame');
  function stopVideo() {
    clearInterval(playing);
    playing = null;
    text('syncPlay', 'Play both');
  }
  function frame(n) {
    const t = n / 8;
    sync.value = n;
    text('syncTime', t.toFixed(3) + ' s');
    for (const id of ['staticRun', 'adaptiveRun']) {
      const v = el(id);
      if (v.readyState >= 1) v.currentTime = t + 0.06;
    }
    text('staticClock', t < 2.819 ? '2.75 s command' : t < 4 ? 'Brake fired' : 'Stopped short');
    text(
      'watchClock',
      t < 3.375 ? 'Waiting for line' : t < 3.569 ? 'Signal received' : t < 8.28 ? 'Brake fired' : 'Held 5 s',
    );
    text(
      'syncWhy',
      t < 2.819
        ? 'The two retries have identical initial conditions. Both use drive level 6.'
        : t < 3.375
          ? 'The first timer reached the motors at 2.819 s. The robot stopped short of the goal.'
          : t < 3.569
            ? 'At frame 27, the visible hub midpoint reached the line. The camera allowed 125 ms to process that reading.'
            : 'The 3.50 s command reached the motors at 3.569 s. This simulation held for five seconds. These times apply only to this restart.',
    );
  }
  function loadVideos() {
    if (el('staticRun').hasAttribute('src')) return;
    for (const [id, key] of [
      ['staticRun', 'miss'],
      ['adaptiveRun', 'recover'],
    ]) {
      const v = el(id);
      v.onloadedmetadata = () => frame(+sync.value);
      v.src = 'data:video/mp4;base64,' + state.films[key].video;
    }
    frame(+sync.value);
  }
  sync.oninput = () => {
    stopVideo();
    frame(+sync.value);
  };
  el('syncPlay').onclick = () => {
    if (playing) return stopVideo();
    if (+sync.value >= 79) frame(0);
    text('syncPlay', 'Pause');
    playing = setInterval(() => {
      const i = Math.min(79, +sync.value + 1);
      frame(i);
      if (i === 79) stopVideo();
    }, 125);
  };
  for (const b of el('syncJumps').children)
    b.onclick = () => {
      stopVideo();
      frame(+b.dataset.moment);
    };
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) stopVideo();
  });
  el('timeMode').onchange = () => {
    serial++;
    if (!record) {
      show();
      return;
    }
    delete record.retry;
    if (record.calibration) delete record.calibration.retry;
    el('againFile').value = '';
    clear(el('againVideo'));
    el('againCal').hidden = true;
    compute();
  };
  el('timeBudget').oninput = prices;
  el('timeAnalyze').onclick = () => analyze('time');
  el('againAnalyze').onclick = () => analyze('again');
  el('timeReveal').onclick = reveal;
  el('timeRecord').onclick = () => FieldKit.download(FieldKit.zip(packet()), 'timing-decision.zip');
  el('getRetry').onclick = () =>
    FieldKit.download(
      new Blob([Uint8Array.from(atob(state.zip), (x) => x.charCodeAt(0))], { type: 'application/zip' }),
      'Restart.zip',
    );
  for (const btn of document.querySelectorAll('[data-source]')) btn.onclick = () => dataset(btn.dataset.source);
  dataset('measure');
  prices();
  return {
    select: dataset,
    inspect: () => result,
    packet,
    analyze,
    loadVideos,
    cancel: () => {
      ++serial;
      stopVideo();
    },
  };
})();
(() => {
  const { el } = Room;
  const pages = ['workspace', 'observeDesk', 'timingDesk', 'drawingDesk', 'landingDesk', 'commissionDesk'];
  let started = false;
  const sw = (i) => {
    if (i !== 4) Landing.cancel();
    if (i !== 1) Observe.cancel();
    if (i !== 2) Timing.cancel();
    else Timing.loadVideos();
    Desk.pause();
    Lab.pause();
    pages.forEach((key, n) => {
      el(key).hidden = i !== n;
      el('workModes').children[n].setAttribute('aria-pressed', i === n);
    });
    el('upload').hidden = i !== 0;
    el('jump').href = ['#answer', '#observeName', '#timingName', '#drawingName', '#landingName', '#chooseName'][
      i
    ];
    if (i === 4) Landing.open();
    if (i === 1 && !started) {
      started = true;
      Observe.load();
    }
    window.dispatchEvent(new Event('resize'));
  };
  pages.forEach((_, i) => (el('workModes').children[i].onclick = () => sw(i)));
  if (location.hash === '#build') window.addEventListener('load', () => sw(5), { once: true });
  if (location.hash === '#landing') window.addEventListener('load', () => sw(4), { once: true });
  document.addEventListener(
    'drop',
    (e) => {
      if (!el('commissionDesk').hidden) {
        e.preventDefault();
        e.stopImmediatePropagation();
        document.body.classList.remove('drag');
        if (e.dataTransfer.files[0]) Commission.match(e.dataTransfer.files[0]);
      } else if (!el('landingDesk').hidden) {
        e.preventDefault();
        e.stopImmediatePropagation();
        document.body.classList.remove('drag');
        if (e.dataTransfer.files[0]) Landing.drop(e.dataTransfer.files[0]);
      } else if (!el('drawingDesk').hidden) {
        e.preventDefault();
        e.stopImmediatePropagation();
        document.body.classList.remove('drag');
      } else if (!el('observeDesk').hidden) {
        e.preventDefault();
        e.stopImmediatePropagation();
        document.body.classList.remove('drag');
        if (e.dataTransfer.files[0]) Observe.load(e.dataTransfer.files[0]);
      } else if (!el('timingDesk').hidden && e.target.tagName !== 'INPUT') {
        e.preventDefault();
        e.stopImmediatePropagation();
        document.body.classList.remove('drag');
        Timing.select('mine');
      }
    },
    true,
  );
})();
