'use strict';
// A review is deliberately a separate record. It can never fill, trim, or start a motion trace.
const TraceReview = (() => {
  const limit = 4;
  const explain = {
    anchor: 'Both readers start with this pair.',
    close: 'Both pairs are close. Check that they still identify the same features.',
    disagree: 'Compare both features. Mark them again before relying on this section.',
    search: 'Only the search returned a pair. Compare the blue diamonds to the first frame.',
    original: 'Only the original tracker returned a pair. Check the circles by eye.',
    missing: 'Neither reader returned both points. Mark a clear frame or leave a gap.',
    manual: 'You marked this point pair separately. The search uses only the first pair.',
  };
  function summary(primary, search, start = 0, manual = []) {
    const totals = Object.fromEntries(Object.keys(explain).map((key) => [key, 0]));
    const measurements = [];
    const checks = [];
    for (let frame = start; frame < search.length; frame++) {
      const a = primary[frame]?.points,
        b = search[frame]?.points;
      const difference =
        a && b ? Math.max(...a.map(([x, y], j) => Math.hypot(x - b[j][0], y - b[j][1]))) : null;
      const status =
        frame === start
          ? 'anchor'
          : manual[frame]
            ? 'manual'
            : a && b
              ? difference > limit
                ? 'disagree'
                : 'close'
              : b
                ? 'search'
                : a
                  ? 'original'
                  : 'missing';
      ++totals[status];
      const value = difference === null ? null : +difference.toFixed(3);
      measurements.push({
        frame,
        status,
        points: b || null,
        difference_px: value,
        quality: search[frame]?.quality ?? null,
        separation: search[frame]?.separation ?? null,
        after_gap: search[frame]?.afterGap ?? null,
        reason: search[frame]?.reason ?? null,
      });
      if (['anchor', 'manual', 'close'].includes(status)) continue;
      let item = checks.at(-1);
      if (!item || item.status !== status || item.end + 1 !== frame) {
        item = { start: frame, end: frame, inspect: frame, status, largest_px: value, why: explain[status] };
        checks.push(item);
      } else {
        item.end = frame;
        if (difference !== null && value > item.largest_px) {
          item.largest_px = value;
          item.inspect = frame;
        }
      }
    }
    const order = ['disagree', 'search', 'original', 'missing'];
    const priorities = checks
      .slice()
      .sort(
        (a, b) =>
          order.indexOf(a.status) - order.indexOf(b.status) ||
          (b.largest_px ?? 0) - (a.largest_px ?? 0) ||
          a.start - b.start,
      );
    return {
      start,
      limit_px: limit,
      totals,
      checks: priorities,
      measurements,
      use: 'Inspect only. Both readers can be wrong. No original point was overwritten.',
    };
  }
  return { summary, explain };
})();
if (typeof module !== 'undefined' && module.exports) module.exports = TraceReview;
