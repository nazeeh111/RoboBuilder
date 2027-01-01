// The input and forecasts are always available. Only the reveal reads a judge's motion.
(() => {
  'use strict';
  const $ = (id) => document.getElementById(id);
  const put = (id, text) => {
    $(id).textContent = text;
  };
  const press = (id, on) => $(id).setAttribute('aria-pressed', String(on));
  const ink = '#203435',
    green = '#006f57',
    orange = '#bd491a';
  const deg = (q) => q.toFixed(1) + '°';
  const money = (x) => Number(x.toFixed(2)).toString();
  const rad = Math.PI / 180;
  const end = (a) => a[a.length - 1];
  const mean = (x) => x.reduce((a, b) => a + b, 0) / x.length;
  const limits = (curves) => curves[0].map((_, i) => curves.map((c) => c[i]).sort((a, b) => a - b));
  const median = (a) => (a[Math.floor((a.length - 1) / 2)] + a[Math.floor(a.length / 2)]) / 2;
  const names = { box: 'Box2D', mj: 'MuJoCo' };
  let task = 'challenge',
    index = 1,
    revealed = false,
    judge = 'box',
    hypothesis = -1;
  let d,
    trial,
    old,
    forecast,
    trajectory,
    step = 0,
    selected,
    bounds;
  let playing = false,
    speed = 0.5,
    start = 0,
    animation;
  const xy = (angle, r) => [Math.sin(angle * rad) * r, Math.cos(angle * rad) * r];
  const arc = (r, a, b) => `M ${xy(a, r)} A ${r} ${r} 0 0 0 ${xy(b, r)}`;
  const repeat = (n, fn) => Array.from({ length: n }, (_, i) => fn(i)).join('');
  const move = (id, x, y) => $(id).setAttribute('transform', `translate(${x} ${y})`);
  const rotate = (id, q) => $(id).setAttribute('transform', `rotate(${-q})`);
  const cap = (x, y, size) => `<g transform="translate(${x} ${y}) scale(${size / 5})">
<circle r="5.5" fill="#f7faf9" stroke="#536765" stroke-width=".8"/>
<circle r="4.2" fill="#c1cecb" stroke="#71827f" stroke-width=".6"/>
<path d="M-2.4 0L-1.2 -2.08H1.2L2.4 0L1.2 2.08H-1.2Z" fill="${ink}"/></g>`;
  const pin = (x, y) =>
    `<circle cx="${x}" cy="${y}" r="6.8" fill="#f6fffb" stroke="${green}" stroke-width="1.2"/>${cap(x, y, 4.7)}`;

  // The side view uses millimetres about the shaft. The SVG y axis points down.
  function board() {
    const svg = $('drawing'),
      w = svg.clientWidth,
      h = svg.clientHeight;
    const narrow = w < 545;
    const z = Math.min((h - 8) / 350, w / (narrow ? 366 : 486));
    const vx = -(w / z) / 2 + (narrow ? 45 : 32),
      vy = -(h / z) / 2 + 32;
    svg.setAttribute('viewBox', [vx, vy, w / z, h / z].join(' '));
    const { arm_mm: length, load_radius_mm: r, load_g: mass } = d.task.link;
    const target = end(d.goal),
      { onset_deg: onset } = d.task.workpiece;
    const [x0, y0] = xy(target, 190);
    const [xo, yo] = xy(mean(onset), 195);
    const left = Math.max(vx + 16 / z, -298);
    const font = 12.5 / z;
    const label = (x, y, txt, color = ink, anchor = 'start') =>
      `<text x="${x}" y="${y}" text-anchor="${anchor}" style="fill:${color};font-size:${font}px">${txt}</text>`;
    const spring = trial.program.eyes.at(-1);
    const chartArea = `<pattern id="minor" patternUnits="userSpaceOnUse" width="10" height="10"><path d="M0 10V0H10" fill="none" stroke="#d9e5e0" stroke-width=".65"/></pattern>
 <pattern id="major" patternUnits="userSpaceOnUse" width="50" height="50"><rect width="50" height="50" fill="url(#minor)"/><path d="M0 50V0H50" fill="none" stroke="#bfcfc9" stroke-width=".9"/></pattern>
 <pattern id="steel" patternUnits="userSpaceOnUse" width="4" height="4" patternTransform="rotate(30)"><rect width="4" height="4" fill="#e2eae7"/><path d="M0 0V4" stroke="#9db1ab" stroke-width="1.1"/></pattern>
 <pattern id="unknown" patternUnits="userSpaceOnUse" width="5" height="5" patternTransform="rotate(45)"><path d="M0 0V5" stroke="#78918a" stroke-width="2"/></pattern>`;
    svg.innerHTML = `<defs>${chartArea}</defs>
 <rect x="${vx}" y="${vy}" width="${w / z}" height="${h / z}" fill="url(#major)"/>
 <g fill="none" stroke="#a9bbb5" stroke-width=".7">
 <rect x="-120" y="-120" width="240" height="240" rx="7" fill="#dae5df" fill-opacity=".38"/>
 <path d="M-120 0H120 M0 -120V120" stroke="#70918b" stroke-dasharray="12 2 2 2"/>
 <rect x="-116" y="-116" width="232" height="232" rx="5"/></g>
 ${[-110, 110].flatMap((x) => [-110, 110].map((y) => cap(x, y, 4))).join('')}
 <g fill="none" stroke="#516964" stroke-width=".7"><path d="${arc(192, 0, 90)}"/>
 ${repeat(46, (i) => `<path d="M${xy(i * 2, i % 5 === 0 ? 184 : 188)} L${xy(i * 2, 192)}"/>`)}
 <path d="M0 0 L${xy(target, 193)}" stroke="${ink}" stroke-dasharray="4 3"/>
 <path d="M0 0 L0 192" stroke-dasharray="4 3"/>
 <path d="${arc(175, onset[0], onset[1])} L${xy(onset[1], 145)} A145 145 0 0 1 ${xy(onset[0], 145)}Z" fill="url(#unknown)" stroke="#829b95"/>
 </g>
 ${label(x0 + 4, y0 + 3, target + '°', ink)}
 ${label(-8, 196, '0°', ink, 'end')}
 ${!narrow ? `<path class="note" d="M${xy(mean(onset), 171)} L${xo + 13} ${yo + 8} H${xo + 25}"/>${label(xo + 30, yo + 12, 'Contact zone')}` : ''}
 <g id="gate" fill="#b4c5c2" stroke="${ink}" stroke-width="1.2">
 <rect x="-4" y="15" width="8" height="${0.79 * length - 15}" rx="3"/>
 <circle cy="${0.79 * length}" r="9" fill="url(#steel)"/>${cap(0, 0.79 * length, 4)}</g>
 <g id="ghost" stroke="${orange}" fill="#f9e6da" stroke-width="1.5">
 <rect x="-9" y="8" width="18" height="${length}" rx="8" stroke-dasharray="5 2"/>
 <path d="M0 14V${length - 12}" stroke-dasharray="9 2 1 2" stroke-width=".7"/>
 <circle cy="${r}" r="15"/><circle cy="${r}" r="9" fill="none" stroke-width=".9"/>
 <circle cy="${r}" r="3" fill="${orange}"/></g>
 <g>
 <circle r="36" fill="url(#steel)" stroke="${ink}" stroke-width="1.1"/>
 <circle r="32" fill="#eef3f1" stroke="#758882" stroke-width=".7"/>
 ${repeat(8, (i) => cap(...xy(22.5 + 45 * i, 27), 3.1))}
 <circle r="20" fill="#95a9a3" stroke="${ink}"/></g>
 <g id="arm">
 <path d="M-14 0 L-10 ${length} Q0 ${length + 19} 10 ${length} L14 0Z" fill="#afc4bf" stroke="${ink}" stroke-width="1.2"/>
 <path d="M-12 3L-8 ${length}H7L10 3Z" fill="#eef5f2" stroke="#748986" stroke-width=".6"/>
 <path d="M0 22V${length - 14}" stroke="#98b2ab" stroke-width=".7" stroke-dasharray="8 2 2 2"/>
 ${repeat(8, (i) => `<circle cx="0" cy="${28 + i * 12}" r="1.7" stroke="#607773" fill="#a9c1bc" stroke-width=".65"/>`)}
 <path d="M0 25L0 ${length - 22}" stroke="${green}" stroke-width="2" transform="translate(-6 0)"/>
 <circle r="15" fill="${ink}"/>
 <circle r="12" fill="#e3efeb" stroke="#6e8580"/>
 ${cap(0, 0, 8)}
 <rect x="-15" y="${r - 17}" width="30" height="34" rx="4" fill="${green}" stroke="${ink}" stroke-width="1"/>
 <rect x="-12" y="${r - 13}" width="24" height="26" rx="2" fill="#d3eee4" stroke="${ink}" stroke-width=".8"/>
 ${cap(0, r, 5)}
 ${repeat(3, (i) => `<path d="M-11 ${r - 12 + 2 * i}H11" stroke="${green}" stroke-width=".4"/>`)}
 </g>
 <g>${trial.program.eyes
   .map(
     (e, i) => `<path id="coil${i}" stroke-linejoin="round" fill="none" stroke="${green}" stroke-width="1.75"/>
 ${pin(e.x, -e.y)}<g id="pickup${i}">${pin(0, 0)}</g>`,
   )
   .join('')}</g>
 <g class="note"><path d="M${spring.x - 7} ${-spring.y}H-80L-96 -73H${narrow ? -124 : left}"/>
 <path d="M-36 0H-54L-75 42H${narrow ? -124 : left}"/></g>
 ${label(narrow ? -124 : left, -79, spring.code + ' anchor', green)}
 ${label(narrow ? -124 : left, 37, 'Servo')}
 ${!narrow ? label(left, -56, `(${spring.x}, ${spring.y}) mm`) : ''}
 ${!narrow ? label(left, 136, `${mass} g payload`) : ''}
 <g transform="translate(${left} 175)"><path d="M0 -4V0H50V-4M25 -3V0" fill="none" stroke="${ink}" stroke-width="1.2"/>${label(0, -10, '50 mm')}</g>
 ${label(183, -108, 'Front view', ink, 'end')}
 ${!narrow ? label(183, -90, 'Dimensions in mm', ink, 'end') : ''}`;
    $('gate').style.display = revealed && trial.load > 0 ? '' : 'none';
  }

  function spring(e, i, q) {
    const [u, v] = xy(q, e.radius);
    move('pickup' + i, u, v);
    const dx = u - e.x,
      dy = v + e.y,
      span = Math.hypot(dx, dy);
    const hook = 10;
    const turns = e.code === 'E40' ? 16 : 24;
    const transform = `translate(${e.x} ${-e.y}) rotate(${Math.atan2(dy, dx) / rad})`;
    const path = $('coil' + i);
    path.setAttribute('transform', transform);
    const mid = Math.max(0, span - 2 * hook);
    const wave = repeat(
      turns * 2,
      (j) => ` L${hook + ((j + 0.5) * mid) / (2 * turns)} ${j % 2 ? 3.45 : -3.45}`,
    );
    path.setAttribute('d', `M6 0 H${hook}${wave} L${span - hook} 0 H${span - 6}`);
  }

  let px, py;
  function graph() {
    const svg = $('plot');
    const w = svg.clientWidth,
      h = svg.clientHeight;
    const right = w - 25,
      left = 49,
      floor = h - 25;
    px = (j) => left + ((right - left) * j) / (old.length - 1);
    py = (q) => floor - 5 - ((floor - 17) * q) / 90;
    const point = (q, j) => [px(j).toFixed(2), py(q).toFixed(2)].join(',');
    const curve = (a, c, width = 2, dash = '') =>
      `<polyline points="${a.map(point).join(' ')}" fill="none" stroke="${c}" stroke-width="${width}" stroke-dasharray="${dash}"/>`;
    const endHold = d.task.motion_s_deg.at(-2)[0];
    const shade = px(endHold / trial.program.step_s);
    const times = w < 440 ? [0, 0.5, 1, 1.5] : [0, 0.25, 0.5, 0.75, 1, 1.25, 1.5, 1.75];
    const lower = bounds.map((a) => a[0]).map(point);
    const upper = bounds.map(end).map(point).reverse();
    svg.setAttribute('viewBox', [0, 0, w, h].join(' '));
    svg.innerHTML = `<rect x="${shade}" y="${py(90)}" width="${right - shade}" height="${floor - py(90)}" fill="#f0f4f3"/>
 ${[0, 30, 60, 90].map((q) => `<path d="M${left} ${py(q)}H${right}" stroke="#d6dfdc"/><text x="${left - 8}" y="${py(q) + 4}" text-anchor="end">${q}°</text>`).join('')}
 ${times.map((t) => `<text x="${px(t / trial.program.step_s)}" y="${h - 6}" text-anchor="middle">${t}s</text>`).join('')}
 <text x="${(shade + right) / 2}" y="${py(16)}" text-anchor="middle">Hold</text>
 <polygon points="${lower.concat(upper).join(' ')}" fill="#a9d1be"/>
 ${hypothesis >= 0 ? curve(d.prior[selected], ink, 1.8, '2 3') : ''}
 ${curve(old, orange)}
 ${curve(d.goal, ink, 1.6, '5 4')}
 ${revealed ? curve(forecast, green, 1.4, '3 3') : ''}
 ${curve(trajectory, green, 2.3)}
 <g id="cursor"><path d="M0 6V${floor}" stroke="#657975"/>
 <circle id="originalTrack" r="3.8" fill="${orange}" stroke="white"/>
 <circle id="proposedTrack" r="4" fill="${green}" stroke="white"/></g>`;
  }
  function frame(i) {
    step = Math.max(0, Math.min(old.length - 1, Math.round(i)));
    const t = step * trial.program.step_s;
    $('time').value = String(step);
    $('time').setAttribute('aria-valuetext', t.toFixed(2) + ' seconds');
    put('stamp', t.toFixed(2) + ' s');
    put('oldValue', deg(old[step]));
    put('newValue', deg(trajectory[step]));
    put('goalValue', deg(d.goal[step]));
    rotate('ghost', old[step]);
    rotate('arm', trajectory[step]);
    if (revealed) rotate('gate', (trial.onset ?? 53) + 0.139 / rad + trial[judge].push[step]);
    trial.program.eyes.forEach((e, j) => spring(e, j, trajectory[step]));
    move('cursor', px(step), 0);
    move('originalTrack', 0, py(old[step]));
    move('proposedTrack', 0, py(trajectory[step]));
  }
  function compare() {
    hypothesis = Number($('model').value);
    selected = trial.active[hypothesis];
    forecast = hypothesis < 0 ? bounds.map(median) : trial.pred[hypothesis];
    old = revealed ? trial[judge].old : d.observed;
    trajectory = revealed ? trial[judge].angle : forecast;
    const dwell = Math.round(d.task.motion_s_deg.at(-2)[0] / trial.program.step_s);
    const error = (curve) => Math.max(...curve.slice(dwell).map((q, i) => Math.abs(d.goal[dwell + i] - q)));
    const span = trial.pred.map(error);
    const info =
      hypothesis < 0
        ? `Peak hold error across ${trial.active.length} forecasts spans ${Math.min(...span).toFixed(2)}° to ${Math.max(...span).toFixed(2)}°. ${revealed ? 'Dotted green shows the median forecast.' : 'Green shows the median forecast.'}`
        : `Model ${selected + 1} · ${d.laws[selected]}. First-run mean error ${mean(d.observed.map((q, i) => Math.abs(q - d.prior[selected][i]))).toFixed(2)}°. Predicted peak hold error ${error(forecast).toFixed(2)}°. ${revealed ? 'Dotted green shows its forecast.' : 'The dotted trace fits the failed run.'}`;
    put('modelInfo', info);
    put('source', revealed ? names[judge] : 'Prediction');
    graph();
    frame(step);
  }
  // Two workpieces beyond the stall can produce the same reading at one angle.
  // Draw the compatible static laws, independently of either dynamic solver.
  function crossing() {
    const { angle_deg: angle, Nm: reading } = trial.reading;
    const endAngle = end(d.goal);
    const candidates = d.trials.slice(0, 2).map((t) => t.onset);
    const torque = (a, q) => (reading * Math.max(0, q - a)) / (angle - a);
    const cap = Math.max(...candidates.map((a) => torque(a, endAngle)));
    const x = (q) =>
      12 + (206 * (q - d.task.workpiece.onset_deg[0])) / (endAngle - d.task.workpiece.onset_deg[0]);
    const y = (v) => 80 - (v * 64) / cap;
    const dotX = x(angle),
      dotY = y(reading);
    $('torques').innerHTML = `
      <path d="M12 80H218 M${dotX} 8V80" fill="none" stroke="#b7c6c4"/>
      <path d="M12 ${dotY} H${dotX}" stroke-dasharray="3 3" stroke="#698682"/>
      <text x="12" y="${dotY - 6}">${reading.toFixed(3)} N·m</text>
      ${candidates
        .map((a, i) => {
          const active = trial.onset === a;
          return `<path d="M${x(a)} 80L218 ${y(torque(a, endAngle))}" stroke="${active ? ink : '#7a918d'}"
          stroke-width="${active ? 2.6 : 1.7}" stroke-dasharray="${active ? '' : '4 3'}"/>
          <text class="${active ? 'current' : ''}" x="226" y="${y(torque(a, endAngle)) + 4}">${i ? 'Late' : 'Early'}</text>`;
        })
        .join('')}
      <circle cx="${dotX}" cy="${dotY}" r="4.6" stroke="white" stroke-width="1.4" fill="${ink}"/>
      ${[...candidates, angle, endAngle].map((q) => `<text x="${x(q)}" text-anchor="middle" y="98">${q}°</text>`).join('')}`;
  }
  function result() {
    $('grade').hidden = !revealed;
    $('method').hidden = revealed;
    $('reveal').setAttribute('aria-expanded', String(revealed));
    put('reveal', revealed ? 'Return to prediction' : 'Reveal simulation results');
    const challenge = task === 'challenge';
    $('lesson').hidden = $('alternate').hidden = !challenge || !revealed;
    put(
      'method',
      challenge
        ? `Reveal the ${names[judge]} and ${names[judge === 'box' ? 'mj' : 'box']} tests, then switch the design at the same contact angle.`
        : 'Box2D and MuJoCo test the same proposal independently of the planner.',
    );
    if (!revealed) {
      put('lesson', '');
      put('alternate', '');
      put('load', '');
      put('verdict', '');
      put('metrics', '');
      put('fine', '');
      return;
    }
    press('box', judge === 'box');
    press('mj', judge === 'mj');
    const g = trial[judge].after;
    put('load', trial.load.toFixed(2) + ' N·m');
    if (challenge) {
      const early = index % 2 === 0;
      const first = index < 2;
      const reason = early
        ? 'The earlier contact builds resistance more gradually.'
        : 'Later contact needs a stiffer workpiece to produce the same reading.';
      const explanation = first
        ? g.passed
          ? 'The original repair clears this case.'
          : 'The first search overlooked this load. Its proposed repair misses a limit.'
        : g.passed
          ? 'The revised geometry and control clear this case.'
          : 'The revised proposal misses a limit.';
      put('lesson', reason + ' ' + explanation);
      put('alternate', `Try ${first ? 'two springs' : 'one spring'} at ${trial.onset}° →`);
    }
    $('verdict').className = g.passed ? 'good' : 'bad';
    put('verdict', names[judge] + (g.passed ? ' passed' : ' failed'));
    const goal = d.task.goal;
    const rows = [
      ['Mean error', 'mean_deg', goal.mean_deg],
      ['Peak error', 'peak_deg', goal.peak_deg],
      ['Hold error', 'hold_deg', goal.hold_deg],
      ['Hold speed', 'speed_deg_s', goal.hold_speed_deg_s],
    ];
    $('metrics').innerHTML = rows
      .map(([label, k, limit]) => {
        const unit = k === 'speed_deg_s' ? '°/s' : '°';
        return `<tr><td>${label}</td><td>${limit}${unit}</td>${['box', 'mj']
          .map((id) => {
            const y = trial[id].after[k];
            return `<td class="${y > limit ? 'bad' : ''}">${y.toFixed(2)}${unit}</td>`;
          })
          .join('')}</tr>`;
      })
      .join('');
    const ok = ['box', 'mj'].every((id) => trial[id].after.passed === trial[id].fine.passed);
    put(
      'fine',
      `Both engines used 1 ms steps. At 0.5 ms, ${ok ? 'both verdicts held.' : 'a verdict changed.'} Hold limits apply throughout the final dwell.`,
    );
  }

  function guide() {
    const { task: t, ask: q } = d;
    const { program: p, reading } = trial;
    const challenge = task === 'challenge';
    $('readings').hidden = challenge;
    $('intersection').hidden = !challenge;
    $('inspectCase').hidden = !(task === 'press' && index === 2);
    put('scenario', challenge ? 'Springs and contact' : 'Hidden load');
    put('change', challenge ? (index < 2 ? 'Press C · original' : 'Press C · second pass') : 'Proposed change');
    if (challenge) {
      put('question', 'Press C revisited. Can two workpieces agree at 65° and behave differently at 81°?');
      put('bound', trial.onset + '° contact');
      put(
        'same',
        `Same stall. Both loads read ${reading.Nm.toFixed(6)} N·m at ${reading.angle_deg}°. Solid shows the selected resistance.`,
      );
      crossing();
      put('strategy', index < 2 ? 'Test the original design' : 'Test the two-spring design');
      put(
        'why',
        index < 2
          ? 'A reviewer moved contact from 53° to 59° while holding the gauge reading fixed. Reveal this test, then try two springs.'
          : 'The second search checks more combinations of drive strength and resistance. Compare both contact angles.',
      );
    } else {
      const all = q.options;
      put(
        'question',
        `A ${t.link.load_g} g payload stalls near ${Math.round(end(d.observed))}°. Can the arm reach ${end(d.goal)}° and hold?`,
      );
      put('bound', `0–${t.workpiece.max_Nm.toFixed(2)} N·m`);
      put(
        'same',
        `First pass · All four loads give the same failed run. Contact can start at ${t.workpiece.onset_deg[0]}°, beyond the stall.`,
      );
      put('strategy', q.requested ? `Measure at ${q.read_deg}°` : 'One design for all four');
      put(
        'why',
        q.requested
          ? `A simulated gauge reads ${reading.Nm.toFixed(3)} ± ${q.precision_Nm.toFixed(3)} N·m. This leaves ${trial.active.length} of ${d.prior.length} models. The planner chose ${p.eyes.length === 1 ? 'one spring' : 'two springs'}.`
          : `The raised spring and revised motor program pass all ${trial.active.length} model checks. No gauge reading would reduce expected cost.`,
      );
      $('choices').innerHTML = all
        .map(
          (a) =>
            `<tr class="${q.requested && a.angle_deg === q.read_deg ? 'good' : ''}"><td>${a.angle_deg}°</td><td>${a.cost.toFixed(2)}</td><td>${a.expected_cost.toFixed(2)}</td><td>${a.net_saving.toFixed(2)}</td></tr>`,
        )
        .join('');
      put(
        'priceInfo',
        `¹ Expected cost in task units, including the gauge and any parts or penalty for stopping. Without a reading, the estimate is ${q.unmeasured_cost.toFixed(2)}.`,
      );
    }
    put('partsCost', `${money(trial.cost)} / ${money(t.fixture.budget)} units`);
    $('layout').innerHTML = p.eyes
      .map(
        (e) => `<div class="part">
 <svg viewBox="0 0 40 50" aria-hidden="true" fill="none" stroke="${green}" stroke-width="1.65" stroke-linejoin="round">
 <g transform="rotate(24 20 25)"><circle cx="20" cy="5" r="3"/><path d="M20 8V11 ${repeat(16, (i) => `L${i % 2 ? 26 : 14} ${12 + i * 1.7}`)} L20 39V42"/><circle cx="20" cy="45" r="3"/></g></svg>
 <div><strong>${e.code} spring${e.raised ? ' · raised' : ''}</strong>
 <p>Anchor (${e.x}, ${e.y}) mm<br>Arm pickup ${e.radius} mm from shaft</p></div></div>`,
      )
      .join('');
    $('motor').innerHTML = `<table><thead><tr><th>Gain</th><th>Initial</th><th>Revised</th></tr></thead><tbody>
 <tr><td>Position</td><td>${t.servo.initial_gains[0].toFixed(2)}</td><td>${p.kp.toFixed(2)}</td></tr>
 <tr><td>Damping</td><td>${t.servo.initial_gains[1].toFixed(3)}</td><td>${p.kd.toFixed(3)}</td></tr>
 <tr><td>Trim per second</td><td>0</td><td>${p.trim_per_s?.toFixed(2) ?? '0'}</td></tr></tbody></table>
 <p>The revised setpoints use shaft feedback at ${1 / p.step_s} Hz. Replay only.</p>`;
  }
  function load() {
    pause();
    d = DATA[task];
    trial = d.trials[index];
    press('lift', task === 'lift');
    press('press', task === 'press');
    press('challenge', task === 'challenge');
    d.trials.forEach((test, i) => {
      const id = 'trial' + i;
      press(id, i === index);
      put(id, task === 'challenge' ? `${test.program.eyes.length} · ${i % 2 ? 'Late' : 'Early'}` : 'ABCD'[i]);
      $(id).setAttribute(
        'aria-label',
        task === 'challenge'
          ? `${test.program.eyes.length} ${i < 2 ? 'spring' : 'springs'}, ${test.onset} degrees contact`
          : 'Hidden load ' + 'ABCD'[i],
      );
    });
    $('model').innerHTML =
      '<option value="-1">All forecasts</option>' +
      trial.active.map((id, j) => `<option value="${j}">${id + 1} · ${d.laws[id]}</option>`).join('');
    bounds = limits(trial.pred);
    $('time').max = d.goal.length - 1;
    step = d.goal.length - 1;
    guide();
    result();
    board();
    compare();
  }
  function symbol() {
    const label = playing ? 'Pause motion' : 'Play motion';
    $('play').setAttribute('aria-label', label);
    $('play').title = label;
    $('glyph').setAttribute('d', playing ? 'M3 2H7V16H3ZM11 2H15V16H11Z' : 'M4 2L16 9L4 16Z');
  }
  function pause() {
    playing = false;
    cancelAnimationFrame(animation);
    symbol();
  }
  function tick(now) {
    if (!playing) return;
    const i = ((now - start) * speed) / (1000 * trial.program.step_s);
    frame(i);
    if (i >= trajectory.length - 1) pause();
    else animation = requestAnimationFrame(tick);
  }
  function play() {
    if (playing) return pause();
    if (step === trajectory.length - 1) frame(0);
    start = performance.now() - (step * trial.program.step_s * 1000) / speed;
    playing = true;
    symbol();
    animation = requestAnimationFrame(tick);
  }
  $('play').onclick = play;
  $('speed').onclick = () => {
    speed = speed === 0.5 ? 1 : speed === 1 ? 0.25 : 0.5;
    put('speed', speed + '×');
    if (playing) start = performance.now() - (step * trial.program.step_s * 1000) / speed;
  };
  put('speed', speed + '×');
  $('time').oninput = () => {
    pause();
    frame(Number($('time').value));
  };
  function seek(e) {
    pause();
    const rect = $('plot').getBoundingClientRect();
    frame((e.clientX - rect.left - px(0)) / (px(1) - px(0)));
  }
  $('plot').onpointerdown = (e) => {
    $('plot').setPointerCapture(e.pointerId);
    seek(e);
  };
  $('plot').onpointermove = (e) => {
    if ($('plot').hasPointerCapture(e.pointerId)) seek(e);
  };
  $('inspectCase').onclick = () => {
    $('challenge').click();
    $('trial1').focus();
  };
  $('alternate').onclick = () => {
    index = (index + 2) % 4;
    revealed = false;
    load();
    $('reveal').focus();
  };
  ['lift', 'press', 'challenge'].forEach(
    (name) =>
      ($(name).onclick = () => {
        task = name;
        index = name === 'challenge' ? 1 : 3;
        revealed = false;
        judge = 'box';
        load();
      }),
  );
  [0, 1, 2, 3].forEach(
    (i) =>
      ($('trial' + i).onclick = () => {
        index = i;
        revealed = false;
        load();
      }),
  );
  ['box', 'mj'].forEach(
    (name) =>
      ($(name).onclick = () => {
        judge = name;
        result();
        compare();
      }),
  );
  $('reveal').onclick = () => {
    pause();
    revealed = !revealed;
    result();
    board();
    compare();
  };
  $('model').onchange = compare;
  window.addEventListener('resize', () => {
    board();
    graph();
    frame(step);
  });
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) pause();
  });
  load();
})();
