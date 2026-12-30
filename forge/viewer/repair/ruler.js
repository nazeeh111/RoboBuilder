'use strict';
// The rule sees the geometry and independent qualification runs only.
function drawingDecision(data, input) {
  const { frame, crest_mm: crest, rise_mm: rise, error_mm: err, trigger, jitter } = input;
  const valid = (x, lo, hi) => Number.isFinite(x) && x >= lo && x <= hi;
  if (
    !['J96', 'G104'].includes(frame) ||
    !valid(crest, 1, 1000) ||
    (rise !== null && !valid(rise, 1, 500)) ||
    !valid(err, 0, 25)
  )
    throw Error('Enter the distance, optional rise and an uncertainty from 0 to 25 mm.');
  if (
    !Number.isInteger(jitter) ||
    jitter < 0 ||
    jitter > 3 ||
    (trigger !== null && (!Number.isInteger(trigger) || trigger < 0 || trigger > 31))
  )
    throw Error('Use a whole trigger frame from 0 to 31 or leave it blank.');
  const pages = data.courses;
  const fits = Object.keys(pages).filter(
    (s) =>
      Math.abs(crest - pages[s].crest_mm) <= err + 1e-9 &&
      (rise === null || Math.abs(rise - pages[s].rise_mm) <= err + 1e-9),
  );
  const result = {
    format: data.format,
    record: data.record,
    input,
    fits,
    dry_only: true,
    physical_success: null,
    line_mm: null,
    time_ms: null,
    stock_crossed: null,
    stock_held: null,
    tested_ms: [],
  };
  const answer = (status) => ({ ...result, status, why: data.reasons[status] });
  if (fits.length !== 1) return answer(fits.length ? 'ambiguous' : 'outside');
  const page = pages[fits[0]].frames[frame];
  result.line_mm = page.line_mm;
  if (rise === null) return answer('rise');
  if (trigger === null) return answer('signal');
  for (let k = trigger - jitter; k <= trigger + jitter; k++)
    result.tested_ms.push(k >= 0 && k <= 31 ? (page.held.find((t) => t >= 125 * (k + 1)) ?? null) : null);
  if (new Set(result.tested_ms).size !== 1) return answer('uncertain');
  const ms = result.tested_ms[0];
  if (ms === null) return answer('late');
  const ref = pages['300'].frames[frame];
  Object.assign(result, {
    time_ms: ms,
    stock_crossed: ref.crossed.includes(ms),
    stock_held: ref.held.includes(ms),
  });
  return answer(ms === 3050 ? 'unchanged' : 'compare');
}

function drawingPacket(data, result) {
  const { frame } = result.input;
  const equipment = data.equipment[frame];
  const pretty = (x) => JSON.stringify(x, null, 2) + '\n';
  const out = { ...data.common, ...equipment.common, 'decision.json': pretty(result) };
  if (result.fits.length === 1) {
    const { frames, ...geometry } = data.courses[result.fits[0]];
    out['drawing.json'] = pretty(geometry);
    out['initial-screen.json'] = frames[frame].records['3050'];
    if (result.status === 'compare') {
      const t = result.time_ms;
      Object.assign(out, equipment.options[t], {
        'comparison/target-screen.json': frames[frame].records[t],
        'comparison/stock-screen.json': data.courses['300'].frames[frame].records[t],
      });
    }
  }
  return out;
}
if (typeof module !== 'undefined') module.exports = { drawingDecision, drawingPacket };

