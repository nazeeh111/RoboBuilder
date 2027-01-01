'use strict';
// Uses design checks only. No challenge observation, score, or restart case ID is available here.
const Commission = (() => {
  const { el, assets } = Room,
    db = assets.commission;
  const $ = (key) => el('choose' + key),
    text = (k, v) => ($(k).textContent = v);
  const names = Object.keys(db.hypotheses).sort(),
    bin = {},
    angles = {};
  let installed = 'new',
    state = null,
    ticket = 0,
    fault = '';
  const number = (x) => Number(x).toFixed(1),
    fmt = (s) => number(Number(s) / 10) + '°';
  const choices = { keep: '3.05 s', early: '2.75 s', camera: 'Camera' };
  const band = { rise: 3, crest: 4 };
  function row(title, value) {
    const r = document.createElement('div'),
      a = document.createElement('span'),
      b = document.createElement('b');
    r.className = 'fitResult';
    a.textContent = title;
    b.textContent = value;
    r.append(a, b);
    $('Facts').append(r);
  }
  function draw(fit, t) {
    const xy = (x, z) => [42 + x * 0.68, 240 - z * 0.68],
      point = (x, z) => xy(x, z).join(' ');
    let paths = '',
      words = '',
      dots = '';
    for (const a of names) {
      const v = db.hypotheses[a],
        h = v.rise_mm,
        x = v.crest_mm,
        live = fit.includes(a),
        tone = live ? '#046b52' : '#94a599',
        z = xy(0, h)[1];
      const ty = { 224: 155, 278: 88, 306: 33 }[a];
      paths +=
        '<path d="M' +
        point(0, 0) +
        'L' +
        point(x, h) +
        'L' +
        point(x + 352, h) +
        '" stroke="' +
        tone +
        '" fill="none" ' +
        (live ? 'stroke-width="4"' : 'stroke-width="2" stroke-dasharray="6 6"') +
        '/>';
      const u = xy(x + 330, h)[0],
        c = xy(x, h);
      dots += '<circle cx="' + c[0] + '" cy="' + c[1] + '" r="5" fill="' + tone + '"/>';
      words +=
        '<path d="M' +
        u +
        ' ' +
        z +
        ' L585 ' +
        ty +
        ' H598" stroke="' +
        tone +
        '" fill="none"/><text x="606" y="' +
        (ty + 6) +
        '" class="gLabel" style="fill:' +
        (live ? '#094b3e' : '#57635c') +
        '">' +
        number(h) +
        ' mm</text>';
    }
    let marks = '';
    if (t.rise_mm !== null && t.rise_mm >= 0 && t.rise_mm <= 320) {
      const h = xy(0, t.rise_mm)[1];
      marks = '<path d="M26 ' + h + ' H563" stroke="#b44d18" stroke-width="2" stroke-dasharray="6 5"/>';
    }
    const crest = fit.length === 1 ? db.hypotheses[fit[0]].crest_mm : null;
    const end = crest === null ? null : xy(crest, 0)[0];
    const dimension =
      end === null
        ? '<text x="42" y="284">Measure horizontally from the foot to the crest</text>'
        : '<path d="M42 251 v20 M42 261 H' +
          end +
          ' M' +
          end +
          ' 251 v20" stroke="#49655e" stroke-width="1.5"/><text x="' +
          (42 + end) / 2 +
          '" y="287" text-anchor="middle">' +
          number(crest) +
          ' mm to crest</text>';
    $('Shape').innerHTML =
      '<defs><pattern id="paperGrid" width="34" height="34" patternUnits="userSpaceOnUse"><path d="M0 34 V0 H34" stroke="#d5ddd1" stroke-width="1" fill="none"/></pattern></defs><rect width="100%" height="100%" fill="url(#paperGrid)"/>' +
      '<path d="M15 240 H705" stroke="#92a49a" stroke-width="2"/>' +
      paths +
      marks +
      dots +
      words +
      dimension +
      '<text x="430" y="192" text-anchor="middle">352 mm landing</text><text x="44" y="36">Rise from floor</text>';
  }
  function options(fit, choice) {
    $('Rows').replaceChildren();
    const table = document.createElement('div');
    table.className = 'chooseRow head';
    table.innerHTML = '<span>Program</span>' + names.map((n) => '<span>' + fmt(n) + '</span>').join('');
    $('Rows').append(table);
    for (const [name, g] of Object.entries(db.panel)) {
      const r = document.createElement('div'),
        [machine, m] = name.split('/');
      r.className = 'chooseRow' + (choice === name ? ' best' : '');
      r.innerHTML =
        '<span class="opt">' +
        machine +
        ' · ' +
        choices[m] +
        '</span>' +
        names
          .map((n) => {
            const v = g[n],
              valid = fit.includes(n),
              why = valid
                ? v.passes + ' holds · ' + v.strict + ' with extra margin'
                : 'Outside selected drawings';
            return (
              '<span class="outcome ' +
              (!valid ? 'na' : v.strict === 3 ? 'passed' : 'lost') +
              '" title="' +
              why +
              '">' +
              (valid ? v.strict + ' / 3' : '–') +
              '</span>'
            );
          })
          .join('');
      $('Rows').append(r);
    }
  }
  function update() {
    const request = structuredClone(db.request),
      d = request.drawing;
    let problem = fault;
    const actual = {};
    let missing = 0;
    for (const part of db.required) {
      const q = bin[part.id],
        n = q.valueAsNumber,
        valid = Number.isInteger(n) && n >= 0 && n <= +part.available;
      q.parentElement.classList.toggle('shortage', !valid || n < +part.used);
      if (!valid) problem = 'Check the stock counts. Use whole numbers up to the upstream allowance.';
      else {
        missing += Math.max(0, +part.used - n);
        actual[part.id] = n;
      }
    }
    request.inventory = actual;
    const allowed = names.filter((n) => angles[n].checked);
    d.nominal_deg = allowed.map((n) => Number(n) / 10);
    if (!allowed.length) problem = 'Select at least one possible drawing.';
    for (const k of ['Rise', 'Crest']) {
      const q = $(k);
      if (!q.validity.valid) problem = 'Use a reading from 0 to 1,000 mm or clear the measurement.';
      d[k.toLowerCase() + '_mm'] = q.value === '' ? null : q.valueAsNumber;
    }
    const fit = allowed.filter((n) =>
      Object.keys(band).every(
        (k) => d[k + '_mm'] === null || Math.abs(db.hypotheses[n][k + '_mm'] - d[k + '_mm']) <= band[k] + 1e-8,
      ),
    );
    $('Facts').replaceChildren();
    text(
      'Parts',
      missing ? missing + ' missing' : problem ? 'Review counts' : '31 pieces available · no print',
    );
    text('StockMessage', missing ? missing + ' pieces short' : problem || 'Stock covers both layouts.');
    document
      .querySelectorAll('[data-rise]')
      .forEach((b) => b.setAttribute('aria-pressed', b.dataset.rise === $('Rise').value));
    text('Matched', fit.length + ' of ' + allowed.length + ' drawings');
    draw(fit, d);
    const what = db.menu[installed][fit.join('/')];
    let action = 'stop',
      selected = null,
      why = problem;
    if (!problem) {
      if (!fit.length)
        why = 'No declared drawing matches both measurements. Check the datum or request a new simulation.';
      else if (missing)
        why =
          'Both layouts need the same set of parts. Check the highlighted shortages before planning a build.';
      else {
        action = what.action;
        why = what.why;
        selected = what.selected;
      }
    }
    $('Kit').hidden = !selected;
    $('Save').disabled = !!problem;
    text('Save', selected ? 'Save ' + selected.split('/')[0] + ' + checks' : 'Save checks');
    $('Compare').hidden = !!problem || !!missing || !fit.length;
    text('Tests', fit.length * 18 + ' design simulations');
    state = problem
      ? null
      : {
          action,
          selected,
          request,
          fit,
          source_sha256: installed === 'new' ? null : db.stock[installed].source_sha256,
          physical_pass: null,
          dry_only: true,
        };
    document.querySelector('.chooseDecision').dataset.block = action === 'stop';
    text(
      'Status',
      action === 'measure' ? 'One measurement needed' : selected ? 'Dry build · stock parts' : 'Hold the build',
    );
    if (action === 'measure') {
      const m = what.measurement;
      text('Title', m.axis === 'rise' ? 'Measure the rise' : 'Measure to the crest');
      for (const [n, [lo, hi]] of Object.entries(m.ranges_mm))
        row(fmt(n), number(lo) + ' – ' + number(hi) + ' mm');
      text(
        'How',
        'Enter the reading on this page. The three drawings need different decisions. No kit has been issued.',
      );
    } else if (selected) {
      const [f, p] = selected.split('/');
      text('Title', f + ' · ' + (p === 'early' ? 'fixed brake' : 'camera brake'));
      why = db.policy[p] + ' Keep the 25 mm start gap and level 6 on 1A.';
      const minimum = Math.min(...fit.map((n) => db.panel[selected][n].min_margin_mm));
      row('Axle centres · X', f === 'P88' ? 'P88 · +40 / −48 mm' : 'P96 · +56 / −40 mm');
      row('Holds with extra margin', fit.length * 3 + ' / ' + fit.length * 3);
      row('Smallest final-second margin', number(minimum) + ' mm');
      const alternative = p === 'early' && fit.every((n) => db.panel[f + '/camera'][n].strict === 3);
      text(
        'How',
        'Extract kit.zip and open viewer.html. Your counts and drawing stay beside the kit. New settings can still fail.' +
          (alternative ? ' The camera also cleared these checks. Try ' + f + ' in Wheel camera.' : ''),
      );
    } else {
      text(
        'Title',
        problem
          ? 'Check the inputs'
          : !fit.length
            ? 'Recheck the drawing'
            : missing
              ? 'Complete the parts bin'
              : 'Stop before building',
      );
      if (missing && !problem && fit.length)
        for (const p of db.required)
          if (actual[p.id] < +p.used) row(p.id, 'Need ' + (+p.used - actual[p.id]) + ' more');
      if (!problem && fit.length && !missing) row('Matching drawings', fit.map(fmt).join(' · '));
      text(
        'How',
        'Keep power disconnected. Use a new simulation for unlisted ramps. A failed screen does not establish a physical failure.',
      );
    }
    text('Why', why);
    options(fit, selected);
  }
  function packet() {
    if (!state) throw Error('Fix the marked input before exporting.');
    const json = (v) => JSON.stringify(v, null, 2) + '\n',
      v = state.request.inventory;
    const csv =
      [
        'id,used,available,left',
        ...db.required.map((p) => [p.id, p.used, v[p.id], v[p.id] - p.used].join(',')),
      ].join('\n') + '\n';
    const scope = state.fit.map((n) => fmt(n)).join(', ') || 'No matching drawing';
    const note = [
      '# ' + $('Title').textContent,
      '',
      '**Simulation only. No power or physical trial.**',
      '',
      $('Why').textContent,
      '',
      scope,
      '',
      ...Array.from(
        $('Facts').children,
        (r) => r.firstElementChild.textContent + ' · ' + r.lastElementChild.textContent,
      ),
      '',
      $('How').textContent,
      '',
      ...(state.selected
        ? ['The kit uses upstream allowances. Review TEST.md before assembly.']
        : ['No kit issued.']),
      'Your counts including installed parts are in inventory.csv.',
      'Run python -m forge commission task.json --out out/choice from the project with the path to this task.' +
        (state.source_sha256 ? ' Add --design followed by the matched starting file.' : ''),
      '',
    ].join('\n');
    return {
      'DECISION.md': note,
      'task.json': json(state.request),
      'selection.json': json(state),
      'inventory.csv': csv,
      ...(state.selected ? { 'kit.zip': kitBytes() } : {}),
    };
  }
  async function match(file) {
    const id = ++ticket;
    if (!file) {
      installed = 'new';
      fault = '';
      text('File', '');
      update();
      return;
    }
    installed = 'new';
    fault = 'Checking design identity…';
    update();
    try {
      if (file.size > 1000000) throw Error('Choose an original 3.05 s design.json.');
      const d = Array.from(
        new Uint8Array(await crypto.subtle.digest('SHA-256', await file.arrayBuffer())),
        (v) => v.toString(16).padStart(2, '0'),
      ).join('');
      if (id !== ticket) return;
      const name = Object.keys(db.stock).find((k) => db.stock[k].source_sha256 === d);
      if (!name) throw Error('Use the exact installed P88 or P96 file, or clear it.');
      installed = name;
      fault = '';
      text('File', name + ' matched · keep if it clears all checks');
    } catch (e) {
      if (id !== ticket) return;
      fault = e.message;
      text('File', fault);
    }
    update();
  }
  function kitBytes() {
    if (!state?.selected) throw Error('Resolve the drawing and parts first.');
    const [frame, p] = state.selected.split('/');
    const buf = p === 'early' ? db.fixed : assets.passage.preloaded[frame].zip;
    return Uint8Array.from(atob(buf), (x) => x.charCodeAt(0));
  }
  function kit() {
    return new Blob([kitBytes()], { type: 'application/zip' });
  }
  for (const k of names) {
    const v = (angles[k] = document.createElement('input')),
      l = document.createElement('label');
    v.type = 'checkbox';
    v.checked = true;
    v.onchange = update;
    l.append(v, fmt(k));
    $('Angles').append(l);
  }
  for (const p of db.required) {
    const l = document.createElement('label'),
      v = (bin[p.id] = document.createElement('input'));
    l.className = 'rackRow';
    v.type = 'number';
    v.min = 0;
    v.max = p.available;
    v.value = p.available;
    v.step = 1;
    v.oninput = update;
    const s = document.createElement('span');
    s.textContent = p.item;
    const small = document.createElement('small');
    small.textContent = p.id + ' · need ' + p.used + ' · max ' + p.available;
    s.append(small);
    l.append(s, v);
    $('Items').append(l);
  }
  for (const b of document.querySelectorAll('[data-rise]'))
    b.onclick = () => {
      $('Rise').value = b.dataset.rise;
      $('Crest').value = '';
      update();
    };
  $('Rise').oninput = $('Crest').oninput = update;
  $('Before').onchange = (e) => match(e.target.files[0]);
  $('Forget').onclick = () => {
    $('Before').value = '';
    match(null);
  };
  $('Save').onclick = () =>
    FieldKit.download(
      FieldKit.zip(packet()),
      state.selected ? state.selected.replace('/', '-') + '-checks.zip' : 'RampChecks.zip',
    );
  $('Kit').onclick = () => FieldKit.download(kit(), state.selected.replace('/', '-') + '.zip');
  $('Clear').onclick = () => {
    $('Rise').value = $('Crest').value = '';
    for (const c of Object.values(angles)) c.checked = true;
    update();
  };
  $('Full').onclick = () => {
    for (const q of Object.values(bin)) q.value = q.max;
    update();
  };
  $('Shelf').onclick = () => {
    $('Stock').hidden = false;
    $('Stock').scrollIntoView({ block: 'center' });
  };
  $('Use').onclick = () => {
    $('Stock').hidden = true;
    $('Title').scrollIntoView({ block: 'center' });
  };
  update();
  return { match, inspect: () => state, packet, kit };
})();
