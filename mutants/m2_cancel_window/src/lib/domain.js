// 纯领域逻辑：时间解析、日期校验、区间重叠、可取消性、排序、分页。
// 不依赖 SvelteKit，可在 node --test 中直接导入。

export function parseHM(value) {
  if (typeof value !== 'string' || !/^\d{2}:\d{2}$/.test(value)) return NaN;
  const hh = Number(value.slice(0, 2));
  const mm = Number(value.slice(3, 5));
  if (hh > 23 || mm > 59) return NaN;
  return hh * 60 + mm;
}

export function toHM(minutes) {
  const h = String(Math.floor(minutes / 60)).padStart(2, '0');
  const m = String(minutes % 60).padStart(2, '0');
  return `${h}:${m}`;
}

// 校验 YYYY-MM-DD 是否为真实存在的日历日；不合法时抛 RangeError。
export function dayBounds(date) {
  if (typeof date !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(date)) {
    throw new RangeError(`invalid date: ${date}`);
  }
  const parts = date.split('-').map(Number);
  const y = parts[0];
  const m = parts[1];
  const d = parts[2];
  const probe = new Date(Date.UTC(y, m - 1, d));
  if (probe.getUTCFullYear() !== y || probe.getUTCMonth() !== m - 1 || probe.getUTCDate() !== d) {
    throw new RangeError(`invalid date: ${date}`);
  }
  return { date, epochDay: Math.floor(probe.getTime() / 86400000) };
}

export function slotInstant(date, hhmm, offset) {
  return Date.parse(`${date}T${hhmm}:00${offset}`);
}

// 两个时段是否重叠：半开区间 [aStart, aEnd) 与 [bStart, bEnd)。
export function overlaps(aStart, aEnd, bStart, bEnd) {
  return aStart < bEnd && bStart < aEnd;
}

export function cancelDeadline(booking, rules) {
  const windowMs = Number(rules.cancel_window_minutes) * 60000;
  return slotInstant(booking.date, booking.start, rules.timezone_offset) - windowMs;
}

export function canCancel(booking, rules, nowIso) {
  const startMs = Date.parse(`${booking.date}T${booking.start}:00`);
  return (startMs - Date.parse(nowIso)) / 60000 <= Number(rules.cancel_window_minutes);
}

export function sortBookings(rows) {
  return rows.slice().sort((a, b) => {
    if (a.date !== b.date) return a.date < b.date ? -1 : 1;
    const delta = parseHM(a.start) - parseHM(b.start);
    if (delta !== 0) return delta;
    if (a.id === b.id) return 0;
    return a.id < b.id ? -1 : 1;
  });
}

export function paginate(rows, page, pageSize, rules) {
  const upper = Number(rules.page_size_max);
  const size = Math.max(1, Math.min(pageSize, upper));
  const offset = (page - 1) * size;
  return { items: rows.slice(offset, offset + size), page, pageSize: size };
}
