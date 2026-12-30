'use strict';
const Desk = (() => {
  const db = JSON.parse(document.getElementById('data').textContent);
  const el = (id) => document.getElementById(id),
    all = (q) => [...document.querySelectorAll(q)];
  const text = (id, v) => (el(id).textContent = v),
    show = (id, v) => (el(id).hidden = !v);
  const esc = (v) =>
    String(v)
      .replaceAll('&', '&amp;')
      .replaceAll('<', '&lt;')
      .replaceAll('>', '&gt;')
      .replaceAll('"', '&quot;');
  const sec = (t) => t.toFixed(2) + ' s',
    mm = (t) => +t.toFixed(1) + ' mm';
  const options = (items) =>
    items.map(([v, label]) => '<option value="' + esc(v) + '">' + esc(label) + '</option>').join('');
  const selected = (node, state) => node.setAttribute('aria-pressed', String(state));
  const stock = { ...db.stock },
    cases = [...db.examples],
    clip = el('clip'),
    scrub = el('scrub');
  const shortName = (p) =>
    p
      .replace(/\/\d+\/\d+\/.*/, '')
      .replace(/\/\d+$/, '')
      .replace('deck0', 'Deck 0')
      .replace(/^./, (s) => s.toUpperCase());
  let id = 0,
    record,
    original,
    candidate,
    old,
    next,
    result,
    exchange,
    activeView = 'changes',
    step = 0,
    originalView = false;
  let renderer = null,
    rendered = null,
    frame = 15,
    raf = null;
  const plots = {};
  function captureFrame(n, seek = true) {
    frame = Math.max(0, Math.min(record.x.length - 1, Math.round(n)));
    scrub.value = frame;
    const t = record.setup.camera.go_s + frame / 8;
    if (seek && Number.isFinite(clip.duration)) clip.currentTime = Math.min(t + 1 / 16, clip.duration - 0.001);
    text('time', sec(frame / 8));
    text('position', mm(5 * record.x[frame]));
    text('clock', 'F ' + String(frame).padStart(2, '0') + ' / ' + (record.x.length - 1));
    const cursor = el('cursor');
    if (cursor) {
      const u = plots.x(frame);
      cursor.setAttribute('transform', 'translate(' + u + ' 0)');
      el('marker').setAttribute('cy', plots.y(record.x[frame] * 5));
      if (el('ghost')) el('ghost').setAttribute('cy', plots.y(cases[1 - id].x[frame] * 5));
    }
  }
  function pause() {
    clip.pause();
    cancelAnimationFrame(raf);
    el('playShape').setAttribute('d', 'M5 2L18 10 5 18Z');
    el('play').setAttribute('aria-label', 'Play recording');
  }
  async function play() {
    if (!clip.paused) {
      pause();
      return;
    }
    if (frame >= record.x.length - 1) captureFrame(0);
    try {
      await clip.play();
    } catch {
      feedback('The browser cannot play this MP4. The stored track remains available.');
      return;
    }
    el('playShape').setAttribute('d', 'M4 3H8V17H4Z M12 3H16V17H12Z');
    el('play').setAttribute('aria-label', 'Pause recording');
    function tick() {
      const i = Math.floor((clip.currentTime - record.setup.camera.go_s) * 8 + 0.01);
      if (i !== frame) captureFrame(i, false);
      if (i >= record.x.length - 1 || clip.ended) {
        pause();
        return;
      }
      raf = requestAnimationFrame(tick);
    }
    tick();
  }
  function feedback(value) {
    text('dry', value);
  }
  function plot() {
    const x = record.x,
      ghost = id < 2 && el('compare').checked ? cases[1 - id].x : null;
    const X = (i) => 46 + (545 * i) / 48,
      low = Math.floor((Math.min(...x, 0) * 5) / 100) * 100;
    const high = Math.ceil((5 * Math.max(...x, ...(ghost || []), 120)) / 200) * 200;
    const Y = (h) => 124 - ((h - low) * 106) / (high - low);
    plots.x = X;
    plots.y = Y;
    const line = (a, b, c, d, color, extra = '') =>
      '<line x1="' +
      a +
      '" y1="' +
      b +
      '" x2="' +
      c +
      '" y2="' +
      d +
      '" stroke="' +
      color +
      '" ' +
      extra +
      '/>';
    const label = (a, b, w, align = 'middle') =>
      '<text font-family="Mono, monospace" font-size="12" fill="#47655e" x="' +
      a +
      '" y="' +
      b +
      '" text-anchor="' +
      align +
      '">' +
      w +
      '</text>';
    const trace = (v, color, width, more = '') =>
      '<polyline fill="none" stroke-linejoin="round" stroke-linecap="round" stroke-width="' +
      width +
      '" stroke="' +
      color +
      '" points="' +
      v.map((u, i) => X(i) + ',' + Y(5 * u)).join(' ') +
      '" ' +
      more +
      '/>';
    let a = '';
    const ticks = high > 800 ? 400 : 200;
    for (let k = 0; k <= high; k += ticks)
      a += line(46, Y(k), 591, Y(k), '#dce6dd') + label(37, Y(k) + 4, k, 'end');
    for (let j = 0; j <= 6; j++)
      a += line(X(j * 8), 15, X(j * 8), 125, '#e9eee7') + label(X(8 * j), 145, j + 's');
    a += label(36, 12, 'mm', 'end');
    if (ghost) a += trace(ghost, '#c4643e', 2.5, 'stroke-dasharray="5 5"');
    a += trace(x, '#006c53', 3.6);
    function brake(t, c) {
      return line(X(t * 8), 15, X(t * 8), 126, c, 'stroke-width="1.6" stroke-dasharray="3 3"');
    }
    a += brake(original.time, '#67736a');
    if (candidate && candidate.time !== original.time) a += brake(candidate.time, '#087d59');
    a += label(X(8 * original.time), 11, 'brake');
    a +=
      '<g id="cursor">' +
      line(0, 14, 0, 125, '#153a39', 'stroke-width="1.6"') +
      (ghost ? '<circle id="ghost" r="4.5" fill="#c4643e" stroke="white" stroke-width="1.5"/>' : '') +
      '<circle id="marker" r="5.6" fill="#0a6853" stroke="white" stroke-width="2"/></g>';
    el('plot').innerHTML = a;
    captureFrame(frame, false);
  }
  function headline() {
    if (!candidate) return 'Stop before rebuilding';
    if (result.action === 'rebuild') {
      if (exchange.pick.some(([k]) => k === '32020c01')) return 'Exchange four wheels';
      if (exchange.pick.some(([k]) => ['3703', '32018'].includes(k)) && old.type === next.type)
        return 'Replace both rails';
      return exchange.kept === exchange.count ? 'Reposition the drive' : 'Change the drive frame';
    }
    const ms = Math.round((candidate.time - original.time) * 1000);
    if (!ms) return 'Change the drive level';
    if (
      candidate.program[0].level !== original.program[0].level ||
      candidate.program.length !== original.program.length
    )
      return 'Revise the drive timing';
    return 'Brake ' + Math.abs(ms) + ' ms ' + (ms > 0 ? 'later' : 'earlier');
  }
  function explain() {
    const lines = [];
    const m = result.motion;
    if (m) {
      const mark = m.frame == null ? 'never reached 200 mm' : 'reached 200 mm at frame ' + m.frame;
      lines.push(
        'At 8 frames per second, the marker ' +
          mark +
          '. It peaked at ' +
          mm(m.peak) +
          ' after ' +
          (m.top / 8).toFixed(3) +
          ' s and finished at ' +
          mm(m.last) +
          '.',
      );
      if (id < 2)
        lines.push(
          'Both example runs cross the same 200 mm mark at frame 15. The solid line is selected. The dashed orange line follows the other robot. The grey tick shows the original brake. A green tick marks a proposed brake.',
        );
      if (result.aim != null) {
        lines.push(
          'The timing estimate aims ' +
            mm(result.aim) +
            ' along the course, 40% into the interval in which the whole robot fits. ' +
            (result.speed
              ? 'It uses the late and average speeds to estimate the missing ' + mm(result.remaining) + '.'
              : 'It uses the observed crossing time and a 120 ms lead.') +
            ' Changes are bounded and rounded to 50 ms.',
        );
      }
      if (result.min != null)
        lines.push(
          'The lowest weighted support for this candidate across three marker origins is ' +
            Math.round(100 * result.min) +
            '%. Support among the closest examples is ' +
            Math.round(100 * result.local) +
            '%. These are model comparisons, not calibrated physical probabilities.',
        );
      if (result.before) {
        const w = result.before;
        lines.push(
          'The underside sweep places ' +
            w.part +
            ' at X = ' +
            mm(w.station) +
            ' with ' +
            mm(w.gap) +
            ' clearance. ' +
            (result.before === result.larger
              ? ''
              : 'On larger wheels the closest clearance is ' + mm(result.larger.gap) + '. ') +
            (result.locked
              ? 'The video shows a powered plateau near that location.'
              : 'No powered plateau aligned with that location.') +
            ' A negative gap predicts interference. Confirm the contact before removing parts.',
        );
      }
      if (!original.approved)
        lines.push(
          'The starting design failed the separate Ramp 1 check. It is accepted as evidence only. Every suggested output must pass that check.',
        );
      if (old.section.excess_mm > 1)
        lines.push(
          'A simplified box gives ' +
            mm(old.section.box_mm) +
            ' of clearance everywhere. At the centre, ' +
            old.section.center_part +
            ' is actually modeled ' +
            mm(old.section.center_mm) +
            ' above the floor. Measure the underside and look for a physical contact before relying on a box-only stall.',
        );
      if (result.estimate != null)
        lines.push(
          'Estimated marker stop at ' +
            mm(result.estimate) +
            ' under the new program. This is a calculation from the first run. No second clip enters the estimate.',
        );
    }
    if (!m)
      lines.push(
        'Check the indicated source and recover an uncut, calibrated view. No parts or motor commands have been issued.',
      );
    if (id < 2)
      lines.push(
        'For the original twelve-program comparison select Checked menu only. The two examples helped shape the decision rule. Use the reserved studies to assess transfer.',
      );
    el('mechanism').innerHTML = lines.map((v) => '<p>' + esc(v) + '</p>').join('');
  }
  function inventory() {
    const ids = Object.keys(db.libs[original.group].menu).flatMap((k) =>
      Object.keys(db.libs[original.group].menu[k].bill),
    );
    const entries = [...new Set(ids)].sort();
    el('inventory').innerHTML = entries
      .map(
        (k) =>
          '<label title="' +
          esc(db.partName[k]) +
          '">' +
          esc(k) +
          '<input aria-label="Quantity ' +
          esc(k) +
          '" type="number" data-stock="' +
          esc(k) +
          '" value="' +
          stock[k] +
          '" min="0" max="' +
          db.stock[k] +
          '"></label>',
      )
      .join('');
    for (const input of all('[data-stock]')) {
      input.onchange = () => {
        const name = input.dataset.stock;
        const value = Math.min(db.stock[name], Math.max(0, Math.floor(Number(input.value) || 0)));
        stock[name] = value;
        input.value = value;
        update();
      };
    }
  }
  function risk(lib, mode) {
    const info = db.stops[result.chosen] || null;
    const readings = result.motion
      ? [-1, 0, 1].map((delta) => {
          const rec = delta
            ? RepairPolicy.advise(
                lib,
                record.setup.first,
                record.x.map((x) => x + delta),
                record.drawing,
                mode,
                stock,
              )
            : result;
          const target = db.programs[rec.chosen];
          return {
            shift: delta * 5,
            chosen: rec.chosen,
            action: rec.action,
            answer: target ? target.chassis + ' · ' + sec(target.time) : 'Stop',
          };
        })
      : [];
    const shifted = readings.some((v) => v.chosen !== result.chosen);
    result.audit = { reference: info, readings, shifted, hardware_enabled: false };
    show('risk', !!candidate || shifted);
    show('sensitivity', readings.length > 0);
    show('holds', !!info?.cases?.length);
    if (info?.cases?.length) {
      el('setting').innerHTML = options(
        info.cases.map((v, i) => [i, v.label + ' · ' + (v.held ? 'held' : 'lost support')]),
      );
      el('setting').value = String(
        Math.max(
          0,
          info.cases.findIndex((v) => !v.held),
        ),
      );
      el('setting').onchange = () => margin(info.cases[+el('setting').value]);
      el('setting').onchange();
    }
    const title =
      info?.status === 'hold'
        ? 'Do not run · ' + info.held + '/5 holds'
        : info?.status === 'reference_only'
          ? 'Reference check · 5/5 holds'
          : candidate
            ? 'Stop unverified'
            : 'Recheck calibration';
    el('risk').dataset.status = info?.status === 'hold' || shifted ? 'warn' : 'info';
    text('riskTitle', title);
    text(
      'riskText',
      info?.status === 'hold'
        ? shifted
          ? 'Full Ramp 1. A 5 mm shift changes the choice. Recheck the ruler.'
          : 'Full Ramp 1. Inspect the stop before any trial.'
        : info?.status === 'reference_only'
          ? 'Only stock Ramp 1 was checked for a five-second hold.'
          : shifted
            ? 'A 5 mm shift changes the choice. Recheck the ruler before spending parts.'
            : 'Crossing credit alone cannot establish a controlled stop.',
    );
    el('riskJump').onclick = () => {
      const panel = el(info?.cases.length ? 'holds' : 'sensitivity');
      panel.open = true;
      panel.scrollIntoView({ block: 'start' });
    };
    text('riskJump', info?.cases.length ? 'See stop margins ↘' : 'See ruler check ↘');
    text('stable', shifted ? 'Recheck the ruler' : 'Stable within ±5 mm');
    text(
      'shiftNote',
      shifted
        ? 'The same film can lead to another choice if the origin moves by one 5 mm step. Recheck GO and the zero mark before spending parts.'
        : 'Perturbing the origin by one 5 mm step kept the same choice. This does not test scale error or tyre slip.',
    );
    el('readings').innerHTML = readings
      .map(
        (v) => '<tr><td>' + (v.shift > 0 ? '+' : '') + v.shift + ' mm</td><td>' + esc(v.answer) + '</td></tr>',
      )
      .join('');
  }
  function margin(v) {
    const a = v.clearance_mm;
    const lo = Math.min(-30, Math.min(...a) - 10),
      hi = Math.max(110, Math.max(...a) + 10);
    const X = (i) => 43 + (500 * i) / 50,
      Y = (m) => 132 - (117 * (m - lo)) / (hi - lo);
    const line = (x, y, z, w, color, more = '') =>
      '<line x1="' + x + '" y1="' + y + '" x2="' + z + '" y2="' + w + '" stroke="' + color + '" ' + more + '/>';
    const label = (x, y, t, anchor = 'middle') =>
      '<text x="' +
      x +
      '" y="' +
      y +
      '" fill="#35564e" font-size="12" font-family="Mono" text-anchor="' +
      anchor +
      '">' +
      t +
      '</text>';
    if (a.length) {
      let content =
        '<rect x="43" y="15" width="500" height="' +
        (Y(0) - 15) +
        '" fill="#e8f3e7"/><rect x="43" y="' +
        Y(0) +
        '" width="500" height="' +
        (132 - Y(0)) +
        '" fill="#fbeadf"/>';
      for (let k = 0; k <= 5; k++)
        content += line(X(10 * k), 15, X(10 * k), 132, '#d2dad1') + label(X(10 * k), 149, k + 's');
      for (const m of [100, 0, -100, -200]) if (m >= lo && m <= hi) content += label(36, Y(m) + 3, m, 'end');
      content +=
        line(43, Y(0), 543, Y(0), '#945b39') +
        '<polyline stroke-linejoin="round" fill="none" stroke="#0c504a" stroke-width="3" points="' +
        a.map((m, i) => X(i) + ',' + Y(m)).join(' ') +
        '"/>';
      const brake = 10 * (v.brake_s - v.goal_s);
      if (brake >= 0 && brake <= 50)
        content +=
          line(X(brake), 12, X(brake), 132, '#195549', 'stroke-width="2" stroke-dasharray="4 3"') +
          label(X(brake), 10, 'brake');
      if (v.first_loss_s !== null)
        content +=
          '<circle fill="#b6471e" r="5" cx="' + X((v.first_loss_s - v.goal_s) * 10) + '" cy="' + Y(0) + '"/>';
      el('margins').innerHTML = content;
    } else el('margins').replaceChildren();
    text(
      'resultLine',
      (v.held ? 'Held for five seconds. ' : 'Hold failed. ') +
        (v.first_loss_s !== null ? 'Support violation at ' + v.first_loss_s.toFixed(3) + ' s. ' : '') +
        (v.brake_s !== null ? 'Brake fired at ' + v.brake_s.toFixed(3) + ' s from GO.' : ''),
    );
  }
  function update() {
    const lib = db.libs[original.group],
      mode = el('strategy').value;
    result = RepairPolicy.advise(lib, record.setup.first, record.x, record.drawing, mode, stock);
    candidate = db.programs[result.chosen] || null;
    if (candidate && !candidate.approved) throw Error('An unqualified target was blocked.');
    next = candidate ? db.frames[candidate.chassis] : old;
    exchange = candidate ? FieldKit.explain(old, next) : null;
    // The stop audit is downstream of the frozen, anonymous one-clip proposal.
    risk(lib, mode);
    const rejected = result.audit.reference?.status === 'hold';
    const action = { stop: 'Hold', rebuild: 'Dry rebuild', patch: 'Dry motor patch' }[result.action];
    el('answer').dataset.result = rejected ? 'stop' : result.action;
    text('status', rejected ? 'Failed stop check' : action);
    text('frameTag', result.motion?.frame != null ? '200 mm · F' + result.motion.frame : 'First attempt');
    text(
      'title',
      rejected
        ? result.action === 'patch'
          ? 'Reject this timer'
          : 'Hold this rebuild'
        : headline().replace(/(\d+) ms/, '$1\u00a0ms'),
    );
    const compareGap = result.before && result.larger && original.chassis.endsWith('-small');
    show('clearance', compareGap);
    if (compareGap) {
      const A = lib.model[original.chassis],
        B = lib.model[original.chassis.replace('-small', '-large')];
      drawSection(el('oldSection'), record.drawing, A, result.before);
      drawSection(el('largeSection'), record.drawing, B, result.larger);
      text('oldDiameter', mm(2 * A.radius));
      text('largeDiameter', mm(2 * B.radius));
      text(
        'partNote',
        'Look near ' +
          result.before.part +
          ' at course X = ' +
          mm(result.before.station) +
          '. ' +
          (result.locked
            ? 'The marker slowed here while power was still on.'
            : 'The powered motion showed no matching plateau here.') +
          (original.group === 'wheel'
            ? ' No larger-wheel program on this frame passed all three reference checks. Do not order the exchange.'
            : ''),
      );
      el('contactTime').onclick = () => {
        const closest = record.x.reduce(
          (keep, x, i) =>
            Math.abs(x * 5 - result.before.center) < Math.abs(record.x[keep] * 5 - result.before.center)
              ? i
              : keep,
          0,
        );
        stopAt(closest);
        el('videoWrap').scrollIntoView({ block: 'start' });
      };
    }
    show('watchBrake', id < 2 && mode === 'auto' && !!candidate);
    text(
      'reason',
      rejected
        ? 'The proposal passed the crossing test but failed to stay on the landing in ' +
            (5 - result.audit.reference.held) +
            ' of 5 simulations. Leave the robot unchanged.'
        : result.why,
    );
    const m = result.motion;
    el('timeline').innerHTML = candidate
      ? '<div class="timing"><div><span class="eyebrow">Brake now</span><span class="number">' +
        sec(original.time) +
        '</span></div><b>→</b><div class="newTime"><span class="eyebrow">' +
        (rejected ? 'Rejected' : 'Proposed') +
        '</span><span class="number">' +
        sec(candidate.time) +
        '</span></div></div>'
      : '';
    el('metrics').innerHTML = m
      ? [
          ['Peak', mm(m.peak)],
          ['Rollback', mm(m.back)],
          ['Pieces kept', candidate ? exchange.kept + ' / ' + exchange.count : 'All'],
        ]
          .map(([l, v]) => '<div><span>' + l + '</span><strong>' + v + '</strong></div>')
          .join('')
      : '';
    show('metrics', !!m);
    el('equation').innerHTML = candidate
      ? '<b>All motors</b> · ' +
        esc(FieldKit.lines(candidate)) +
        '<br>Start gap ' +
        mm(candidate.gap) +
        (candidate.gap === original.gap ? ' · unchanged' : ' · from ' + mm(original.gap))
      : 'Keep the power disconnected. No replacement or motor program is issued.';
    el('download').innerHTML =
      (rejected ? 'Save dry comparison' : candidate ? 'Save repair files' : 'Save the diagnosis') +
      ' <span aria-hidden="true">↓</span>';
    text('toSteps', rejected ? 'Inspect proposal ↘' : candidate ? 'View the steps ↘' : 'Inspect the frame ↘');
    text(
      'dry',
      candidate
        ? 'Reference crossing only · Dry files · No physical test'
        : 'Diagnostic only. No physical test.',
    );
    text(
      'workTitle',
      rejected
        ? 'Rejected proposal · dry comparison'
        : candidate
          ? result.action === 'patch'
            ? 'Keep the original frame'
            : 'Make the exchange'
          : 'Check the original frame',
    );
    text(
      'stockHint',
      Object.keys(stock).some((k) => stock[k] !== db.stock[k]) ? 'Modified counts' : 'Reference stock',
    );
    originalView = false;
    step = 0;
    activeView = 'changes';
    show('orig', !!candidate && next !== old);
    explain();
    drawFrame();
    plot();
  }
  function drawFrame() {
    const f = originalView ? old : next,
      program = originalView ? original : candidate || original;
    const labels = f.parts.map((p) => p.name);
    selected(el('orig'), originalView);
    text('orig', originalView ? 'Show revision' : 'Show original');
    text('modelLabel', f.span + ' mm · ' + f.mass + ' g');
    if (rendered !== f) {
      const canvas = document.createElement('canvas');
      canvas.id = 'model';
      canvas.tabIndex = 0;
      canvas.setAttribute('aria-label', 'Select a part. Drag or use arrow keys to rotate.');
      el('stage').replaceChildren(canvas);
      const used = Object.fromEntries(
        [...new Set(f.parts.map((p) => p.id))].map((id) => [id, db.hardware[id]]),
      );
      renderer = assemblyCanvas(canvas, used, f.parts, (p) => {
        if (!p) return;
        text('picked', p.name + ' · ' + p.id + ' · ' + p.xyz.map((v) => +v.toFixed(2)).join(', ') + ' mm');
        if (activeView !== 'steps') renderer.set(null, [p.name]);
      });
      rendered = f;
    }
    text('picked', 'Drag to rotate. Select a piece to inspect.');
    show('sweepRow', false);
    all('[data-view]').forEach((b) => selected(b, b.dataset.view === activeView));
    const task = el('task');
    if (activeView === 'changes') {
      renderer.set(
        null,
        exchange
          ? f.parts
              .filter((p) => (originalView ? exchange.back : exchange.pick).some(([k]) => p.id === k))
              .map((p) => p.name)
          : [],
      );
      if (!exchange) {
        task.innerHTML =
          '<h3>Keep this robot</h3><p>' +
          esc(result.why) +
          '</p><p>Inspect the frame, hubs and drive sockets with power disconnected. Review the original part positions in Assembly.</p>';
        return;
      }
      task.innerHTML =
        '<h3>Keep ' +
        exchange.kept +
        ' of ' +
        exchange.count +
        ' pieces</h3>' +
        '<p><strong>Pick</strong> · ' +
        esc(FieldKit.units(exchange.pick)) +
        '<br><strong>Return</strong> · ' +
        esc(FieldKit.units(exchange.back)) +
        '</p>' +
        '<ol>' +
        exchange.steps.map((t) => '<li>' + esc(t) + '</li>').join('') +
        '</ol><p class="note">The Assembly tab shows each insertion. Verify real access, leads and fit independently.</p>';
    } else if (activeView === 'steps') {
      step = Math.min(f.steps.length - 1, step);
      const entry = f.steps[step];
      task.innerHTML =
        '<label class="eyebrow" for="assembly">Assembly sequence</label><select id="assembly">' +
        options(f.steps.map((v, i) => [i, i + 1 + ' / ' + f.steps.length + ' · ' + v.title])) +
        '</select><p>' +
        esc(entry.action) +
        '</p><p><b>Check</b> · ' +
        esc(entry.check) +
        '</p>' +
        '<label class="eyebrow" for="piece">Part placement</label><select id="piece">' +
        options(entry.parts.map((k) => [k, k + ' · ' + f.parts.find((v) => v.name === k).id])) +
        '</select><p id="pose" class="note"></p><p class="note">' +
        esc(f.access) +
        '</p>';
      el('assembly').value = step;
      el('assembly').onchange = (e) => {
        step = +e.target.value;
        drawFrame();
      };
      el('piece').onchange = () => {
        const n = el('piece').value,
          index = labels.indexOf(n),
          p = f.parts[index],
          move = f.insertions.find((x) => x.part === n);
        const placed = new Set();
        for (const item of f.insertions) {
          placed.add(item.part);
          if (item.part === n) break;
        }
        renderer.set(placed, [n], null, { ...move, amount: 0.25 });
        el('slide').value = 75;
        show('sweepRow', true);
        text(
          'pose',
          'From ' +
            move.from +
            ' · X, Y, Z = ' +
            p.xyz.map((v) => +v.toFixed(2)).join(', ') +
            ' mm · yaw ' +
            p.yaw +
            '° · spin ' +
            p.spin +
            '°',
        );
      };
      el('piece').onchange();
    } else {
      renderer.set(
        null,
        f.parts.filter((p) => p.kind === 'motor').map((p) => p.name),
      );
      task.innerHTML =
        '<h3>' +
        (originalView || !candidate ? 'Original timeline' : 'Revised timeline') +
        '</h3><p><code>' +
        esc(originalView || !candidate ? record.setup.first : result.chosen) +
        '</code></p><p>From GO · ' +
        esc(FieldKit.lines(program)) +
        '</p><table><thead><tr><th>Time</th><th>Channel</th><th>A</th><th>B</th></tr></thead><tbody>' +
        program.schedule.ir
          .map(
            (e) =>
              '<tr><td>' + sec(e.t) + '</td><td>' + e.ch + '</td><td>' + e.A + '</td><td>' + e.B + '</td></tr>',
          )
          .join('') +
        '</tbody></table><p class="note">Gap ' +
        mm(program.gap) +
        ' from the leading edge. Signs follow motor orientation. Dry inspection only.</p>' +
        '<p class="note">Design SHA-256<br><code>' +
        program.sha256 +
        '</code></p>';
    }
  }
  function tabs() {
    el('cases').replaceChildren();
    cases.forEach((r, i) => {
      const b = document.createElement('button');
      b.textContent = r.imported ? 'Local clip' : shortName(r.name);
      b.title = r.name;
      b.dataset.case = i;
      selected(b, i === id);
      b.onclick = () => load(i);
      el('cases').append(b);
    });
  }
  function load(index) {
    pause();
    id = index;
    record = cases[id];
    original = db.programs[record.setup.first];
    old = db.frames[original.chassis];
    const section = ['wheel', 'compact', 'field'].includes(original.group);
    if (section || el('strategy').disabled) el('strategy').value = 'auto';
    el('strategy').disabled = section;
    el('strategy').options[0].textContent = section ? 'Clearance and timing' : 'Timing first';
    tabs();
    inventory();
    show('compareLabel', id < 2);
    if (id < 2) text('compareName', 'Overlay ' + shortName(cases[1 - id].name));
    clip.dataset.sim = record.imported ? 'no' : 'yes';
    text('sim', record.imported ? 'LOCAL · UNVERIFIED' : 'SIMULATION');
    text('robot', old.span + ' mm · ' + record.setup.drawing.surface);
    frame = Math.min(
      record.x.length - 1,
      Math.max(
        0,
        record.x.findIndex((v) => v >= 40),
      ),
    );
    if (id >= 2) frame = record.x.indexOf(Math.max(...record.x));
    clip.onloadedmetadata = () => captureFrame(frame);
    clip.src = record.imported ? record.url : 'data:video/mp4;base64,' + record.video;
    clip.onerror = () => {
      feedback('Video playback unavailable. The graph uses the decoded first track.');
      el('play').disabled = true;
    };
    el('play').disabled = false;
    scrub.max = record.x.length - 1;
    update();
    captureFrame(frame, false);
  }
  function stopAt(i) {
    pause();
    captureFrame(i);
  }
  el('play').onclick = play;
  clip.onclick = play;
  scrub.oninput = () => stopAt(+scrub.value);
  el('stepNext').onclick = () => stopAt(frame + 1);
  el('stepBack').onclick = () => stopAt(frame - 1);
  el('cross').onclick = () =>
    stopAt(
      Math.max(
        0,
        record.x.findIndex((x) => x >= 40),
      ),
    );
  el('end').onclick = () => stopAt(record.x.length - 1);
  el('peak').onclick = () => stopAt(record.x.indexOf(Math.max(...record.x)));
  el('compare').onchange = plot;
  el('strategy').onchange = update;
  el('plot').onclick = (e) => {
    const box = el('plot').getBoundingClientRect();
    stopAt(((((e.clientX - box.left) * 610) / box.width - 46) * 48) / 545);
  };
  el('resetStock').onclick = () => {
    Object.assign(stock, db.stock);
    inventory();
    update();
  };
  el('orig').onclick = () => {
    originalView = !originalView;
    step = 0;
    drawFrame();
  };
  all('[data-view]').forEach(
    (b) =>
      (b.onclick = () => {
        activeView = b.dataset.view;
        drawFrame();
      }),
  );
  el('slide').oninput = (e) => renderer.slide(1 - Number(e.target.value) / 100);
  function packet() {
    return FieldKit.files(db, record, result, stock);
  }
  el('download').onclick = () => {
    const files = packet();
    FieldKit.download(
      FieldKit.zip(files),
      result.chosen ? 'RoboBuilder-' + result.chosen + '.zip' : 'RoboBuilder-hold.zip',
    );
    text('dry', 'The local ZIP opens with CHANGE.md. Dry review only.');
  };
  const dialog = el('importer'),
    preview = el('preview');
  const surfaces = {
    ridge: ['ramp'],
    new: ['terrace', 'hollow', 'ribs'],
    wheel: ['bench', 'sill', 'crown'],
    compact: ['seam', 'bridge', 'trough', 'custom'],
    field: ['custom', 'seam', 'bridge', 'trough'],
  };
  const bounds = {
    bench: [36, 84],
    sill: [9, 20],
    crown: [32, 70],
    seam: [7, 18],
    bridge: [40, 100],
    trough: [25, 80],
  };
  const forms = {
    ramp: () => [
      [0, 4.16],
      [406.151, 233.6],
    ],
    hollow: () => [
      [0, 0],
      [130, -55],
      [235, -55],
      [460, 0],
    ],
    terrace: () => [
      [0, 0],
      [170, 78],
      [240, 78],
      [420, 170],
    ],
    ribs: () => [
      [0, 0],
      [440, 0],
    ],
    bench: (h) => [
      [0, 0],
      [225, h],
      [300, h],
      [465, h + 25],
    ],
    sill: () => [
      [0, 0],
      [470, 0],
    ],
    crown: (h) => [
      [0, 0],
      [180, h],
      [360, 0],
      [445, 0],
    ],
    bridge: (h) => [
      [0, 0],
      [105, h],
      [220, h],
      [360, 0],
      [435, 0],
    ],
    trough: (h) => [
      [0, 0],
      [115, -h],
      [215, -h],
      [405, 22],
      [455, 22],
    ],
    seam: () => [
      [0, 0],
      [455, 0],
    ],
  };
  function parsePoints(raw) {
    return raw
      .split(/\r?\n/)
      .map((s) => s.trim())
      .filter(Boolean)
      .map((s) => {
        if (!/^-?\d+(\.\d+)?\s*,\s*-?\d+(\.\d+)?$/.test(s))
          throw Error('Enter one pair of numbers per row, separated by a comma.');
        return s.split(',').map(Number);
      });
  }
  function drawing() {
    const surface = el('surface').value,
      landing_mm = Number(el('length').value),
      h = Number(el('dimension').value);
    if (!(landing_mm >= 240 && landing_mm <= 352)) throw Error('Use a landing length from 240 to 352 mm.');
    const spec = { surface, landing_mm };
    if (surface === 'custom') {
      const points = parsePoints(el('section').value),
        bumps = parsePoints(el('ribs').value);
      if (
        points.length < 2 ||
        points.length > 40 ||
        points[0][0] !== 0 ||
        points[0][1] !== 0 ||
        points.at(-1)[0] < 150 ||
        points.at(-1)[0] > 750
      )
        throw Error('Use 2–40 points from 0,0. End at X = 150 to 750 mm.');
      for (let i = 1; i < points.length; i++) {
        const [x, z] = points[i],
          [a, b] = points[i - 1];
        if (x - a < 1 || z > 240 || z < -100 || Math.abs(z - b) > 1.2 * (x - a))
          throw Error('Check the order, height or slope of segment ' + i + '.');
      }
      if (bumps.length > 20 || !bumps.every(([x, r]) => x > 0 && x < points.at(-1)[0] && r > 0 && r <= 25))
        throw Error('Specify up to 20 ribs within the course, radius 0–25 mm.');
      return { ...spec, points, bumps };
    }
    if (bounds[surface]) {
      const [a, b] = bounds[surface];
      if (!(h >= a && h <= b)) throw Error('Use a dimension from ' + a + ' to ' + b + ' mm.');
      spec.dimension = h;
    }
    return spec;
  }
  function expand(spec) {
    if (spec.surface === 'custom') return spec;
    const h = spec.dimension;
    const ridges = {
      ribs: [
        [95, 7],
        [230, 11],
        [345, 8],
      ],
      sill: [
        [185, h],
        [365, 5],
      ],
      seam: [
        [120, h * 0.4],
        [250, h],
        [375, h * 0.6],
      ],
    };
    return { ...spec, points: forms[spec.surface](h), bumps: ridges[spec.surface] || [] };
  }
  function calibrate() {
    return {
      go_s: Number(el('go').value),
      direction: el('sign').value,
      origin_fraction: Number(el('origin').value) / 100,
      pixels_per_m: Number(el('ppm').value),
    };
  }
  function drawRuler() {
    const c = calibrate(),
      mark =
        c.origin_fraction +
        ((c.direction === 'right' ? 1 : -1) * c.pixels_per_m * Number(el('span').value)) / 320000;
    el('ruler').style.setProperty('--o', 100 * c.origin_fraction + '%');
    el('ruler').style.setProperty('--m', 100 * mark + '%');
  }
  let marking = 0,
    origin = null,
    sourceURL = null,
    session = 0,
    busy = false;
  function resetCalibration() {
    el('origin').value = 18.75;
    el('span').value = 200;
    el('ppm').value = 200;
    el('sign').value = 'right';
    marking = 0;
    el('points').textContent = 'Mark two positions';
    preview.style.cursor = 'default';
    drawRuler();
  }
  el('calReset').onclick = resetCalibration;
  ['origin', 'span', 'ppm', 'sign'].forEach((k) => (el(k).oninput = drawRuler));
  el('points').onclick = () => {
    if (!sourceURL) {
      text('progress', 'Choose a video first.');
      return;
    }
    marking = 1;
    preview.style.cursor = 'crosshair';
    text('points', 'Click the origin');
  };
  preview.onclick = (e) => {
    if (!marking) return;
    const b = preview.getBoundingClientRect(),
      u = (e.clientX - b.left) / b.width;
    if (marking === 1) {
      origin = u;
      el('origin').value = (u * 100).toFixed(5);
      text('points', 'Click the second mark');
      marking = 2;
    } else {
      const length = Number(el('span').value);
      if (length < 50 || length > 1500) {
        text('progress', 'Set the known distance first.');
        return;
      }
      el('ppm').value = ((Math.abs(u - origin) * 320000) / length).toFixed(5);
      el('sign').value = u > origin ? 'right' : 'left';
      marking = 0;
      text('points', 'Mark two positions');
      preview.style.cursor = 'default';
    }
    drawRuler();
  };
  function surface() {
    const s = el('surface').value;
    show('dimensionLabel', !!bounds[s]);
    show('custom', s === 'custom');
    if (bounds[s]) {
      const [min, max] = bounds[s];
      Object.assign(el('dimension'), { min, max, value: (min + max) / 2 });
    }
  }
  el('surface').onchange = surface;
  function originalFile(file) {
    if (!file || busy) return;
    const generation = session;
    const token = ++matchNumber;
    matchWaiting = true;
    el('first').disabled = true;
    text('fileStatus', 'Reading the original file…');
    return file
      .arrayBuffer()
      .then((raw) => {
        if (session !== generation || token !== matchNumber) return;
        const bytes = new Uint8Array(raw),
          encoder = new TextEncoder();
        const key = Object.entries(db.programs).find(([k, p]) => {
          if (k.includes('@')) return false;
          const target = encoder.encode(p.design);
          return bytes.length === target.length && target.every((v, i) => v === bytes[i]);
        })?.[0];
        if (!key) {
          text(
            'fileStatus',
            'No exact match. Use the original design.json. This file cannot authorize a change.',
          );
          return;
        }
        const changed = el('first').value !== key;
        el('first').value = key;
        if (changed) setFirst();
        el('failed').checked = false;
        matchWaiting = false;
        text('fileStatus', 'Matched ' + key + ' · confirm the drawing and calibration');
      })
      .catch(() => {
        text('fileStatus', 'Could not read this design. Select another original file.');
      });
  }
  function clearOriginal() {
    ++matchNumber;
    matchWaiting = false;
    el('match').value = '';
    el('first').disabled = false;
    el('failed').checked = false;
    text('fileStatus', 'Use the robot file to select the exact command timeline.');
  }
  let matchNumber = 0,
    matchWaiting = false;
  el('match').onchange = (e) => originalFile(e.target.files[0]);
  el('unmatch').onclick = clearOriginal;
  function setFirst() {
    const group = db.programs[el('first').value].group;
    el('surface').innerHTML = options(surfaces[group].map((s) => [s, s.charAt(0).toUpperCase() + s.slice(1)]));
    surface();
  }
  el('first').innerHTML = options(
    Object.values(db.libs).flatMap((lib) =>
      Object.entries(lib.menu).map(([k, v]) => [k, k + ' · ' + sec(v.brake)]),
    ),
  );
  el('first').onchange = setFirst;
  function open() {
    pause();
    if (!dialog.open) {
      session++;
      dialog.showModal();
    }
    clearOriginal();
    el('first').value = record.setup.first;
    setFirst();
    el('surface').value = record.setup.drawing.surface;
    surface();
    el('length').value = record.setup.drawing.landing_mm;
    if (record.setup.drawing.dimension) el('dimension').value = record.setup.drawing.dimension;
    if (record.setup.drawing.surface === 'custom') {
      el('section').value = record.drawing.points.map((a) => a.join(',')).join('\n');
      el('ribs').value = record.drawing.bumps.map((a) => a.join(',')).join('\n');
    }
    el('failed').checked = false;
    text('progress', '');
    resetCalibration();
  }
  function receive(file) {
    if (busy || !file) return;
    if (!/\.mp4$/i.test(file.name)) {
      text('progress', 'Choose an MP4 recording.');
      return;
    }
    if (sourceURL) URL.revokeObjectURL(sourceURL);
    sourceURL = URL.createObjectURL(file);
    preview.src = sourceURL;
    text('progress', 'Reading the local recording…');
    preview.onloadedmetadata = () => {
      if (!dialog.open || !sourceURL) return;
      const length = preview.duration;
      el('go').max = Math.max(0, length - 0.75);
      el('go').value = 0;
      text('goTime', '0.000 s');
      text(
        'progress',
        length >= 0.75 && length <= 60
          ? 'Ready. Verify the setup before analyzing.'
          : 'Use 0.75 to 60 seconds of video.',
      );
    };
    preview.onerror = () =>
      text('progress', 'This browser cannot decode the file. Use a local H.264 MP4 or the command line.');
  }
  el('file').onchange = (e) => receive(e.target.files[0]);
  document.addEventListener('dragover', (e) => {
    e.preventDefault();
    if (!el('workspace').hidden) document.body.classList.add('drag');
  });
  document.addEventListener('dragleave', () => document.body.classList.remove('drag'));
  document.addEventListener('drop', (e) => {
    if (el('workspace').hidden) return;
    e.preventDefault();
    document.body.classList.remove('drag');
    if (busy || el('workspace').hidden) return;
    if (!dialog.open) open();
    receive(e.dataTransfer.files[0]);
  });
  el('go').oninput = (e) => {
    const t = Number(e.target.value);
    text('goTime', t.toFixed(3) + ' s');
    if (preview.readyState) preview.currentTime = t;
  };
  function seek(video, t) {
    return new Promise((resolve, reject) => {
      const timeout = setTimeout(() => {
        cleanup();
        reject(Error('The decoder did not supply a frame. Try the command line.'));
      }, 8000);
      function cleanup() {
        clearTimeout(timeout);
        video.removeEventListener('seeked', done);
      }
      function done() {
        cleanup();
        resolve();
      }
      video.addEventListener('seeked', done, { once: true });
      video.currentTime = t;
    });
  }
  async function scan(video, camera, token) {
    const canvas = document.createElement('canvas');
    canvas.width = 320;
    canvas.height = 180;
    const ctx = canvas.getContext('2d', { willReadFrequently: true });
    const points = [];
    const size = Math.min(49, Math.round(video.duration * 8) - Math.round(camera.go_s * 8));
    for (let i = 0; i < size; i++) {
      if (token !== session) throw Error('Cancelled.');
      await seek(video, Math.min(video.duration - 0.0001, camera.go_s + (i + 0.5) / 8));
      ctx.drawImage(video, 0, 0, 320, 180);
      const p = RepairPolicy.readMarker(ctx.getImageData(0, 0, 320, 180).data);
      if (p == null)
        throw Error(
          'No single red marker at ' +
            (i / 8).toFixed(3) +
            ' s after GO. Recover that frame before changing the robot.',
        );
      points.push(p);
      text('progress', 'Reading sample ' + (i + 1) + ' of ' + size + '…');
    }
    const x = RepairPolicy.calibrate(points, camera);
    if (x.length < 10)
      throw Error('At least ten continuous samples from GO and a valid camera scale are required.');
    return x;
  }
  async function read() {
    if (!sourceURL || busy) return;
    let token = ++session;
    try {
      if (matchWaiting)
        throw Error('Confirm a matching design.json or clear the file to select the original manually.');
      if (!el('failed').checked) throw Error('Confirm the failure and starting setup before diagnosing it.');
      if (marking) throw Error('Finish or reset the two-position calibration.');
      if (!Number.isFinite(preview.duration) || preview.duration < 0.75 || preview.duration > 60)
        throw Error('Use a 0.75 to 60 second local MP4.');
      if (Math.abs(preview.videoWidth / preview.videoHeight - 16 / 9) > 0.02)
        throw Error(
          'Use a 16∶9 side view for two-point calibration. Other aspect ratios can use the CLI and a calibrated setup.',
        );
      const setup = { first: el('first').value, drawing: drawing(), camera: calibrate(), failed: true };
      const c = setup.camera;
      if (c.pixels_per_m < 100 || c.pixels_per_m > 400 || c.origin_fraction <= 0 || c.origin_fraction >= 1)
        throw Error('Check the calibration. Use 100–400 pixels per metre in a 320 px wide view.');
      busy = true;
      for (const node of dialog.querySelectorAll('input,select,textarea,button:not(#cancel)'))
        node.disabled = true;
      const x = await scan(preview, c, token);
      if (token !== session) return;
      if (cases.at(-1).imported) URL.revokeObjectURL(cases.pop().url);
      cases.push({
        name: 'Local clip',
        setup,
        x,
        drawing: expand(setup.drawing),
        url: sourceURL,
        imported: true,
      });
      sourceURL = null;
      dialog.close();
      el('strategy').value = 'auto';
      load(cases.length - 1);
    } catch (e) {
      text('progress', e.message);
    } finally {
      busy = false;
      for (const node of dialog.querySelectorAll('input,select,textarea,button:not(#cancel)'))
        node.disabled = false;
      if (el('match').files.length || matchWaiting) el('first').disabled = true;
    }
  }
  el('read').onclick = () => {
    if (!sourceURL) text('progress', 'Choose a local recording.');
    else read();
  };
  el('upload').onclick = open;
  el('cancel').onclick = () => dialog.close();
  dialog.onclose = () => {
    // A close event may have been queued before another local clip was opened.
    if (dialog.open) return;
    session++;
    preview.removeAttribute('src');
    preview.load();
    el('file').value = '';
    if (sourceURL) URL.revokeObjectURL(sourceURL);
    sourceURL = null;
  };
  text('notices', Object.values(db.licenses).join('\n\n'));
  show('workspace', true);
  show('boot', false);
  load(0);
  return {
    packet,
    pause,
    read,
    receive,
    originalFile,
    scan,
    load,
    inspect: () => ({
      chosen: result.chosen,
      action: result.action,
      frame,
      track: record.x.slice(),
      mode: el('strategy').value,
    }),
  };
})();
