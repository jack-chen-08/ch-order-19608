// alt_2 领域层：表驱动与区间扫描写法。

function minutes(text) {
  const m = /^(\d{2}):(\d{2})$/.exec(String(text || ''));
  if (!m) return null;
  const hh = parseInt(m[1], 10);
  const mm = parseInt(m[2], 10);
  if (hh > 23 || mm > 59) return null;
  return hh * 60 + mm;
}

export const parseHM = (value) => {
  const v = minutes(value);
  return v === null ? NaN : v;
};

export function toHM(minutesValue) {
  const hh = Math.floor(minutesValue / 60);
  const mm = minutesValue % 60;
  return (hh < 10 ? '0' : '') + hh + ':' + (mm < 10 ? '0' : '') + mm;
}

export function dayBounds(date) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(String(date || ''))) throw new RangeError('invalid date: ' + date);
  const utc = new Date(date + 'T00:00:00Z');
  if (Number.isNaN(utc.getTime()) || utc.toISOString().slice(0, 10) !== date) {
    throw new RangeError('invalid date: ' + date);
  }
  return { date, epochDay: Math.floor(utc.getTime() / 86400000) };
}

export function slotInstant(date, hhmm, offset) {
  return new Date(date + 'T' + hhmm + ':00' + offset).getTime();
}

export function overlaps(aStart, aEnd, bStart, bEnd) {
  const cases = [[aStart, aEnd, bStart, bEnd], [bStart, bEnd, aStart, aEnd]];
  return cases.some(([s1, e1, s2, e2]) => s1 < e2 && s2 < e1);
}

export function cancelDeadline(booking, rules) {
  const windowMs = 60000 * Number(rules.cancel_window_minutes);
  return new Date(slotInstant(booking.date, booking.start, rules.timezone_offset) - windowMs).getTime();
}

export function canCancel(booking, rules, nowIso) {
  return new Date(nowIso).getTime() <= cancelDeadline(booking, rules);
}

export function sortBookings(rows) {
  return [...rows].sort((left, right) => {
    if (left.date !== right.date) return left.date.localeCompare(right.date);
    const diff = parseHM(left.start) - parseHM(right.start);
    if (diff) return diff;
    return left.id.localeCompare(right.id);
  });
}

export function paginate(rows, page, pageSize, rules) {
  const cap = Number(rules.page_size_max);
  const size = Math.min(pageSize, cap);
  const safeSize = size >= 1 ? size : 1;
  const offset = (page - 1) * safeSize;
  const items = [];
  for (let i = offset; i < offset + safeSize && i < rows.length; i += 1) items.push(rows[i]);
  return { items, page, pageSize: safeSize };
}