const Ruler =
  typeof document === 'undefined'
    ? null
    : (() => {
        const { el, text, assets } = Room;
        const data = assets.ruler,
          pages = data.courses;
        const titles = {
          ambiguous: 'Measure the rise',
          outside: 'Stop at the drawing',
          rise: 'Confirm the height',
          signal: 'Find the crossing',
          late: 'No time left',
          uncertain: 'Recheck the frame',
          unchanged: 'Keep the timer',
          compare: 'Compare an earlier brake',
        };
        const fields = {
          frame: 'Frame',
          crest_mm: 'Distance',
          rise_mm: 'Rise',
          error_mm: 'Error',
          trigger: 'Trigger',
          jitter: 'Jitter',
        };
        const example = {
          pair: ['J96', 439, '', 1, 16, 0],
          short: ['J96', 439, 147.2, 1, 16, 0],
          edge: ['J96', 439, 147.2, 1, 17, 1],
          late: ['G104', 431, 176, 1, 23, 0],
        };
        const clock = (ms) => (ms === null ? 'none' : (ms / 1000).toFixed(2) + ' s');
        const line = (x, y, u, v, c, w = 1, pat = '') =>
          '<path d="M' +
          x +
          ' ' +
          y +
          ' L' +
          u +
          ' ' +
          v +
          '" stroke="' +
          c +
          '" stroke-width="' +
          w +
          '" stroke-dasharray="' +
          pat +
          '"/>';
        const label = (x, y, t, a = 'middle') =>
          '<text x="' + x + '" y="' + y + '" text-anchor="' + a + '">' + t + '</text>';
        let result = null;
        function get() {
          return Object.fromEntries(
            Object.entries(fields).map(([k, s]) => {
              const node = el('draw' + s);
              if (node.validity?.badInput) throw Error('Finish entering the measurement.');
              return [k, k === 'frame' ? node.value : node.value === '' ? null : Number(node.value)];
            }),
          );
        }
        function choose(key) {
          Object.values(fields).forEach((s, i) => {
            el('draw' + s).value = example[key][i];
          });
          render();
        }
        function picture(keys, frame) {
          const colors = ['#007460', '#bd5d24', '#645f99', '#815042', '#517054', '#33689b', '#833368'];
          const origin = 32,
            y = 228,
            q = 0.69;
          let svg =
            '<defs><pattern id="dGrid" width="22" height="22" patternUnits="userSpaceOnUse"><circle r="1.55" cx="1.7" cy="1.7" fill="#c6d7ce"/></pattern></defs><rect width="100%" height="100%" fill="url(#dGrid)"/>';
          const choice = el('elevationChoices');
          choice.replaceChildren();
          svg += line(14, y, 624, y, '#708880', 1.5);
          keys.forEach((s, i) => {
            const d = pages[s],
              x = origin + q * d.crest_mm,
              h = y - q * d.rise_mm,
              c = colors[i];
            svg += line(origin, y, x, h, c, 4) + line(x, h, x + q * 352, h, c, 4);
            const b = document.createElement('button');
            b.type = 'button';
            b.innerHTML = '<span>' + d.actual + '°</span> · ' + d.rise_mm + ' mm rise';
            b.title = 'Load these exact simulated dimensions';
            b.onclick = () => {
              el('drawDistance').value = d.crest_mm;
              el('drawRise').value = d.rise_mm;
              render();
            };
            choice.append(b);
          });
          if (keys.length) {
            const d = pages[keys[0]],
              x = origin + q * d.crest_mm,
              h = y - q * d.rise_mm,
              ink = '#567973';
            svg +=
              line(origin, y + 7, origin, 270, ink) +
              line(x, h + 6, x, 270, ink, 1.5, '6 4') +
              line(origin, 252, x, 252, ink, 2) +
              label((x + origin) / 2, 290, keys.length === 1 ? d.crest_mm + ' mm' : 'Distance');
            if (keys.length === 1) {
              const ridge = origin + q * d.frames[frame].line_mm;
              svg +=
                line(ridge, 28, ridge, h + 38, '#a04e1b', 2, '5 4') +
                label(ridge, 21, 'Trigger · ' + d.frames[frame].line_mm + ' mm');
              svg +=
                line(573, h + 1, 573, y, ink, 2) +
                line(562, h + 1, 584, h + 1, ink, 2) +
                label(559, (y + h) / 2 + 7, d.rise_mm + ' mm', 'end');
            } else {
              svg += label(320, 35, keys.length + ' possible drawings');
              const note = document.createElement('span');
              note.textContent = 'Load an example rise above or enter your reading below.';
              choice.append(note);
            }
          } else {
            svg += label(320, 145, 'No matched drawing');
            choice.textContent = 'Check the measurements. There is no nearest-match substitution.';
          }
          el('rampDiagram').innerHTML = svg;
          text('drawCount', keys.length + ' of 7 drawings');
        }
        function detail(s, t) {
          const { frame } = result.input;
          const d = pages[s],
            m = d.frames[frame];
          const r = JSON.parse(m.records[t]).runs;
          const labels = { nominal: 'Nominal', offset: '1 mm sideways', late: '50 ms delay' };
          const cells = Object.entries(labels).map(([key, title]) => {
            const v = r[key],
              w = v.window;
            const msg = !v.complete
              ? 'Incomplete'
              : !v.crossed
                ? 'Missed the crossing'
                : v.held
                  ? 'Held five seconds'
                  : 'Crossed without a hold';
            const margin = w ? ' · minimum edge ' + w.worst_edge_mm.toFixed(1) + ' mm' : '';
            const loss =
              w?.first_support_violation_s != null
                ? ' · support lost at ' + w.first_support_violation_s.toFixed(3) + ' s'
                : '';
            return '<li><b>' + title + '</b>' + msg + margin + loss + '</li>';
          });
          el('drawFoot').innerHTML =
            '<strong>' +
            frame +
            ' · ' +
            d.actual +
            '° · ' +
            clock(t) +
            '</strong><ul>' +
            cells.join('') +
            '</ul>';
          for (const b of el('rampMatrix').querySelectorAll('button'))
            b.setAttribute('aria-pressed', b.dataset.key === s + '/' + t);
        }
        function matrix(r) {
          el('drawPanel').hidden = !r.fits.length;
          if (!r.fits.length) return;
          const { frame } = r.input;
          const body = el('rampMatrix');
          const keys = [...new Set([...r.fits, '300'])];
          text(
            'drawKey',
            'Each cell counts holds in three simulations. Select a cell to see the margin. Times are seconds from GO.',
          );
          body.innerHTML =
            '<div class="dRow"><b>Brake · s</b>' +
            data.times.map((t) => '<span>' + (t / 1000).toFixed(2) + '</span>').join('') +
            '</div>';
          for (const k of keys) {
            const row = document.createElement('div');
            row.className = 'dRow';
            const d = pages[k],
              f = d.frames[frame];
            const which = d.actual + '°' + (k === '300' ? ' stock' : '');
            row.innerHTML = '<b>' + which + '</b>';
            for (const t of data.times) {
              const [c, h] = f.counts[t],
                b = document.createElement('button');
              b.textContent = h + '/3';
              b.type = 'button';
              b.dataset.result = h === 3 ? 'hold' : c === 3 ? 'cross' : 'miss';
              b.dataset.time = (t / 1000).toFixed(2);
              b.dataset.key = k + '/' + t;
              b.dataset.pick = r.time_ms === t && k === r.fits[0];
              const desc = which + ' at ' + clock(t) + ' · ' + c + ' crossings and ' + h + ' holds';
              b.title = desc;
              b.setAttribute('aria-label', desc);
              b.onclick = () => detail(k, t);
              row.append(b);
            }
            body.append(row);
          }
          detail(keys[0], r.time_ms ?? 3050);
        }
        function render() {
          result = null;
          const clear = ['drawTag', 'drawWhy', 'drawDelta', 'drawSignal', 'drawStock'];
          clear.forEach((k) => text(k, ''));
          el('drawSave').disabled = true;
          el('drawPanel').hidden = true;
          try {
            const r = drawingDecision(data, get());
            result = r;
            const { frame, trigger, jitter } = r.input;
            picture(r.fits, frame);
            matrix(r);
            const ms = r.time_ms;
            text('drawTag', frame + ' · ' + (ms ? 'Conditional timing' : 'No target program'));
            text('drawTitle', ms > 3050 ? 'Compare a later brake' : titles[r.status]);
            text('drawWhy', r.why);
            let main = '',
              sub = '',
              note = '';
            if (r.status === 'ambiguous') {
              const heights = r.fits.map((k) => pages[k].rise_mm).sort((a, b) => a - b);
              const half = Math.min(...heights.slice(1).map((v, i) => (v - heights[i]) / 2));
              main = heights[0] + ' to ' + heights.at(-1) + ' mm';
              sub =
                'Possible rises. A vertical error below ' +
                half.toFixed(2) +
                ' mm separates all these drawings.';
            } else if (ms !== null) {
              main = ms === 3050 ? '3.05 s' : '3.05 s → ' + clock(ms);
              sub = 'Three of three simulated holds. Keep both L motors at level 6.';
              note = r.stock_held
                ? 'The same time also held three times in the stock screen.'
                : r.stock_crossed
                  ? 'Stock ramp · Crossed all three times, but did not reliably hold.'
                  : 'Stock ramp · Rejected. This time misses at least one crossing on the 30° reference.';
            } else if (r.status === 'uncertain') {
              main = [...new Set(r.tested_ms.map(clock))].join(' or ');
              sub = 'Possible times within ±' + jitter + ' frame' + (jitter === 1 ? '' : 's') + '.';
            } else if (r.status === 'late') {
              main = 'No slot from ' + ((trigger + 1) / 8).toFixed(3) + ' s';
              sub = 'The last three-hold slot was ' + clock(pages[r.fits[0]].frames[frame].held.at(-1)) + '.';
            } else if (r.status === 'rise') {
              main = pages[r.fits[0]].rise_mm + ' mm';
              sub = 'Expected height in the sole matching drawing.';
            }
            if (main) el('drawDelta').innerHTML = '<strong>' + main + '</strong>' + sub;
            text(
              'drawSignal',
              r.line_mm === null
                ? 'Use the first frame at or beyond the line. Set GO to frame zero and sample at 8 Hz.'
                : 'Use the first frame at or beyond ' +
                    r.line_mm +
                    ' mm at the hub midpoint. ' +
                    (trigger === null
                      ? 'Sample at 8 Hz from GO.'
                      : 'Frame ' +
                        trigger +
                        ' is ' +
                        (trigger / 8).toFixed(3) +
                        ' s from GO. Allow 125 ms to respond.'),
            );
            text('drawStock', note);
            el('drawStock').dataset.warn = !r.stock_held;
            el('drawSave').disabled = false;
            text('drawSave', r.status === 'compare' ? 'Save comparison ↓' : 'Save inspection ↓');
          } catch (e) {
            result = null;
            picture([], null);
            text('drawTitle', 'Check the reading');
            text('drawWhy', e.message);
          }
        }
        for (const s of Object.values(fields)) el('draw' + s).oninput = render;
        for (const b of document.querySelectorAll('[data-ruler]')) b.onclick = () => choose(b.dataset.ruler);
        el('drawSave').onclick = () => {
          render();
          if (result)
            FieldKit.download(
              FieldKit.zip(drawingPacket(data, result)),
              'drawing-' + result.input.frame + '.zip',
            );
        };
        choose('pair');
        return {
          choose,
          render,
          inspect: () => result,
          packet: () => (result ? drawingPacket(data, result) : null),
        };
      })();
