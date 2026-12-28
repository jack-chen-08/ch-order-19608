// alt_1 领域层：与参考解写法不同、语义一致。
// 重叠用「交集长度 > 0」判据；可取消性用「剩余分钟 >= 窗口」判据；
// 排序用拼接键比较；分页用 filter 下标取窗口。

export function parseHM(value) {
  if (typeof value !== 'string' || value.length !== 5 || value[2] !== ':') return NaN;
  const hh = Number(value.slice(0, 2));
  const mm = Number(value.slice(3, 5));
  if (!Number.isInteger(hh) || !Number.isInteger(mm) || hh > 23 || mm > 59) return NaN;
  return hh * 60 + mm;
}

export function toHM(minutes) {
  return String(Math.floor(minutes / 60)).padStart(2, '0') + ':' +
    String(minutes % 60).padStart(2, '0');
}

export function dayBounds(date) {
  const ok = typeof date === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(date);
  if (!ok) throw new RangeError('invalid date: ' + date);
  const [y, m, d] = date.split('-').map(Number);
  const probe = new Date(Date.UTC(y, m - 1, d));
  if (probe.getUTCFullYear() !== y || probe.getUTCMonth() !== m - 1 || probe.getUTCDate() !== d) {
    throw new RangeError('invalid date: ' + date);
  }
  return { date, epochDay: Math.trunc(probe.getTime() / 86400000) };
}

export function slotInstant(date, hhmm, offset) {
  return Date.parse(date + 'T' + hhmm + ':00' + offset);
}

export function overlaps(aStart, aEnd, bStart, bEnd) {
  const lo = Math.max(aStart, bStart);
  const hi = Math.min(aEnd, bEnd);
  return hi - lo > 0;
}

export function cancelDeadline(booking, rules) {
  return slotInstant(booking.date, booking.start, rules.timezone_offset) -
    Number(rules.cancel_window_minutes) * 60000;
}

export function canCancel(booking, rules, nowIso) {
  const minutesLeft = (slotInstant(booking.date, booking.start, rules.timezone_offset) -
    Date.parse(nowIso)) / 60000;
  return minutesLeft >= Number(rules.cancel_window_minutes);
}

export function sortBookings(rows) {
  const key = (row) => row.date + '|' + String(parseHM(row.start)).padStart(4, '0') + '|' + row.id;
  return rows.slice().sort((a, b) => (key(a) < key(b) ? -1 : key(a) > key(b) ? 1 : 0));
}

export function paginate(rows, page, pageSize, rules) {
  const cap = Number(rules.page_size_max);
  const size = pageSize > cap ? cap : (pageSize < 1 ? 1 : pageSize);
  const from = (page - 1) * size;
  return { items: rows.filter((_row, i) => i >= from && i < from + size), page, pageSize: size };
}
