'use strict';
const Lab = (() => {
  const el = (name) => document.getElementById(name);
  const d = JSON.parse(el('brakedata').textContent);
  const names = {
    deck02: 'Deck 02 · retry',
    deck07: 'Deck 07 · retry',
    nominal: 'Stock Ramp 1',
    faster: 'Higher drive',
    timeout: 'Deadline',
  };
  const times = (x) => x.toFixed(3) + ' s';
  let sampleIndex = 0,
    stepper,
    trigger = null,
    timer = null,
    inputs = [],
    prefix = [];
  const colors = ['#195e4d', '#d67a43'];
  function cancel() {
    clearInterval(timer);
    timer = null;
    el('observe').textContent = trigger ? 'Replay' : 'Play';
  }
  function refresh() {
    const x = prefix.at(-1) * 5;
    const number = prefix.length - 1;
    el('labTime').textContent = times(number / 8);
    el('labX').textContent = x + ' mm';
    el('labF').textContent = 'Frame ' + number;
    el('labStatus').textContent = trigger
      ? trigger.reason === 'timeout'
        ? 'Deadline · no crossing'
        : trigger.brake_ms
          ? 'Marker crossed'
          : 'Invalid marker'
      : 'Waiting for 470 mm';
    el('labStop').textContent = trigger?.brake_ms ? (trigger.brake_ms / 1000).toFixed(2) + ' s' : '—';
    el('labStop').className = trigger?.reason === 'timeout' ? 'timeout' : '';
    el('labNext').disabled = el('labEnd').disabled = !!trigger;
    el('progressLab').value = number;
    const X = (f) => 55 + (565 * f) / 32,
      Y = (v) => 206 - (v + 150) * 0.235;
    const line = (x, y, a, b, color, dash = '') =>
      '<line x1="' +
      x +
      '" x2="' +
      a +
      '" y1="' +
      y +
      '" y2="' +
      b +
      '" stroke="' +
      color +
      '" stroke-dasharray="' +
      dash +
      '"/>';
    const label = (x, y, t, a = 'middle') =>
      '<text font-family="Mono" x="' +
      x +
      '" y="' +
      y +
      '" font-size="13" text-anchor="' +
      a +
      '" fill="#3d6259">' +
      t +
      '</text>';
    let svg = '';
    for (let j = 0; j < 5; j++)
      svg += label(X(j * 8), 226, j + ' s') + line(X(j * 8), 15, X(j * 8), 208, '#d4e1dc');
    for (let h = 0; h <= 600; h += 200)
      svg += line(X(0), Y(h), X(32), Y(h), '#d4e1dc') + label(42, Y(h) + 4, h, 'end');
    svg +=
      line(X(0), Y(470), X(32), Y(470), '#b35320', '5 4') + label(66, Y(470) - 7, '470 mm trigger', 'start');
    svg +=
      '<polyline fill="none" stroke-width="4" stroke-linecap="round" stroke-linejoin="round" stroke="' +
      colors[0] +
      '" points="' +
      prefix.map((v, i) => X(i) + ',' + Y(5 * v)).join(' ') +
      '"/>';
    if (trigger?.brake_ms)
      svg +=
        line(X(number), Y(x), X(trigger.brake_ms / 125), Y(x), '#ae5123', '2 2') +
        line(X(trigger.brake_ms / 125), 12, X(trigger.brake_ms / 125), 205, colors[1], '3 4') +
        label(Math.min(620, X(trigger.brake_ms / 125)), 11, 'brake', 'end');
    svg +=
      '<circle cx="' +
      X(number) +
      '" cy="' +
      Y(x) +
      '" r="7" fill="' +
      (trigger ? colors[1] : colors[0]) +
      '" stroke="white" stroke-width="2"/>';
    el('curveLab').innerHTML = svg;
  }
  function advance(redraw = true) {
    if (trigger || sampleIndex >= inputs.length) return;
    const v = inputs[sampleIndex++];
    prefix.push(v);
    trigger = stepper(v);
    if (trigger) cancel();
    if (redraw) refresh();
  }
  function select(k) {
    cancel();
    el('exampleBrake').value = k;
    inputs = d.clips[k];
    stepper = makeBrake();
    prefix = [];
    trigger = null;
    sampleIndex = 0;
    advance();
  }
  function reach(n) {
    if (n < prefix.length - 1) select(el('exampleBrake').value);
    while (prefix.length <= n && !trigger && sampleIndex < inputs.length) advance(false);
    refresh();
  }
  function play() {
    pausePair();
    if (timer) {
      cancel();
      return;
    }
    if (trigger) select(el('exampleBrake').value);
    el('observe').textContent = 'Pause';
    timer = setInterval(() => {
      advance();
      if (sampleIndex === inputs.length) cancel();
    }, 125);
  }
  el('exampleBrake').innerHTML = Object.entries(names)
    .map(([k, v]) => '<option value="' + k + '">' + v + '</option>')
    .join('');
  el('exampleBrake').onchange = (e) => select(e.target.value);
  el('labNext').onclick = () => advance();
  el('observe').onclick = play;
  el('progressLab').oninput = (e) => {
    cancel();
    reach(+e.target.value);
  };
  el('labEnd').onclick = () => reach(31);
  el('kitSave').onclick = () => {
    const bytes = Uint8Array.from(atob(d.zip), (ch) => ch.charCodeAt(0));
    FieldKit.download(new Blob([bytes], { type: 'application/zip' }), 'CameraBrake.zip');
  };
  function launch() {
    const source = el('cases').querySelector('button[aria-pressed="true"]')?.dataset.case;
    select(source === '1' ? 'deck07' : 'deck02');
    el('lab').open = true;
    el('lab').scrollIntoView({ block: 'start' });
    if (!matchMedia('(prefers-reduced-motion: reduce)').matches) play();
  }
  el('watchBrake').onclick = launch;
  el('lab').ontoggle = () => {
    if (!el('lab').open) cancel();
  };
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) cancel();
  });
  el('labScores').innerHTML = d.counts
    .map(
      ([label, n, a, b]) =>
        '<tr><th>' + label + '</th><td>' + a + ' / ' + n + '</td><td>' + b + ' / ' + n + '</td></tr>',
    )
    .join('');
  const paired = [el('timerFilm'), el('nominalFilm')];
  let pair = null;
  function pausePair() {
    clearInterval(pair);
    pair = null;
    el('pairPlay').textContent = 'Play both';
  }
  function clock(value) {
    const sample = Math.min(79, Math.max(0, Math.round(value)));
    el('pairTime').value = sample;
    el('pairedTime').textContent = times(sample / 8);
    for (const film of paired) if (film.readyState >= 1) film.currentTime = sample / 8 + 0.02;
    el('timerState').textContent = sample >= 28 ? 'Lost support' : sample >= 22 ? 'Crossed' : 'Approach';
    el('liveState').textContent =
      sample >= 63
        ? 'Held 5 s'
        : sample >= 25
          ? 'Brake fired'
          : sample >= 23
            ? 'Brake scheduled'
            : sample >= 22
              ? 'Crossed'
              : 'Approach';
  }
  paired.forEach((v, i) => {
    v.onloadedmetadata = () => {
      v.currentTime = Number(el('pairTime').value) / 8 + 0.02;
    };
    v.src = 'data:video/mp4;base64,' + d.video[i ? 'nominal' : 'timer'];
    v.onerror = () => {
      el('pairPlay').disabled = true;
      el('pairedTime').textContent = 'MP4 unavailable';
    };
  });
  el('pairTime').oninput = (e) => {
    pausePair();
    clock(e.target.value);
  };
  for (const b of document.querySelectorAll('[data-instant]')) {
    b.onclick = () => {
      pausePair();
      clock(+b.dataset.instant);
    };
  }
  el('pairPlay').onclick = () => {
    if (pair) {
      pausePair();
      return;
    }
    cancel();
    const start = +el('pairTime').value;
    let i = start >= 79 || start === 30 ? 0 : start;
    clock(i);
    el('pairPlay').textContent = 'Pause';
    pair = setInterval(() => {
      if (paired.some((v) => v.seeking)) return;
      clock(++i);
      if (i >= 79) pausePair();
    }, 125);
  };
  clock(30);
  el('lab').addEventListener('toggle', () => {
    if (!el('lab').open) pausePair();
  });
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) pausePair();
  });
  select('deck02');
  return {
    select,
    reach,
    pause: () => {
      cancel();
      pausePair();
    },
    event: () => trigger,
  };
})();
