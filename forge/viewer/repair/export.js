/* A stored ZIP uses only the local files the builder can inspect. No program is executed. */
'use strict';
const FieldKit = (() => {
  const encode = new TextEncoder();
  const table = Array.from({ length: 256 }, (_, n) => {
    for (let k = 0; k < 8; k++) n = n & 1 ? 0xedb88320 ^ (n >>> 1) : n >>> 1;
    return n >>> 0;
  });
  function crc(bytes) {
    let crc = -1;
    for (const x of bytes) crc = (crc >>> 8) ^ table[(crc ^ x) & 255];
    return (crc ^ -1) >>> 0;
  }
  function bytes(...fields) {
    const b = new Uint8Array(fields.reduce((n, v) => n + v[0], 0)),
      d = new DataView(b.buffer);
    let i = 0;
    for (const [size, v] of fields) {
      if (size === 4) d.setUint32(i, v, true);
      else d.setUint16(i, v, true);
      i += size;
    }
    return b;
  }
  function zip(files) {
    const entries = [],
      directory = [];
    let p = 0;
    for (const [fname, raw] of Object.entries(files)) {
      const name = encode.encode(fname),
        data = raw instanceof Uint8Array ? raw : encode.encode(raw);
      const common = [
        [2, 20],
        [2, 0x0800],
        [2, 0],
        [2, 0],
        [2, 0x5c21],
        [4, crc(data)],
        [4, data.length],
        [4, data.length],
        [2, name.length],
        [2, 0],
      ];
      const lead = bytes([4, 0x04034b50], ...common);
      entries.push(lead, name, data);
      directory.push(bytes([4, 0x02014b50], [2, 20], ...common, [2, 0], [2, 0], [2, 0], [4, 0], [4, p]), name);
      p += lead.length + name.length + data.length;
    }
    const n = directory.length / 2;
    return new Blob(
      [
        ...entries,
        ...directory,
        bytes(
          [4, 0x06054b50],
          [2, 0],
          [2, 0],
          [2, n],
          [2, n],
          [4, directory.reduce((s, a) => s + a.length, 0)],
          [4, p],
          [2, 0],
        ),
      ],
      { type: 'application/zip' },
    );
  }
  function download(blob, name) {
    const url = URL.createObjectURL(blob),
      anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = name;
    document.body.append(anchor);
    anchor.click();
    anchor.remove();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  }
  function delta(a, b) {
    return Object.entries(a.bill)
      .filter(([id, v]) => v > (b.bill[id] || 0))
      .map(([id, v]) => [id, v - (b.bill[id] || 0)]);
  }
  function explain(a, b) {
    const pick = delta(b, a),
      back = delta(a, b);
    const count = Object.values(a.bill).reduce((s, v) => s + v, 0);
    const kept = count - back.reduce((s, v) => s + v[1], 0);
    const steps = [];
    if (a === b)
      steps.push(
        'Leave the frame, wheel set, motor plugs and receiver unchanged. Check the leading-edge gap before changing the timing.',
      );
    else if (a.type !== b.type)
      steps.push(
        'Isolate power. Dismantle the old robot in reverse assembly order. Check the return list. This is a frame change.',
        'Use the complete new build sequence. Match the motor type and output signs before connecting anything.',
      );
    else if (pick.some(([id]) => id === '32020c01')) {
      steps.push(
        'Disconnect power. Rest the two rails on a flat support. Keep the deck and drive train assembled.',
        'Hold the axles centred at Y = −8 mm. Pull off all four 56145c01 wheels along the axles.',
        'Fit four 32020c01 wheels. Set the right hubs at Y = −56 mm, yaw 0°. Reverse the left hubs to yaw 180° at Y = +38.5 mm.',
        'Check free rotation, axial play and gear clearance. The chassis rises 9.72 mm. Stop if any part binds.',
      );
    } else {
      const find = (f, n) => f.parts.find((p) => p.name === n);
      const beam = find(b, 'row_f').id,
        len = beam === '3703' ? 16 : 14;
      steps.push(
        'Disconnect power. Remove receiver, battery, deck and spacers, then pull off the wheels.',
        'Remove the wheel gears to the right and long axles to the left. Remove pinions and short shafts to the right.',
        'Release the two beams. Keep the pins with each motor. Use two 1×' +
          len +
          ' beams (' +
          beam +
          '), studs up.',
      );
      for (const [end, name] of [
        ['f', 'Front'],
        ['r', 'Rear'],
      ]) {
        const old = find(a, 'axle_' + end).xyz[0],
          x = find(b, 'axle_' + end).xyz[0];
        const i = Math.round(len / 2 - Math.abs(x) / 8);
        steps.push(
          name +
            ' axle X = ' +
            old +
            ' → ' +
            x +
            ' mm. Count inward from that end. Axle hole ' +
            i +
            ', pins ' +
            (i + 1) +
            ' and ' +
            (i + 3) +
            ', motor socket ' +
            (i + 2) +
            '.',
        );
      }
      steps.push(
        'Fit row_f on the right. Reassemble shafts, gears and wheels in order. Restore the centre stack. Check backlash and cable clearance with power isolated.',
      );
    }
    steps.push(
      'Use the entire new motor timeline. The channel signs already account for motor orientation. Check the terminal brake.',
    );
    return { steps, pick, back, kept, count };
  }
  const units = (values) => values.map(([id, n]) => n + ' × ' + id).join(', ') || 'none';
  function manual(frame, program) {
    const d = JSON.parse(program.design),
      map = Object.fromEntries(d.parts.map((p) => [p.name, p]));
    const parts = Object.fromEntries(frame.insertions.map((p) => [p.part, p]));
    const lines = [
      '# ' + program.chassis + ' · dry fit only',
      '',
      'Use X forward, Y left and Z up. Coordinates are model origins in millimetres. One stud pitch is 8 mm. Keep the battery disconnected.',
      '',
      frame.access,
      '',
    ];
    for (const step of frame.steps) {
      lines.push(
        '## ' + step.number + '. ' + step.title,
        '',
        step.action,
        '',
        '| Part | ID | From | X | Y | Z | Yaw | Spin |',
        '|---|---|---|---:|---:|---:|---:|---:|',
      );
      for (const name of step.parts) {
        const p = map[name];
        lines.push(
          '| ' +
            [name, p.part, parts[name].from, ...p.pos_mm, p.yaw_deg || 0, p.spin_deg || 0].join(' | ') +
            ' |',
        );
      }
      lines.push('', 'Check ' + step.check, '');
    }
    return lines.join('\n');
  }
  function lines(program) {
    return program.program.map((e) => e.t.toFixed(2) + ' s → ' + e.level).join(' · ');
  }
  function files(db, c, r, stock) {
    const original = db.programs[c.setup.first],
      target = db.programs[r.chosen],
      old = db.frames[original.chassis];
    const json = (data) => JSON.stringify(data, null, 2) + '\n';
    const source = c.imported ? 'Local recording, origin unverified' : 'Synthetic first attempt';
    const out = {
      ...db.licenses,
      'setup.json': json(c.setup),
      'stock.json': json(stock),
      'track.json': json({ source, x_5mm: c.x, hz: 8, physical_pass: null, custom_pass: null }),
    };
    const text = [
      '# ' +
        (r.audit?.reference?.status === 'hold'
          ? 'Stop · rejected proposal for dry comparison only'
          : target
            ? 'Dry repair'
            : 'Stop and inspect'),
      '',
      source + ' · no physical verification.',
      '',
      r.why,
      '',
      'Original program ' + c.setup.first + ' · ' + lines(original),
      '',
      'Original SHA-256 ' + original.sha256,
      '',
    ];
    out['diagnostics.json'] = json(r.audit);
    if (r.audit?.reference) text.push('**' + r.audit.reference.message + '**', '');
    if (r.audit?.shifted)
      text.push('A ±5 mm origin shift changes the decision. Check the ruler and GO before spending parts.', '');
    if (target) {
      if (!target.approved) throw Error('An unqualified program cannot ship.');
      const next = db.frames[target.chassis],
        d = explain(old, next);
      text.push(
        '## ' + r.chosen,
        '',
        'Keep ' + d.kept + ' of ' + d.count + ' pieces.',
        '',
        '- Pick · ' + units(d.pick),
        '- Return · ' + units(d.back),
        '- Gap from the leading edge · ' + original.gap + ' → ' + target.gap + ' mm',
        '- All motors · ' + lines(target),
        '',
        ...d.steps.map((s, i) => i + 1 + '. ' + s),
        '',
        'Target SHA-256 ' + target.sha256,
        '',
        'The stock Ramp 1 qualification covered this exact target in simulation. The requested course and physical performance are unverified.',
        '',
      );
      out['design.json'] = target.design;
      out['program.json'] = json(target.schedule);
      out['reference.json'] = json({
        course: 'ramp_L1',
        sha256: target.sha256,
        simulation: true,
        physical_pass: null,
        record: target.reference,
      });
      out['ASSEMBLY.md'] = manual(next, target);
      out['assembly.json'] = json(next.steps);
      out['inventory.csv'] =
        'part,used,stock,left\n' +
        Object.entries(next.bill)
          .map(([id, n]) => [id, n, stock[id], stock[id] - n].join(','))
          .join('\n') +
        '\n';
      if (original.approved) {
        out['original.json'] = original.design;
        out['before-assembly.md'] = manual(old, original);
      }
      out['TEST.md'] = [
        '# Inspection and future trials',
        '',
        'No powered operation is provided. Check lateral clearance, mesh, retention, cable access and a full hand rotation. Review the stock and receiver assignments. Stop at looseness or interference.',
        '',
        'A future powered test needs an authorized controlled bench, qualified operator and containment. Pre-register matched repeats, randomize order, keep supply and placement conditions alike and preserve all failures. Use an independent fixed side camera through the full hold.',
        '',
        'Score the entire robot, upright and supported with the rear 10 mm past the landing start, behind the end and inside the sides for five seconds. A short marker trace is insufficient to score success.',
      ].join('\n');
    }
    out['CHANGE.md'] = text.join('\n');
    return out;
  }
  return { zip, download, explain, units, files, lines };
})();
