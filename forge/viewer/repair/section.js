/* Static lower envelope sampled from the installed, non-wheel part shapes. */
'use strict';
function drawSection(node, drawing, shape, witness) {
  const { rear, height, c, s, top } = witness.pose;
  const middle = rear + (c * shape.span) / 2,
    base = height + (s * shape.span) / 2;
  const scale = 2.12,
    X = (u) => 238 + (u - middle) * scale,
    Y = (h) => 98 - (h - base) * scale;
  const fore = rear + c * shape.span;
  const pts = [
    [-500, 0],
    ...drawing.points,
    [drawing.points.at(-1)[0] + drawing.landing_mm, drawing.points.at(-1)[1]],
  ];
  const lines = pts.slice(1).map((p, i) => [pts[i], p]);
  function terrain(u) {
    let z = -200;
    for (const [[a, h], [b, w]] of lines)
      if (a <= u && u <= b) z = Math.max(z, h + ((w - h) * (u - a)) / (b - a));
    for (const [x, r] of drawing.bumps)
      if (Math.abs(u - x) <= r) z = Math.max(z, Math.sqrt(Math.max(0, r * r - (u - x) ** 2)));
    return z;
  }
  function ground() {
    const points = [];
    for (let k = -119; k <= 119; k += 0.25) {
      const x = middle + k;
      points.push(X(x).toFixed(2) + ',' + Y(terrain(x)).toFixed(2));
    }
    return (
      '<polygon points="-10,260 ' +
      points.join(' ') +
      ' 490,260" fill="#d8ded1" stroke="#536d65" stroke-width="2"/>'
    );
  }
  function wheel(u, h) {
    return (
      '<circle cx="' +
      X(u) +
      '" cy="' +
      Y(h) +
      '" r="' +
      shape.radius * scale +
      '" fill="#e9f0ec" stroke="#52716a" stroke-width="2"/><circle cx="' +
      X(u) +
      '" cy="' +
      Y(h) +
      '" r="6" fill="#46635d"/>'
    );
  }
  const low = shape.points.map(
    ([u, v]) => X(rear + c * u - s * v).toFixed(2) + ',' + Y(height + s * u + c * v).toFixed(2),
  );
  const q = X(witness.station),
    h = Y(top),
    floor = Y(top - witness.gap);
  const tone = witness.gap < 0 ? '#b44923' : '#007554';
  const offset = q > 250 ? -55 : 55;
  const baseline = Math.max(16, Math.min(185, h - 37));
  const title = (witness.gap < 0 ? '' : ' +') + witness.gap.toFixed(2) + ' mm';
  node.innerHTML =
    ground() +
    wheel(rear, height) +
    wheel(fore, height + s * shape.span) +
    '<polyline points="' +
    low.join(' ') +
    '" stroke="#153e38" stroke-linejoin="round" stroke-width="4" fill="none"/>' +
    '<path d="M' +
    q +
    ' ' +
    floor +
    ' V' +
    h +
    '" stroke="' +
    tone +
    '" stroke-width="5"/>' +
    '<path d="M' +
    q +
    ' ' +
    h +
    ' L' +
    (q + offset) +
    ' ' +
    baseline +
    '" stroke="' +
    tone +
    '" stroke-width="1.8"/>' +
    '<circle cx="' +
    q +
    '" cy="' +
    h +
    '" r="4.2" stroke="white" stroke-width="1.8" fill="' +
    tone +
    '"/>' +
    '<rect x="' +
    (q + offset - 54) +
    '" y="' +
    (baseline - 15) +
    '" width="108" height="27" rx="4" fill="' +
    tone +
    '"/>' +
    '<text x="' +
    (q + offset) +
    '" y="' +
    (baseline + 4) +
    '" font-family="Mono" fill="white" font-size="15" text-anchor="middle">' +
    title +
    '</text>';
}
