'use strict';
const Room = (() => {
  const el = (id) => document.getElementById(id);
  const assets = JSON.parse(el('moredata').textContent);
  const wait = () => new Promise((resolve) => requestAnimationFrame(resolve));
  const text = (id, v) => (el(id).textContent = v);
  const label = (x, y, t, anchor = 'start') =>
    '<text x="' + x + '" y="' + y + '" text-anchor="' + anchor + '">' + t + '</text>';
  const line = (x, y, a, b, c, w = 1, d = '') =>
    '<path stroke="' +
    c +
    '" stroke-width="' +
    w +
    '" ' +
    d +
    ' d="M' +
    x +
    ' ' +
    y +
    ' L' +
    a +
    ' ' +
    b +
    '"/>';
  function curve(points, color, w = 3) {
    let d = '',
      up = true;
    for (const p of points) {
      if (!p) {
        up = true;
        continue;
      }
      d += (up ? 'M' : 'L') + p[0] + ' ' + p[1] + ' ';
      up = false;
    }
    return (
      '<path fill="none" stroke="' +
      color +
      '" stroke-width="' +
      w +
      '" stroke-linecap="round" stroke-linejoin="round" d="' +
      d +
      '"/>'
    );
  }
  function eventOnce(video, type) {
    return new Promise((ok, bad) => {
      let timer = setTimeout(fail, 12000);
      function done() {
        clearTimeout(timer);
        video.removeEventListener(type, success);
        video.removeEventListener('error', fail);
        video.removeEventListener('emptied', aborted);
      }
      function success() {
        done();
        ok();
      }
      function fail() {
        done();
        bad(Error('Unable to decode this video. Choose a local H.264 MP4.'));
      }
      function aborted() {
        done();
        bad(Error('Recording changed.'));
      }
      video.addEventListener(type, success, { once: true });
      video.addEventListener('error', fail, { once: true });
      if (type === 'seeked') video.addEventListener('emptied', aborted, { once: true });
    });
  }
  async function seek(video, t) {
    if (!Number.isFinite(video.duration)) throw Error('Load a clip first.');
    const dest = Math.max(0, Math.min(t, video.duration - 0.001));
    if (!video.seeking && video.readyState >= 2 && Math.abs(video.currentTime - dest) < 0.0001) return;
    // A seeked event can precede the paint of the newly decoded image.
    // Give paused media a presentation boundary before drawing to canvas.
    const src = video.src;
    const done = eventOnce(video, 'seeked');
    video.currentTime = dest;
    await done;
    await wait();
    await wait();
    if (
      src !== video.src ||
      video.seeking ||
      video.readyState < 2 ||
      Math.abs(video.currentTime - dest) > 0.001
    )
      throw Error('The selected frame changed during decoding. Check the recording and try again.');
  }
  function checkVideo(v) {
    if (
      !Number.isFinite(v.duration) ||
      v.duration < 0.75 ||
      v.duration > 60 ||
      Math.abs(v.videoWidth / v.videoHeight - 16 / 9) > 0.025
    )
      throw Error('Use a 16∶9 clip between 0.75 and 60 seconds.');
  }
  function clear(v) {
    const prior = v.getAttribute('src');
    v.pause();
    v.removeAttribute('src');
    v.load();
    if (prior?.startsWith('blob:')) URL.revokeObjectURL(prior);
  }
  function jsonFile(name, data) {
    FieldKit.download(new Blob([JSON.stringify(data, null, 2) + '\n'], { type: 'application/json' }), name);
  }
  return { el, assets, text, wait, line, curve, label, seek, eventOnce, clear, checkVideo, jsonFile };
})();
const Observe = (() => {
  const { el, assets, text, wait, line, curve, label, seek, eventOnce, clear, checkVideo, jsonFile } = Room;
  const origin = el('markOrigin'),
    canvas = el('markImage'),
    video = el('markerFilm'),
    slider = el('markRange'),
    ctx = canvas.getContext('2d'),
    scratch = document.createElement('canvas'),
    glass = el('markLoupe');
  scratch.width = 480;
  scratch.height = 270;
  const rgb = scratch.getContext('2d', { willReadFrequently: true });
  const fields = ['ax', 'ay', 'bx', 'by'];
  let generation = 0,
    index = 0,
    length = 0,
    points = [],
    rows = [],
    manual = [],
    which = 0,
    showing = false,
    ready = false,
    busy = false,
    example = false,
    seekId = 0;
  const changed = new Set();
  let backward = null;
  function status(tag, title, reason, warn = false) {
    text('markState', tag);
    el('markState').dataset.warn = warn;
    text('markHeading', title);
    text('markHelp', reason);
  }
  let comparison = null;
  function tiles(current) {
    const elc = el('pairTiles'),
      d = elc.getContext('2d');
    const a = comparison.rows[comparison.start].points;
    const b = current?.points || [];
    d.imageSmoothingEnabled = false;
    d.clearRect(0, 0, 640, 148);
    for (const [i, p] of [a[0], b[0], a[1], b[1]].entries()) {
      const left = 4 + 160 * i;
      d.fillStyle = '#27413f';
      d.fillRect(left, 0, 152, 148);
      if (!p) {
        d.font = '20px Plex';
        d.fillStyle = 'white';
        d.textAlign = 'center';
        d.fillText('No pair', left + 76, 80);
        continue;
      }
      d.save();
      d.beginPath();
      d.rect(left, 0, 152, 148);
      d.clip();
      d.drawImage(i % 2 ? scratch : comparison.reference, p[0] - 19, p[1] - 18.5, 38, 37, left, 0, 152, 148);
      d.translate(left + 76, 74);
      d.beginPath();
      for (let j = 0; j < 4; j++) {
        d.moveTo(9, 0);
        d.lineTo(23, 0);
        d.rotate(Math.PI / 2);
      }
      d.lineWidth = 4;
      d.strokeStyle = '#092827';
      d.stroke();
      d.lineWidth = 2;
      d.strokeStyle = '#fff';
      d.stroke();
      d.restore();
    }
  }
  const searchColors = {
    anchor: '#153e36',
    manual: '#153e36',
    close: '#148064',
    disagree: '#bf4816',
    search: '#2165bc',
    original: '#b37c28',
    missing: '#cdd7d3',
  };
  function searchControls() {
    const v = comparison?.review;
    el('pairCheck').disabled = busy || !ready || showing || changed.size > 0 || !manual.some(Boolean);
    el('pairIntro').hidden = !!v;
    el('pairCheck').hidden = !!v;
    el('pairFind').hidden = el('pairClear').hidden = !v;
    el('pairClear').disabled = el('pairNext').disabled = busy || showing;
    el('pairNext').hidden = !v?.checks.length;
    if (!v) return;
    const t = v.totals;
    text(
      'pairStats',
      t.close +
        ' close · ' +
        t.disagree +
        ' disagree · ' +
        t.search +
        ' search only · ' +
        t.original +
        ' original only · ' +
        t.missing +
        ' gaps',
    );
    const row = v.measurements[index - v.start];
    const diff = row?.difference_px;
    const note = diff != null && row.status !== 'anchor' ? diff.toFixed(1) + ' px apart. ' : '';
    text(
      'pairHeading',
      'Frame ' +
        index +
        ' · ' +
        v.checks.length +
        ' review ' +
        (v.checks.length === 1 ? 'section' : 'sections'),
    );
    text('pairMessage', row ? note + TraceReview.explain[row.status] : 'Before the initial pair.');
    el('pairMessage').dataset.warn = !!row && !['anchor', 'close', 'manual'].includes(row.status);
    el('pairBar').innerHTML = v.measurements
      .map(
        (p) =>
          '<i style="background:' +
          searchColors[p.status] +
          (p.frame === index ? ';box-shadow:0 0 0 2px #203e35;z-index:1' : '') +
          '"></i>',
      )
      .join('');
    tiles(row);
  }
  async function searchPair() {
    if (busy || el('pairCheck').disabled || comparison?.review) return;
    const token = ++generation;
    busy = true;
    glass.hidden = true;
    let jump = null;
    try {
      const start = manual.findIndex(Boolean);
      if (start < 0 || !(await draw(start, token))) return;
      const tracker = Locate.start(pixels(), rows[start].points);
      const reference = document.createElement('canvas');
      reference.width = 480;
      reference.height = 270;
      reference.getContext('2d').drawImage(scratch, 0, 0);
      const trace = [];
      trace[start] = tracker.initial;
      comparison = { start, rows: trace, reference };
      points = rows[start].points.map((p) => p.slice());
      status(
        'Second reading',
        'Checking the original track',
        'Blue diamonds are separate candidate positions. The first reading stays intact.',
      );
      update();
      while (index + 1 < length) {
        if (token !== generation || !(await draw(index + 1, token))) return;
        points = rows[index]?.points?.map((p) => p.slice()) || [];
        const current = (trace[index] = tracker.push(pixels()));
        update();
        if (current.reason?.startsWith('Four frames')) break;
        await wait();
      }
      if (token !== generation) return;
      trace.length = length;
      const report = (comparison.review = TraceReview.summary(rows, trace, start, manual));
      jump = report.checks[0]?.inspect ?? start + Math.floor((length - 1 - start) / 2);
    } catch (e) {
      if (token === generation) {
        comparison = null;
        status('No second reading', 'Check the first pair', e.message, true);
      }
    } finally {
      if (token === generation) {
        busy = false;
        which = points.length ? -1 : 0;
        if (jump !== null) await inspect(jump);
        update();
      }
    }
  }
  el('pairCheck').onclick = searchPair;
  el('pairClear').onclick = () => {
    comparison = null;
    update();
  };
  el('pairNext').onclick = () => {
    const list = comparison?.review?.checks;
    if (!list?.length) return;
    const i = list.findIndex((v) => v.start <= index && index <= v.end);
    inspect(list[(i + 1) % list.length].inspect);
  };
  function info() {
    let start = null,
      theta = 0;
    return rows.map((row, i) => {
      if (!row?.points) return null;
      const v = HubPair.geometry(...row.points);
      if (!start) {
        start = v;
        theta = v.theta;
      }
      const a = v.theta - theta;
      return {
        frame: i,
        t: i / 12,
        x: v.x - start.x,
        angle: (-Math.atan2(Math.sin(a), Math.cos(a)) * 180) / Math.PI,
        origin: manual[i] ? 'manual' : 'tracked',
        points: row.points,
        match: row.quality,
      };
    });
  }
  function plot() {
    const data = info(),
      seen = data.filter(Boolean);
    const X = (i) => 61 + (526 * i) / Math.max(1, length - 1);
    let s = '';
    const graphs = [
      ['x', 'Travel · px', '#056c59', 11],
      ['angle', 'Tilt · °', '#bb5325', 88],
    ];
    for (const [k, name, c, y] of graphs) {
      const values = seen.map((d) => d[k]),
        lo = Math.min(0, ...values),
        hi = Math.max(1, ...values),
        Y = (v) => y + 54 - (41 * (v - lo)) / (hi - lo);
      s += label(0, y + 5, name);
      s += line(61, y + 57, 587, y + 57, '#d1ddd7') + line(61, y + 12, 61, y + 57, '#d1ddd7');
      s += label(53, y + 24, Math.round(hi), 'end') + label(53, y + 56, Math.round(lo), 'end');
      s += curve(
        Array.from(data, (v) => (v ? [X(v.frame), Y(v[k])] : null)),
        c,
      );
      for (const r of seen.filter((d) => d.origin === 'manual' || d.frame === index))
        s += '<circle cx="' + X(r.frame) + '" cy="' + Y(r[k]) + '" r="4.4" stroke="#fff" fill="' + c + '"/>';
    }
    s += line(X(index), 18, X(index), 146, '#18433b', 1.4, 'stroke-dasharray="3 3"');
    for (let j = 0; j <= 4; j++)
      s += label(
        61 + j * 131.5,
        168,
        +((j * Math.max(0, length - 1)) / 48).toFixed(1) + 's',
        j === 4 ? 'end' : 'middle',
      );
    el('markGraph').innerHTML = s;
    const p = data[index];
    text('markDelta', p ? +p.x.toFixed(1) + ' px' : '—');
    text('markRotation', p ? +p.angle.toFixed(1) + '°' : '—');
    text('markCount', seen.filter((d) => d.origin === 'tracked').length + ' / ' + Math.max(0, length - 1));
    el('markSave').disabled = busy || !seen.length;
    for (const id of ['markPeak', 'markTilt', 'markLast']) el(id).disabled = busy || !ready || !seen.length;
  }
  function update() {
    slider.value = index;
    text('markClock', 'Frame ' + index + ' / ' + Math.max(0, length - 1));
    text('markSeconds', (index / 12).toFixed(2) + ' s');
    const complete = points.length === 2 && points.every((p) => p && p.every(Number.isFinite));
    el('markRun').disabled = !busy && (!ready || !complete || index >= length - 1 || showing);
    text('markRun', busy ? 'Pause tracking' : 'Track forward');
    el('markPrev').disabled = busy || !ready || index <= 0;
    el('markNext').disabled = busy || !ready || index + 1 >= length;
    slider.disabled = busy || !ready;
    for (const key of ['markA', 'markB', 'markReset', ...fields]) el(key).disabled = busy || !ready || showing;
    fields.forEach((id, i) => (el(id).value = points[i >> 1]?.[i % 2] ?? ''));
    el('markA').setAttribute('aria-pressed', which === 0);
    el('markB').setAttribute('aria-pressed', which === 1);
    checkControls(complete);
    searchControls();
    paint();
    plot();
  }
  function checkFrame(i) {
    const a = rows[i]?.points,
      b = backward?.rows[i]?.points;
    if (!b) return null;
    const gap = a ? Math.max(...a.map((p, j) => Math.hypot(p[0] - b[j][0], p[1] - b[j][1]))) : null;
    return {
      frame: i,
      points: b,
      origin: i === backward.start ? backward.origin : 'backward',
      difference_px: gap === null ? null : +gap.toFixed(3),
      status:
        i === backward.start
          ? 'anchor'
          : !a
            ? 'backward only'
            : gap > 4
              ? 'disagreement'
              : 'within four pixels',
    };
  }
  function reviewData() {
    if (!backward) return null;
    const readings = backward.rows.map((_, i) => checkFrame(i)).filter(Boolean);
    return {
      start: backward.start,
      stop: backward.stop,
      reason: backward.reason,
      use: 'retrospective inspection only',
      measurements: readings,
    };
  }
  function worst() {
    return reviewData()
      ?.measurements.filter((d) => d.status !== 'anchor' && d.difference_px !== null)
      .sort((a, b) => b.difference_px - a.difference_px)[0];
  }
  function checkControls(complete) {
    const seen = rows.some((v, i) => v?.points && i < index);
    el('markReverse').disabled = busy || showing || !ready || !complete || changed.size !== 2 || !seen;
    const result = reviewData();
    el('reviewDemo').hidden = !example || !ready || !rows[0]?.points || Boolean(result);
    el('reviewDemo').disabled = busy || showing;
    for (const key of ['reviewResults', 'reviewClear', 'reviewKey']) el(key).hidden = !result;
    el('reviewJump').hidden = !result || !worst();
    for (const k of ['reviewJump', 'reviewClear']) el(k).disabled = busy || showing;
    text(
      'reviewHelp',
      result
        ? 'Violet squares show a separate estimate. Compare both points. Gaps in the original stay empty.'
        : seen
          ? 'Choose Mark again and select A and B on a later clear frame. Check backward keeps your forward trace.'
          : 'Track forward first. Then choose a later frame and mark both points again to check earlier readings.',
    );
    if (!result) return;
    const set = result.measurements;
    const count = (s) => set.filter((r) => r.status === s).length;
    text(
      'reviewSummary',
      count('within four pixels') +
        ' close · ' +
        count('disagreement') +
        ' disagree by over 4 px · ' +
        count('backward only') +
        ' backward only',
    );
    const current = checkFrame(index);
    const summary = !current
      ? 'No backward reading on this frame.'
      : current.status === 'anchor'
        ? 'Starting pair for the backward check.'
        : current.difference_px === null
          ? 'Only the backward estimate reached this frame.'
          : 'Largest point difference · ' + current.difference_px.toFixed(2) + ' px';
    text('reviewRead', summary);
    el('reviewRead').dataset.warn = current?.status === 'disagreement';
    const colors = {
      'within four pixels': '#117759',
      disagreement: '#b94a0b',
      'backward only': '#734f9c',
      anchor: '#102c26',
    };
    el('reviewStrip').innerHTML = Array.from({ length }, (_, i) => {
      const color = colors[checkFrame(i)?.status] || '#dae0dc';
      return (
        '<i style="background:' +
        color +
        (i === index ? ';box-shadow:0 0 0 2px #203e35;z-index:1' : '') +
        '"></i>'
      );
    }).join('');
  }
  function paint() {
    ctx.setTransform(2, 0, 0, 2, 0, 0);
    ctx.fillStyle = '#183632';
    ctx.fillRect(0, 0, 480, 270);
    if (!ready) return;
    ctx.drawImage(scratch, 0, 0);
    const tail = info().slice(Math.max(0, index - 27), index + 1);
    ctx.strokeStyle = '#fffc';
    ctx.lineWidth = 1.6;
    ctx.beginPath();
    let pen = false;
    for (const q of tail) {
      if (!q) {
        pen = false;
        continue;
      }
      const pair = HubPair.geometry(...q.points);
      if (pen) ctx.lineTo(pair.x, pair.y);
      else ctx.moveTo(pair.x, pair.y);
      pen = true;
    }
    ctx.stroke();
    const ps = points.map((p) => (p && p.every(Number.isFinite) ? p : null));
    if (ps[0] && ps[1]) {
      ctx.beginPath();
      ctx.moveTo(...ps[0]);
      ctx.lineTo(...ps[1]);
      ctx.lineWidth = 3.6;
      ctx.strokeStyle = '#093b32';
      ctx.stroke();
      ctx.strokeStyle = 'white';
      ctx.lineWidth = 1.6;
      ctx.stroke();
    }
    ps.forEach((p, i) => {
      if (!p) return;
      const [x, y] = p,
        c = i ? '#cf5927' : '#00684f';
      ctx.beginPath();
      ctx.arc(x, y, 7.5, 0, Math.PI * 2);
      ctx.lineWidth = 3.8;
      ctx.strokeStyle = '#fff';
      ctx.stroke();
      ctx.lineWidth = 2.2;
      ctx.strokeStyle = c;
      ctx.stroke();
      ctx.fillStyle = '#fff';
      ctx.fillRect(x - 1.25, y - 1.25, 2.5, 2.5);
      const v = y < 42 ? y + 23 : y - 24;
      ctx.fillStyle = c;
      ctx.beginPath();
      ctx.arc(x, v, 8, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = 'white';
      ctx.font = 'bold 10px Plex';
      ctx.textAlign = 'center';
      ctx.fillText(i ? 'B' : 'A', x, v + 3.3);
    });
    for (const [x, y] of comparison?.rows[index]?.points || []) {
      ctx.beginPath();
      ctx.moveTo(x, y - 14);
      ctx.lineTo(x + 14, y);
      ctx.lineTo(x, y + 14);
      ctx.lineTo(x - 14, y);
      ctx.closePath();
      ctx.lineWidth = 3.8;
      ctx.strokeStyle = 'white';
      ctx.stroke();
      ctx.lineWidth = 2;
      ctx.strokeStyle = '#115cca';
      ctx.stroke();
    }
    for (const [x, y] of backward?.rows[index]?.points || []) {
      ctx.strokeStyle = '#fff';
      ctx.lineWidth = 3.3;
      ctx.strokeRect(x - 10, y - 10, 20, 20);
      ctx.strokeStyle = '#7232aa';
      ctx.lineWidth = 2;
      ctx.strokeRect(x - 10, y - 10, 20, 20);
    }
  }
  function abandon() {
    generation++;
    seekId++;
    busy = false;
    showing = false;
    glass.hidden = true;
  }
  function reset() {
    abandon();
    clear(video);
    comparison = null;
    backward = null;
    changed.clear();
    ready = false;
    rows = [];
    manual = [];
    index = 0;
    length = 0;
    points = [];
    which = 0;
    slider.max = 0;
    text('markOrigin', 'No clip');
    status(
      'Local files only',
      'Choose a side view',
      'Use a 16∶9 MP4 up to 60 seconds. Mark two features with visible edges.',
    );
    update();
  }
  async function draw(i, token) {
    const s = ++seekId;
    await seek(video, (i + 0.5) / 12);
    if (s !== seekId || token !== generation) return false;
    rgb.drawImage(video, 0, 0, 480, 270);
    index = i;
    return true;
  }
  async function load(file = null) {
    reset();
    example = !file;
    const token = generation;
    try {
      status('Opening', 'Reading the first frame', 'The clip stays on this computer.');
      const loaded = eventOnce(video, 'loadeddata');
      video.src = file ? URL.createObjectURL(file) : 'data:video/mp4;base64,' + assets.unmarked.video;
      await loaded;
      if (token !== generation) return;
      checkVideo(video);
      length = Math.min(720, Math.floor(video.duration * 12 + 0.001));
      slider.max = length - 1;
      if (!(await draw(0, token))) return;
      ready = true;
      origin.textContent = file ? 'Local · unverified' : 'Simulation · F104';
      if (example) {
        points = assets.unmarked.anchors.map((p) => p.slice());
        which = -1;
        status(
          'Example ready',
          'Follow the two hubs',
          'The points are set on frame 0. Track forward to see when the image becomes ambiguous.',
        );
      } else
        status(
          'Mark two points',
          'Start at the rear hub',
          'Click the rear hub, then the front hub on this side. Other fixed features also work. Avoid moving spokes.',
        );
      update();
    } catch (err) {
      if (token === generation) {
        reset();
        status('No reading', 'Check the recording', err.message, true);
      }
    }
  }
  function coords(e) {
    const box = canvas.getBoundingClientRect();
    return [(480 * (e.clientX - box.left)) / box.width, (270 * (e.clientY - box.top)) / box.height].map(
      (v) => Math.round(v * 100) / 100,
    );
  }
  canvas.onpointermove = (e) => {
    if (!ready || busy || showing || e.pointerType === 'touch') return;
    const [x, y] = coords(e);
    glass.hidden = false;
    glass.style.right = x > 300 ? 'auto' : '12px';
    glass.style.left = x > 300 ? '12px' : 'auto';
    const g = glass.getContext('2d');
    g.fillStyle = '#132f30';
    g.fillRect(0, 0, 160, 160);
    g.imageSmoothingEnabled = false;
    g.drawImage(scratch, x - 18, y - 18, 36, 36, 0, 0, 160, 160);
    g.strokeStyle = '#fff';
    g.lineWidth = 1.8;
    g.beginPath();
    g.arc(80, 80, 12, 0, Math.PI * 2);
    g.stroke();
    g.fillRect(78, 78, 4, 4);
  };
  canvas.onpointerleave = () => (glass.hidden = true);
  function edit() {
    which = !points[0] ? 0 : !points[1] ? 1 : -1;
    if (which < 0)
      status(
        'Pair ready',
        'Check the point order',
        'Track forward to replace later measurements or check backward to compare against the saved path. Keep A and B in the original order.',
      );
    else
      status(
        'Point ' + (which ? 'B' : 'A'),
        'Mark the ' + (which ? 'front' : 'rear') + ' hub',
        'Click a feature firmly attached to the robot. Follow the same details on every frame.',
      );
    update();
  }
  canvas.onclick = (e) => {
    if (!ready || busy || showing) return;
    const pt = coords(e);
    let i = which;
    if (i < 0)
      i =
        Math.hypot(pt[0] - points[0][0], pt[1] - points[0][1]) <=
        Math.hypot(pt[0] - points[1][0], pt[1] - points[1][1])
          ? 0
          : 1;
    points[i] = pt;
    changed.add(i);
    edit();
  };
  fields.forEach(
    (id) =>
      (el(id).onchange = () => {
        const pairs = fields.map((key) => (el(key).value === '' ? null : +el(key).value));
        points = [pairs.slice(0, 2), pairs.slice(2)];
        changed.add(fields.indexOf(id) >> 1);
        edit();
      }),
  );
  ['markA', 'markB'].forEach(
    (key, i) =>
      (el(key).onclick = () => {
        which = i;
        update();
      }),
  );
  el('markReset').onclick = () => {
    changed.clear();
    points = [];
    edit();
  };
  async function inspect(i) {
    if (!ready || busy) return;
    const token = generation;
    i = Math.max(0, Math.min(length - 1, Math.round(i)));
    showing = true;
    try {
      if (!(await draw(i, token))) return;
      changed.clear();
      points = rows[i]?.points?.map((p) => p.slice()) || [];
      which = points.length ? -1 : 0;
      if (points.length)
        status(
          manual[i] ? 'Manual anchor' : 'Automatic reading',
          'Frame ' + i,
          'Check both hubs before trusting a reading. You can correct their positions or resume from this frame.',
        );
      else
        status(
          'No estimate',
          'Mark the pair again',
          'There is no measurement at this frame. Start a new segment here. Earlier gaps stay empty.',
          true,
        );
      showing = false;
      update();
    } catch (e) {
      if (generation === token) {
        showing = false;
        status('No frame', 'Check the recording', e.message, true);
        update();
      }
    }
  }
  function pixels() {
    return HubPair.gray(rgb.getImageData(0, 0, 480, 270).data);
  }
  function cancel() {
    if (!busy) return;
    if (!comparison?.review) comparison = null;
    abandon();
    changed.clear();
    points = rows[index]?.points?.map((p) => p.slice()) || [];
    which = points.length ? -1 : 0;
    status('Paused', 'Review this frame', 'Resume tracking or select two new points.');
    update();
  }
  async function run() {
    if (busy) {
      cancel();
      return;
    }
    if (!ready || showing || el('markRun').disabled) return;
    const token = ++generation;
    busy = true;
    glass.hidden = true;
    try {
      const tracker = HubPair.start(pixels(), points);
      comparison = null;
      backward = null;
      changed.clear();
      const same = rows[index] && JSON.stringify(rows[index].points) === JSON.stringify(points);
      if (!same) {
        rows[index] = tracker.initial;
        manual[index] = true;
      }
      rows.length = index + 1;
      manual.length = index + 1;
      status('Measuring', 'Tracking both points', 'Pause to review a frame or wait for a break in the track.');
      update();
      while (index + 1 < length) {
        if (token !== generation || !(await draw(index + 1, token))) return;
        const val = tracker.push(pixels());
        rows[index] = val;
        manual[index] = false;
        points = val.points?.map((p) => p.slice()) || [];
        if (!val.points) {
          which = 0;
          status(
            'Track interrupted',
            'Check frame ' + index,
            val.reason + ' Mark A and B again on a clear frame. No missing point will be filled in.',
            true,
          );
          break;
        }
        which = -1;
        update();
        await wait();
      }
      if (token !== generation) return;
      if (index === length - 1 && rows[index]?.points)
        status(
          'End of clip',
          'Inspect the trace',
          'Check the overlay at peak tilt and farthest travel before relying on this estimate.',
        );
    } catch (e) {
      if (generation === token) status('No estimate', 'Check the points', e.message, true);
    } finally {
      if (token === generation) {
        busy = false;
        update();
      }
    }
  }
  async function review(origin = 'manual') {
    if (!ready || busy || showing || el('markReverse').disabled) return;
    const token = ++generation,
      start = index;
    busy = true;
    glass.hidden = true;
    try {
      const tracker = HubPair.start(pixels(), points);
      const lower = rows.findIndex((v) => v?.points);
      backward = { start, stop: start, origin, reason: null, rows: [] };
      backward.rows[index] = tracker.initial;
      changed.clear();
      status(
        'Checking backward',
        'Looking for the same pair',
        'Only the violet outlines change. The forward track stays intact.',
      );
      update();
      while (index > lower) {
        if (token !== generation || !(await draw(index - 1, token))) return;
        const sample = tracker.push(pixels());
        points = rows[index]?.points?.map((p) => p.slice()) || [];
        which = points.length ? -1 : 0;
        if (!sample.points) {
          backward.reason = sample.reason;
          break;
        }
        backward.rows[index] = sample;
        backward.stop = index;
        update();
      }
      if (token !== generation) return;
      const jump = worst()?.frame ?? backward.stop;
      if (jump !== index && !(await draw(jump, token))) return;
      points = rows[index]?.points?.map((p) => p.slice()) || [];
      which = points.length ? -1 : 0;
      status(
        'Retrospective check',
        'Compare the two directions',
        backward.reason
          ? 'Backward check ended at frame ' + backward.stop + '. ' + backward.reason
          : 'Inspect the violet squares against the two forward readings. A close match can still be wrong.',
        Boolean(backward.reason),
      );
    } catch (e) {
      if (generation === token) status('No estimate', 'Check the later pair', e.message, true);
    } finally {
      if (generation === token) {
        busy = false;
        update();
      }
    }
  }
  async function reviewDemo() {
    if (!example || !ready || busy || showing || !rows[0]?.points) return;
    const { frame, points: sample } = assets.unmarked.review_anchor;
    const token = generation;
    await inspect(frame);
    if (token !== generation || busy || index !== frame || showing) return;
    points = sample.map((p) => p.slice());
    changed.add(0);
    changed.add(1);
    update();
    await review('example clicks');
  }
  function extreme(key) {
    let best;
    for (const v of info()) if (v && (!best || Math.abs(v[key]) > Math.abs(best[key]))) best = v;
    if (best) inspect(best.frame);
  }
  function output() {
    const readings = info();
    return {
      source: example ? 'simulated F104' : 'local, unverified',
      units: '480 × 270 px, degrees counterclockwise, relative to first marked pair',
      sample_hz: 12,
      physical_pass: null,
      backward_check: reviewData(),
      search_check: comparison?.review ?? null,
      measurements: Array.from(
        { length },
        (_, i) => readings[i] || { frame: i, points: null, reason: rows[i]?.reason || 'unmeasured' },
      ),
    };
  }
  el('markLast').onclick = () => inspect(rows.findLastIndex((r) => r?.points));
  el('markPeak').onclick = () => extreme('x');
  el('markTilt').onclick = () => extreme('angle');
  el('markRun').onclick = run;
  el('markReverse').onclick = () => review();
  el('reviewDemo').onclick = reviewDemo;
  el('reviewJump').onclick = () => {
    const m = worst();
    if (m) inspect(m.frame);
  };
  el('reviewClear').onclick = () => {
    backward = null;
    update();
    inspect(index);
  };
  slider.oninput = () => inspect(+slider.value);
  el('markPrev').onclick = () => inspect(index - 1);
  el('markNext').onclick = () => inspect(index + 1);
  el('markSave').onclick = () => jsonFile('motion.json', output());
  el('markClear').onclick = reset;
  el('markChoose').onclick = () => el('markUpload').click();
  el('markSample').onclick = () => load();
  el('markUpload').onchange = (e) => {
    const f = e.target.files[0];
    e.target.value = '';
    if (f) load(f);
  };
  reset();
  return { run, load, inspect, output, cancel, review, reviewDemo, searchPair, ready: () => ready };
})();
