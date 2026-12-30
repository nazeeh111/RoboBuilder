/* A decision never receives a program label or a future sample. */
'use strict';
function makeBrake() {
  let count = 0,
    last = undefined,
    event = null;
  return (x) => {
    if (event) return event;
    const frame = count++,
      time = 125 * frame;
    if (
      !Number.isInteger(x) ||
      (frame === 0 && Math.abs(x * 5 + 104) > 25) ||
      (frame > 0 && Math.abs(x - last) > 20)
    )
      event = { frame, reason: 'invalid marker', brake_ms: null };
    else if (x >= 94)
      event = {
        frame,
        reason: 'crossing',
        brake_ms: Math.max(2850, Math.min(4050, 50 * Math.ceil((time + 125) / 50))),
      };
    else if (time >= 3875) event = { frame, reason: 'timeout', brake_ms: 4050 };
    last = x;
    return event;
  };
}
if (typeof module !== 'undefined' && module.exports) module.exports = makeBrake;
