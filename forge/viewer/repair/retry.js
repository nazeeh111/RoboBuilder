/* Stateless choices for a raised frame. This file has no access to the grade tables. */
'use strict';
const Retry = (() => {
  function event(profile, crest, xs) {
    const line = 5 * Math.floor((crest + profile.span_mm / 2 + 16) / 5 + 0.5);
    if (!Number.isFinite(crest) || crest < 375 || crest > 440)
      throw Error('Use a horizontal distance of 375 to 440 mm.');
    let previous,
      frame = 0;
    for (const x of xs) {
      const invalid =
        !Number.isInteger(x) ||
        (frame ? Math.abs(x - previous) > 20 : Math.abs(5 * x + 56.32 + profile.span_mm / 2) > 25);
      if (invalid) return { reason: 'invalid marker', frame, line };
      if (5 * x >= line) return { reason: 'crossing', frame, line };
      if (frame >= 31) return { reason: 'timeout', frame, line };
      previous = x;
      frame++;
    }
    return { reason: 'incomplete', frame: frame - 1, line };
  }
  function advise(profile, crest, first, second = null) {
    const a = event(profile, crest, first);
    const fixed = a.reason === 'crossing' && a.frame < profile.cutoff;
    const need = a.reason === 'timeout' || (a.reason === 'crossing' && !fixed);
    const b = need && second !== null ? event(profile, crest, second) : null;
    const action = fixed
      ? 'patch'
      : !need
        ? 'stop'
        : !b
          ? 'measure'
          : b.reason === 'crossing'
            ? 'event'
            : 'stop';
    const trigger = b || a;
    const ms =
      action === 'patch' || action === 'event'
        ? profile.slots_ms.find((t) => t >= 125 * (trigger.frame + 1))
        : null;
    if (ms === undefined) throw Error('No matching reference-qualified program.');
    return {
      action,
      line_mm: a.line,
      first: a,
      retry: b,
      brake_ms: ms,
      physical_pass: null,
      target_pass: null,
      dry_only: true,
    };
  }
  return { advise, event };
})();
if (typeof module !== 'undefined') module.exports = Retry;
