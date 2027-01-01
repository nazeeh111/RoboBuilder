'use strict';
// The browser hands only 320 × 180 images, the selected drawing and the clock menu to WheelReader.
const Landing = (() => {
  const { el, assets, seek, eventOnce, clear, checkVideo } = Room;
  const { films, books, reasons, times, preloaded } = assets.passage;
  const q = (id) => el('wheel' + id),
    show = (id, v) => {
      q(id).hidden = !v;
    },
    txt = (id, v) => {
      q(id).textContent = v;
    };
  const decoder = q('Decoder'),
    canvas = q('Picture'),
    ctx = canvas.getContext('2d'),
    source = document.createElement('canvas');
  source.width = 320;
  source.height = 180;
  const pen = source.getContext('2d', { willReadFrequently: true }),
    controls = ['Ax', 'Ay', 'Bx', 'By'];
  const colors = ['#eb823a', '#13af78', '#417fe3'],
    seconds = (ms) => (ms / 1000).toFixed(2) + ' s',
    notice = (msg) => txt('Notice', msg);
  const bytes = (x) => Uint8Array.from(atob(x), (c) => c.charCodeAt(0));
  const blobOf = (k) => new Blob([bytes(films[k].video)], { type: 'video/mp4' });
  const utf = new TextEncoder();
  async function sha(b) {
    if (!globalThis.crypto?.subtle)
      throw Error(
        'This browser cannot check file identity. Use a secure local file context or the command line.',
      );
    return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', b)), (v) =>
      v.toString(16).padStart(2, '0'),
    ).join('');
  }
  let index = 0,
    run = 0,
    stamp = 0,
    sync = 0,
    mode = null,
    frame = null,
    tracks = {},
    sources = {},
    result = null,
    prepared = null,
    editing = null,
    placing = null,
    loading = false;
  const active = () => sources[editing];
  const ready = () => !!active()?.images && !loading;
  function invalidate() {
    ++sync;
    stamp++;
    prepared = null;
    result = null;
    q('Packet').disabled = true;
    txt('Packet', 'Save decision ZIP');
    show('Kit', false);
    show('Proof', false);
    q('Second').disabled = true;
    for (const name of ['Timeline', 'Robust', 'Continue', 'Compare', 'Inspect']) show(name, false);
    txt('Label', 'Dry decision');
    txt('Title', 'Check the camera');
    txt(
      'Why',
      'A change to the setup cancels the previous answer. Confirm the recording and position both points to continue.',
    );
    document.querySelector('.wheelSummary').dataset.stop = 'false';
  }
  function unlock() {
    for (const k of [...controls, 'Go', 'Seek', 'Error', 'Place', 'Read', 'Scrub']) q(k).disabled = !ready();
    q('Jump').disabled = !ready() || !tracks[editing];
    q('Error').parentElement.hidden = bounded();
    for (const [name, key] of [
      ['ViewStart', 'first'],
      ['ViewNext', 'retry'],
    ]) {
      q(name).disabled = loading || !sources[key]?.images;
      q(name).setAttribute('aria-pressed', key === editing);
    }
    q('First').disabled = loading || !frame || !q('Confirmed').checked;
    q('Second').disabled = loading || !tracks.first || !['watch', 'wheel'].includes(result?.initial);
  }
  function reset(next, layout = null) {
    ++run;
    ++sync;
    loading = false;
    mode = next;
    frame = layout;
    index = 0;
    editing = null;
    placing = null;
    tracks = {};
    sources = {};
    invalidate();
    for (const v of [decoder, q('Stale'), q('Live')]) clear(v);
    for (const k of ['Design', 'First', 'Second', 'Rise', ...controls]) q(k).value = '';
    q('Confirmed').checked = q('Intact').checked = false;
    q('Calibration').open = next === 'local';
    canvas.classList.remove('placing');
    txt('Found', '');
    txt('Origin', next === 'local' ? 'Local film · unverified' : 'Simulation · no hardware');
    q('Pace').setAttribute('aria-pressed', next === 'pace');
    q('Miss').setAttribute('aria-pressed', next === 'miss');
    for (const k of ['P88', 'P96']) q(k).setAttribute('aria-pressed', next === 'bounded' && frame === k);
    show('Inputs', next === 'local');
    notice('');
    txt(
      'How',
      'A starts the level section. B ends it 352 mm along the direction of travel. Mark the near-wheel plane.',
    );
    txt('Title', next === 'local' ? 'Match the starting file' : 'Reading film…');
    txt(
      'Why',
      next === 'local'
        ? 'Load the exact digital design from the failed run. Keep both videos on this device.'
        : 'Sampling the first four seconds at 8 Hz.',
    );
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    txt('Clock', 'No frame');
    for (const id of ['Approach', 'Votes', 'Light']) txt(id, '–');
    unlock();
  }
  function view(key, jump = true) {
    editing = key;
    placing = null;
    canvas.classList.remove('placing');
    const src = active(),
      a = src.settings;
    for (const [i, name] of controls.entries()) q(name).value = [...a.a, ...a.b][i] ?? '';
    q('Error').value = a.error_px;
    q('Seek').max = Math.max(0, Math.floor(src.duration * 8 + 0.001) - 32);
    q('Go').max = q('Seek').max;
    q('Seek').value = q('Go').value = a.go_frame;
    if (jump) index = tracks[key]?.nominal.frame ?? 0;
    q('Scrub').value = index;
    unlock();
    draw();
  }
  function draw() {
    if (!active()?.images) return;
    const r = tracks[editing],
      src = active(),
      s = src.settings,
      v = r?.trials[0].votes[index];
    txt('Clock', 'F' + String(index).padStart(2, '0') + '  ·  ' + (index / 8).toFixed(3) + ' s');
    txt('Approach', v ? v[0] + '/15' : '–');
    txt('Votes', v ? v[1] + '/15' : '–');
    txt('Light', v ? String(v[2]) : '–');
    pen.putImageData(src.images[index], 0, 0);
    ctx.imageSmoothingEnabled = true;
    ctx.drawImage(source, 0, 0, 960, 540);
    const line = (x, y, X, Y, tone, w = 2) => {
      ctx.beginPath();
      ctx.moveTo(x, y);
      ctx.lineTo(X, Y);
      ctx.lineWidth = w;
      ctx.strokeStyle = tone;
      ctx.stroke();
    };
    const dots = placing ?? [s.a, s.b].filter((p) => p.length === 2);
    if (dots.length === 2) {
      const [a, b] = dots;
      line(a[0] * 3, a[1] * 3, b[0] * 3, b[1] * 3, '#113832', 3);
      try {
        const w = WheelReader.window(s, frame, src.small),
          px = w.x[1],
          py = w.y[2],
          l = px > 160 ? 38 : 650;
        for (const [i, x] of w.x.entries()) {
          line(x * 3 + 1.5, w.y[0] * 3, x * 3 + 1.5, w.y[4] * 3 + 3, '#08251e', 5);
          line(x * 3 + 1.5, w.y[0] * 3, x * 3 + 1.5, w.y[4] * 3 + 3, colors[i], 3);
        }
        // A second, nearest-neighbour view shows the individual votes without changing input pixels.
        if ((px > 160 ? px * 3 > 340 : px * 3 < 620) && py > 17 && py < 162) {
          const sx = Math.min(266, Math.max(0, px - 27)),
            sy = py - 16;
          ctx.fillStyle = '#123530';
          ctx.fillRect(l - 4, 32, 278, 202);
          ctx.imageSmoothingEnabled = false;
          ctx.drawImage(source, sx, sy, 54, 32, l, 36, 270, 160);
          for (const [j, x] of w.x.entries())
            for (const y of w.y)
              if (x > sx && x < sx + 53 && y >= sy && y < sy + 32) {
                ctx.fillStyle = colors[j];
                ctx.fillRect(l + (x - sx - 1) * 5, 36 + (y - sy) * 5, 15, 3);
              }
          ctx.fillStyle = '#fff';
          ctx.font = '18px Mono';
          ctx.fillText('15 samples per strip', l + 11, 221);
        }
      } catch {}
    }
    for (const [j, [x, y]] of dots.entries()) {
      const sign = y < 145 ? 1 : -1,
        xx = Math.max(19, Math.min(941, x * 3)),
        yy = Math.min(520, Math.max(20, y * 3 + 40 * sign));
      line(x * 3, y * 3, xx, yy, '#123530', 3);
      ctx.fillStyle = '#123530';
      ctx.beginPath();
      ctx.arc(xx, yy, 18, 0, 2 * Math.PI);
      ctx.fill();
      ctx.fillStyle = '#fff';
      ctx.font = 'bold 21px Plex';
      ctx.fillText(j ? 'B' : 'A', xx - 7, yy + 7);
    }
  }
  function error(e) {
    notice(e?.message || String(e));
    unlock();
  }
  function clearRetry() {
    delete tracks.retry;
    delete sources.retry;
    q('Second').value = '';
    if (editing === 'retry' && sources.first) view('first');
  }
  function inputChange() {
    ++run;
    loading = false;
    if (editing === 'first') {
      clearRetry();
      q('Intact').checked = false;
      q('Rise').value = '';
    }
    delete tracks[editing];
    invalidate();
    unlock();
  }
  const recheck = (r) => r.recheck.map((g) => g.join(' and ')).join(' or ');
  function why(r) {
    if (!r.sensitive)
      return 'The tested offsets agree. A shadow, tilted landing or wrong GO can still fool the reader.';
    const labels = { start: 'A horizontally', end: 'B horizontally', height: 'the common height' };
    const alt = r.recheck.map((g) => g.map((k) => labels[k]).join(' and ')).join(' or ');
    return (
      'Check ' +
      alt +
      '. ' +
      (r.options_ms.length ? 'Candidate times include ' + r.options_ms.map(seconds).join(' and ') + '. ' : '') +
      'Mark the points again. Keep the true click uncertainty.'
    );
  }
  const bounded = () => !!preloaded[frame];
  function boundedDecision() {
    const e = tracks.retry?.event,
      initial = tracks.first.event,
      c = tracks[editing].event;
    const d = (result = {
      frame,
      initial: 'watch',
      action: !e ? 'watch' : e.advanced ? 'patch' : 'retain',
      ms: e?.ms ?? null,
      physical_pass: null,
      dry_only: true,
    });
    txt('Label', frame + ' · preloaded brake · dry only');
    txt(
      'Title',
      !e ? 'Keep 3.05 s ready' : e.advanced ? 'Advance to ' + seconds(e.ms) : 'Keep the original brake',
    );
    let reason;
    if (!e)
      reason = initial.crossed
        ? 'The first film alone suggests ' +
          seconds(initial.ms) +
          '. A slower restart could stop short. Keep all 31 parts and check the new recording.'
        : 'No confirmed crossing in time. Inspect the mounts and wheel paths. Stop if blocked or damaged. The original program stays installed in the simulation.';
    else
      reason = e.advanced
        ? 'Keep all 31 parts, the 25 mm gap and level 6 on channel 1A. For this simulated restart, replace 3.05 s with ' +
          seconds(e.ms) +
          '. See programs/' +
          e.ms +
          '/ in the kit.'
        : 'The camera could not confirm passage early enough across the whole range. Keep the 3.05 s brake in the simulation. Check the marks, lighting and wheel path. A retained brake can still fail.';
    txt('Why', reason);
    txt('TimeFirst', initial.crossed ? 'F' + initial.frame + ' → ' + seconds(initial.ms) : 'No trigger');
    txt('TimeNext', !e ? 'Waiting' : e.advanced ? 'F' + e.frame + ' → ' + seconds(e.ms) : '3.05 s retained');
    txt('TimeDiff', e?.advanced ? e.ms - 3050 + ' ms · 0 parts' : 'No patch');
    show('Timeline', true);
    show('Robust', true);
    txt('Stable', c.events + ' / ' + c.windows + ' saw passage');
    const n = 27,
      count = Math.floor((n * c.events) / c.windows);
    q('Strip').replaceChildren(
      ...Array.from({ length: n }, (_, i) => {
        const el = document.createElement('i');
        if (i >= count) el.className = 'diff';
        return el;
      }),
    );
    txt(
      'Find',
      editing === 'first'
        ? 'One nominal view to diagnose the start. The retry tests a two-pixel error range for both marks.'
        : 'The reader checked all covered strip placements within ±2 px. ' +
            (c.events ? 'First detection at F' + c.earliest + ' and last at F' + c.latest + '. ' : '') +
            (c.crossed
              ? 'Every placement confirmed the approach in time.'
              : 'Without full agreement the brake cannot move earlier.'),
    );
    show('Continue', !e && mode === 'bounded');
    q('Packet').disabled = false;
    txt('Packet', 'Save reading');
    show('Kit', true);
    txt('Kit', 'Download ' + frame + ' kit');
    show('Proof', true);
    txt(
      'Proof',
      'Unzip the kit and run python3 control.py --dry-run --record reading.json to check this result.',
    );
    unlock();
    if (e && mode === 'bounded') {
      const expected = preloaded[frame].example;
      if (
        e.ms === expected.ms &&
        initial.ms === expected.first &&
        ['first', 'retry'].every((k) =>
          sameCalibration(
            tracks[k].settings,
            films[frame.toLowerCase() + (k === 'first' ? '-start' : '-guard')].settings,
          ),
        )
      ) {
        show('Compare', true);
      }
    }
  }
  function sameCalibration(s, r) {
    return s.go_frame === r.go_frame && [...s.a, ...s.b].every((v, i) => v === [...r.a, ...r.b][i]);
  }
  function reading() {
    if (!bounded() || !result || loading) throw Error('Check the active decision.');
    return PreloadReader.record(frame, preloaded[frame].sha256, tracks);
  }
  async function boundedDemo(name) {
    const k = name.toLowerCase() + '-start';
    reset('bounded', name);
    await load('first', blobOf(k), structuredClone(films[k].settings));
  }
  function showDecision() {
    invalidate();
    unlock();
    notice('');
    if (!tracks.first || !tracks[editing]) return;
    if (bounded()) {
      boundedDecision();
      return;
    }
    const intact = q('Intact').checked,
      rise = intact && q('Rise').value !== '' ? Number(q('Rise').value) : null;
    show('Inspect', tracks.first.status === 'inspect' && editing === 'first');
    txt(
      'ConfirmText',
      mode === 'miss'
        ? 'Assume intact joints and clear wheel paths for this simulation only.'
        : 'I checked both motor mounts and wheel paths with power disconnected.',
    );
    show('RiseLabel', intact);
    const d = (result = WheelReader.decision(frame, tracks, books[frame], rise, intact, reasons));
    const heads = {
      stop: 'Stop and check the view',
      remeasure: 'Recheck the landing marks',
      watch: 'Read the restart before changing parts',
      inspect: 'Inspect both motor mounts',
      height: 'Check the vertical rise',
      wheel: 'Compare four smaller wheels',
      stock: 'Keep the original wheels',
      patch: 'Brake at ' + seconds(d.ms),
      unchanged: 'Keep the 3.05 s timer',
      review: 'Reject this timer',
      radius: 'Stop at the fit check',
    };
    document.querySelector('.wheelSummary').dataset.stop = [
      'stop',
      'review',
      'remeasure',
      'inspect',
      'radius',
      'height',
    ].includes(d.action);
    txt('Label', d.frame + ' · ' + (d.action === 'patch' ? 'Motor patch' : 'Dry decision'));
    txt('Title', heads[d.action]);
    let reason = d.reason;
    if (d.action === 'patch')
      reason =
        'Keep all 31 pieces and the 25 mm gap. Start at level 6 on 1A. Move the 3.05 s brake to ' +
        seconds(d.ms) +
        ' for this restart only. All three stock simulations held.';
    if (d.action === 'wheel')
      reason =
        'Return four 32020c01 wheels and fit four 56145c01 wheels at the same axle positions. Keep 27 pieces. Review WHEELS.md before a dry fit. No timing has been cleared.';
    if (d.action === 'height' && rise !== null)
      reason =
        'The ±3 mm range touches both sides of the 200 mm threshold. Take another reading or stop. Do not spend four wheels on this estimate.';
    if (d.action === 'watch' && d.intact)
      reason =
        'The measured rise is below the exchange threshold. Keep the original wheels. Check the landing in the next recording.';
    txt('Why', reason);
    const stamp = (r) =>
      !r
        ? 'Waiting'
        : r.status === 'remeasure'
          ? 'Recheck'
          : r.ms === null
            ? r.nominal.reason
            : 'F' + r.nominal.frame + ' → ' + seconds(r.ms);
    txt('TimeFirst', stamp(tracks.first));
    txt('TimeNext', stamp(tracks.retry));
    txt(
      'TimeDiff',
      d.action === 'patch'
        ? (d.ms > 3050 ? '+' : '') + (d.ms - 3050) + ' ms · 0 parts'
        : d.small
          ? '4 tyres · dry fit'
          : 'No patch',
    );
    show('Timeline', true);
    show('Robust', true);
    const r = tracks[editing],
      n = r.trials.length;
    txt('Stable', n - r.sensitive + ' / ' + n + ' agree');
    txt('Find', (editing === 'retry' ? 'Restart. ' : 'First run. ') + why(r));
    const choice = (t) =>
      t.invalid
        ? 'outside'
        : (t.event.ms ?? (t.event.reason === 'timeout' && !r.small && frame !== 'B88' ? 'inspect' : 'stop'));
    q('Strip').replaceChildren(
      ...r.trials.map((t) => {
        const node = document.createElement('i');
        if (choice(t) !== choice(r.trials[0])) node.className = 'diff';
        node.title = 'A, B, height · ' + t.offset.join(', ') + ' px · ' + choice(t);
        return node;
      }),
    );
    show('Continue', !tracks.retry && d.action === 'watch' && mode === 'pace');
    q('Packet').disabled = false;
    unlock();
    if (
      tracks.retry &&
      mode === 'pace' &&
      d.action === 'patch' &&
      d.ms === 2750 &&
      tracks.first.ms === 2250 &&
      sameCalibration(tracks.first.settings, films.launch.settings) &&
      sameCalibration(tracks.retry.settings, films.watch.settings)
    )
      show('Compare', true);
  }
  function sample() {
    const src = active();
    if (!src?.images || loading) return;
    const row = bounded()
      ? PreloadReader.check(
          src.images.map((x) => x.data),
          src.settings,
          frame,
          preloaded[frame].times,
          editing === 'first' ? 'first' : 'guard',
        )
      : WheelReader.analyze(
          src.images.map((x) => x.data),
          src.settings,
          frame,
          src.small,
          times[src.small ? 'small' : 'large'],
        );
    tracks[editing] = { ...row, sha256: src.digest };
    view(editing);
    showDecision();
  }
  async function load(key, blob, settings) {
    if (!frame || !blob) throw Error('Match a starting file first.');
    const small = key === 'retry' && result?.initial === 'wheel';
    if (key === 'retry' && !['wheel', 'watch'].includes(result?.initial))
      throw Error('Resolve the first decision before watching a retry.');
    if (key === 'first') {
      clearRetry();
      q('Rise').value = '';
      q('Intact').checked = false;
    }
    editing = key;
    delete tracks[key];
    delete sources[key];
    invalidate();
    const token = ++run;
    loading = true;
    unlock();
    clear(decoder);
    ctx.clearRect(0, 0, 960, 540);
    notice('Checking the recording…');
    try {
      if (blob.size > 256 * 1024 * 1024) throw Error('Use a clip smaller than 256 MiB.');
      const digest = await sha(await blob.arrayBuffer());
      if (token !== run) return;
      if (key === 'retry' && tracks.first.sha256 === digest)
        throw Error('Choose a different recording of the restart.');
      const ready = eventOnce(decoder, 'loadeddata');
      decoder.src = URL.createObjectURL(blob);
      decoder.load();
      await ready;
      if (token !== run) return;
      checkVideo(decoder);
      const duration = decoder.duration;
      if (
        !Number.isInteger(settings.go_frame) ||
        settings.go_frame < 0 ||
        duration + 0.001 < settings.go_frame / 8 + 4
      )
        throw Error('Keep at least four seconds of the run after GO.');
      const images = [];
      for (let i = 0; i < 32; i++) {
        if (token !== run) return;
        if (i % 8 === 0) notice('Reading ' + (i / 8 + 1) + ' of 4 seconds…');
        await seek(decoder, (settings.go_frame + i + 0.5) / 8);
        if (token !== run) return;
        pen.drawImage(decoder, 0, 0, 320, 180);
        images.push(pen.getImageData(0, 0, 320, 180));
      }
      sources[key] = { digest, blob, duration, settings, images, small };
      loading = false;
      view(key);
      if (settings.a.length && settings.b.length) {
        sample();
        if (key === 'retry' && (mode === 'pace' || mode === 'bounded')) await compare();
      } else {
        notice('Check GO. Then click A and B on the level landing.');
        place();
      }
    } catch (e) {
      if (token !== run) return;
      loading = false;
      if (!sources[key] && key === 'retry' && tracks.first) {
        view('first');
        showDecision();
      }
      error(e);
    } finally {
      if (run === token) {
        loading = false;
        unlock();
      }
    }
  }
  function place() {
    if (!ready()) return;
    inputChange();
    index = 0;
    q('Scrub').value = 0;
    placing = [];
    canvas.classList.add('placing');
    controls.forEach((k) => (q(k).value = ''));
    draw();
    txt('How', 'Click A where the slope becomes level, in the plane of the near wheels.');
    notice('Point A · start of the level landing');
  }
  async function read() {
    if (!ready()) return;
    try {
      const ps = controls.map((k) => q(k).valueAsNumber);
      if (!ps.every(Number.isFinite)) throw Error('Give both coordinates for A and B.');
      const src = active(),
        s = { go_frame: q('Go').valueAsNumber, error_px: +q('Error').value, a: ps.slice(0, 2), b: ps.slice(2) };
      if (s.go_frame !== src.settings.go_frame) throw Error('Read the new GO frame before setting the points.');
      inputChange();
      src.settings = s;
      placing = null;
      canvas.classList.remove('placing');
      sample();
      txt(
        'How',
        'A starts the level section. B ends it 352 mm along travel. Check both in the near-wheel plane.',
      );
      if (editing === 'retry' && !q('Compare').hidden) await compare();
    } catch (e) {
      error(e);
    }
  }
  async function go(value) {
    if (!ready()) return;
    const src = active();
    if (!Number.isInteger(value) || value < 0 || value > +q('Seek').max) {
      inputChange();
      error(Error('This GO leaves less than four seconds.'));
      return;
    }
    if (editing === 'retry' && !result && bounded()) result = { initial: 'watch' };
    if (editing === 'retry' && !result) {
      // A new recording must use the same wheel branch as its first observation.
      result = WheelReader.decision(
        frame,
        { first: tracks.first },
        books[frame],
        q('Intact').checked && q('Rise').value !== '' ? +q('Rise').value : null,
        q('Intact').checked,
        reasons,
      );
    }
    await load(editing, src.blob, { ...src.settings, go_frame: value });
  }
  function local() {
    reset('local');
  }
  async function identify(f) {
    local();
    const token = run;
    try {
      if (!f || f.size > 1000000) throw Error('Use the original small JSON file.');
      const hash = await sha(await f.arrayBuffer());
      if (token !== run) return;
      const designs = { ...books, ...preloaded };
      frame = Object.keys(designs).find((k) => designs[k].sha256 === hash);
      if (!frame) throw Error('Unknown design. Choose the exact B88, D112, SF104, P88 or P96 3.05 s file.');
      txt('Found', frame + ' · exact design');
      txt('Title', frame + ' matched');
      txt('Why', 'Confirm the failed start and upload its film.');
      unlock();
    } catch (e) {
      if (token === run) error(e);
    }
  }
  async function imported(key, file) {
    if (!q('Confirmed').checked || !/\.mp4$/i.test(file?.name ?? ''))
      return error(Error('Confirm the failure and choose a local MP4.'));
    await load(key, file, { a: [], b: [], go_frame: 0, error_px: 1 });
  }
  function drop(file) {
    if (/\.json$/i.test(file.name)) return identify(file);
    if (mode !== 'local' || !frame) {
      local();
      notice('Match the exact design before dropping a recording.');
      return;
    }
    return imported(!q('Second').disabled ? 'retry' : 'first', file);
  }
  async function demo(k = 'launch') {
    if (k === 'watch') return load('retry', blobOf(k), structuredClone(films[k].settings));
    reset(k === 'miss' ? 'miss' : 'pace', k === 'miss' ? 'D112' : 'B88');
    await load('first', blobOf(k), structuredClone(films[k].settings));
  }
  async function compare() {
    if (q('Compare').hidden) return;
    const token = ++sync;
    const tag = frame.toLowerCase();
    q('Pair').value = 32;
    const [left, right] = bounded() ? [tag + '-direct', tag + '-guard'] : ['stale', 'watch'];
    txt(
      'CompareTitle',
      bounded() ? 'What if the first film chose the brake?' : 'What if we copied the first time?',
    );
    const detail = {
      P88: [
        'Direct 3.05 s',
        'Lost support at 3.10 s',
        'Advance to 2.75 s',
        'The original 3.05 s timer lost wheel support after crossing. Advancing the brake retained all 31 pieces and held.',
      ],
      P96: [
        'Direct 2.75 s',
        'Stopped short',
        'Retain 3.05 s',
        'The retry slowed down. Keeping 3.05 s held. An unchanged repeat held here too.',
      ],
      B88: [
        'Copy 2.25 s',
        'Stopped short',
        'Read again at 2.75 s',
        'The robot moves slower on the retry. Copying the first estimate stops it short. Here the original 3.05 s timer and direct 2.75 s correction also held.',
      ],
    };
    const [x, y, z, message] = detail[frame];
    txt('LeftTime', x);
    txt('LeftResult', y);
    txt('RightTime', z);
    txt('RightResult', 'Held for 5 s');
    q('Stale').setAttribute('aria-label', x + ' · ' + y);
    q('Live').setAttribute('aria-label', z + ' · held');
    q('Compare').querySelector('p').textContent =
      message + ' Both films use the same restart. The simulator recorded support for five seconds.';
    try {
      await Promise.all(
        [
          ['Stale', left],
          ['Live', right],
        ].map(async ([id, k]) => {
          const v = q(id);
          if (v.readyState >= 2 && v.src) return;
          clear(v);
          const p = eventOnce(v, 'loadeddata');
          v.src = URL.createObjectURL(blobOf(k));
          v.load();
          await p;
        }),
      );
      if (token !== sync) return;
      await pair();
    } catch (e) {
      if (token === sync) error(e);
    }
  }
  async function pair() {
    const token = ++sync,
      position = +q('Pair').value;
    try {
      await Promise.all(['Stale', 'Live'].map((k) => seek(q(k), (position + 0.5) / 8)));
      if (token === sync) txt('PairTime', (position / 8).toFixed(3) + ' s');
    } catch (e) {
      if (token === sync) error(e);
    }
  }
  function report(d) {
    let rows = [
      '# ' + d.frame + ' · landing decision',
      '',
      '**Dry only. No authorized operation or physical result.**',
      '',
      d.reason,
      '',
    ];
    for (const label of ['first', 'retry']) {
      const r = tracks[label];
      if (!r) continue;
      const e = r.nominal;
      rows.push(
        '## ' + (label === 'first' ? 'First' : 'Retry') + ' film',
        '',
        e.reason +
          ' at frame ' +
          e.frame +
          ' · ' +
          (e.frame / 8).toFixed(3) +
          ' s' +
          (e.ms !== null ? ' · ' + seconds(e.ms) + ' candidate' : '') +
          '.',
        r.sensitive + ' of ' + r.trials.length + ' tested placements change the action.',
      );
      if (r.recheck.length) rows.push('Recheck ' + recheck(r) + '.');
      rows.push('');
    }
    if (d.action === 'patch')
      rows.push(
        'Retain all 31 pieces and the 25 mm gap. Set both motors on 1A to level 6 at GO and brake at ' +
          seconds(d.ms) +
          ' in the dry comparison.',
        'Recheck passage on every restart. Do not copy this time to another run.',
        '',
      );
    if (d.small) rows.push('Read WHEELS.md and revised/ASSEMBLY.md before any dry fit.', '');
    if (d.ms !== null)
      rows.push(
        'Proposed simulation brake · ' +
          seconds(d.ms) +
          ' (' +
          (d.ms >= 3050 ? '+' : '') +
          (d.ms - 3050) +
          ' ms compared with 3.05 s).',
        'Stock reference holds · ' + d.stock_holds + '/3.',
        '',
      );
    return rows.join('\n');
  }
  async function packet() {
    if (!result || loading) throw Error('No current decision.');
    if (bounded()) return { 'reading.json': JSON.stringify(reading(), null, 2) + '\n' };
    if (prepared) return prepared;
    const id = stamp,
      d = result,
      book = books[frame],
      json = (v) => JSON.stringify(v, null, 2) + '\n';
    const out = {
      ...book.common,
      'counts.json': json('upstream'),
      'decision.json': json(d),
      'readings.json': json(tracks),
      'CHANGE.md': report(d),
    };
    if (d.small) Object.assign(out, book.change);
    if (d.ms !== null && d.action !== 'unchanged') {
      const prefix = d.action === 'patch' ? '' : 'comparison/';
      for (const [k, v] of Object.entries(book[d.small ? 'small' : 'large'][d.ms].files)) out[prefix + k] = v;
    }
    const files = {};
    for (const [key, v] of Object.entries(out)) files[key] = await sha(utf.encode(v));
    if (id !== stamp) throw Error('The inputs changed. Check the decision again.');
    out['manifest.json'] = json({ dry_only: true, files });
    return (prepared = out);
  }
  q('Packet').onclick = async () => {
    try {
      if (bounded()) return Room.jsonFile('reading.json', reading());
      const files = await packet();
      FieldKit.download(FieldKit.zip(files), 'Landing-' + frame + '-' + result.action + '.zip');
    } catch (e) {
      error(e);
    }
  };
  q('Mine').onclick = local;
  q('Pace').onclick = () => demo();
  q('Miss').onclick = () => demo('miss');
  q('Continue').onclick = () => {
    if (mode !== 'bounded') return demo('watch');
    const k = frame.toLowerCase() + '-guard';
    return load('retry', blobOf(k), structuredClone(films[k].settings));
  };
  for (const name of ['P88', 'P96']) q(name).onclick = () => boundedDemo(name);
  q('Kit').onclick = () => {
    if (result && bounded())
      FieldKit.download(new Blob([bytes(preloaded[frame].zip)], { type: 'application/zip' }), frame + '.zip');
  };
  q('Design').onchange = (e) => identify(e.target.files[0]);
  q('Confirmed').onchange = () => {
    if (!q('Confirmed').checked) {
      const layout = frame;
      reset('local', layout);
      if (frame) txt('Found', frame + ' · exact design');
    }
    unlock();
  };
  for (const [name, key] of [
    ['First', 'first'],
    ['Second', 'retry'],
  ])
    q(name).onchange = (e) => imported(key, e.target.files[0]);
  q('ViewStart').onclick = () => {
    view('first');
    showDecision();
  };
  q('ViewNext').onclick = () => {
    view('retry');
    showDecision();
  };
  q('Place').onclick = place;
  q('Read').onclick = read;
  q('Error').onchange = read;
  q('Go').oninput = () => {
    if (ready()) inputChange();
  };
  q('Go').onchange = () => go(q('Go').valueAsNumber);
  q('Seek').oninput = () => {
    if (ready()) {
      q('Go').value = q('Seek').value;
      inputChange();
    }
  };
  q('Seek').onchange = () => go(+q('Seek').value);
  for (const k of controls)
    q(k).oninput = () => {
      if (ready()) inputChange();
    };
  for (const id of ['Intact', 'Rise'])
    q(id).oninput = () => {
      if (id === 'Intact') q('Rise').value = '';
      clearRetry();
      try {
        showDecision();
      } catch (e) {
        error(e);
      }
    };
  q('Pair').oninput = pair;
  q('Scrub').oninput = () => {
    index = +q('Scrub').value;
    draw();
  };
  q('Jump').onclick = () => view(editing);
  canvas.onclick = (e) => {
    if (!placing || !ready()) return;
    const b = canvas.getBoundingClientRect();
    const point = [((e.clientX - b.left) * 320) / b.width, ((e.clientY - b.top) * 180) / b.height].map(
      (n) => +n.toFixed(3),
    );
    const i = placing.length * 2;
    q(controls[i]).value = point[0];
    q(controls[i + 1]).value = point[1];
    placing.push(point);
    draw();
    if (placing.length < 2) {
      txt('How', 'Now click B at the far end of the 352 mm landing.');
      notice('Point B · end of the level landing');
    } else read();
  };
  function cancel() {
    if (loading) {
      ++run;
      loading = false;
      clear(decoder);
      if (tracks.first) {
        view('first');
        showDecision();
      } else {
        mode = null;
        invalidate();
      }
    }
    ++sync;
  }
  return {
    open: () => {
      if (mode === null) return demo();
    },
    cancel,
    drop,
    demo,
    identify,
    imported,
    read,
    packet,
    inspect: () => result,
    trace: () => tracks,
    reading,
    boundedDemo,
  };
})();
