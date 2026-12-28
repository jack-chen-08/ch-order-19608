// 预约业务规则：创建 / 列表 / 取消 / 服务端渲染视图。
// 只依赖 domain.js（纯函数），便于 node --test 直接导入。
import { canCancel, dayBounds, overlaps, paginate, parseHM, slotInstant, sortBookings } from './domain.js';

export function fail(status, code, message) {
  return { ok: false, status, code, message };
}

export function ok(status, payload) {
  return { ok: true, status, payload };
}

export function nextBookingId(state) {
  let max = 0;
  for (const row of state.bookings) {
    const n = Number(String(row.id).replace(/^b/, ''));
    if (Number.isFinite(n) && n > max) max = n;
  }
  return 'b' + String(max + 1).padStart(3, '0');
}

export function createBooking(input, state, nowIso) {
  const rules = state.rules;
  if (!input || typeof input !== 'object' || Array.isArray(input)) {
    return fail(400, 'E_VALIDATION', 'body must be a JSON object');
  }
  for (const key of ['venueId', 'date', 'start', 'end', 'user']) {
    const value = input[key];
    if (typeof value !== 'string' || value.trim() === '') {
      return fail(400, 'E_VALIDATION', `field ${key} is required and must be a non-empty string`);
    }
  }
  if (input.note !== undefined && input.note !== null && typeof input.note !== 'string') {
    return fail(400, 'E_VALIDATION', 'field note must be a string');
  }

  const { venueId, date, start, end, user } = input;

  try {
    dayBounds(date);
  } catch (err) {
    return fail(400, 'E_INVALID_DATE', `date is not a real calendar date: ${date}`);
  }

  if (!state.venues.some((v) => v.id === venueId)) {
    return fail(404, 'E_VENUE_NOT_FOUND', `venue not found: ${venueId}`);
  }

  const s = parseHM(start);
  const e = parseHM(end);
  if (Number.isNaN(s) || Number.isNaN(e)) {
    return fail(400, 'E_INVALID_SLOT', 'start and end must be HH:MM');
  }
  const slot = Number(rules.slot_minutes);
  if (s % slot !== 0 || e % slot !== 0) {
    return fail(400, 'E_INVALID_SLOT', `start and end must align to ${slot} minutes`);
  }
  if (e <= s) {
    return fail(400, 'E_INVALID_SLOT', 'end must be later than start');
  }
  const open = parseHM(rules.open_hour);
  const close = parseHM(rules.close_hour);
  if (s < open || e > close) {
    return fail(400, 'E_OUT_OF_HOURS', `booking must stay within ${rules.open_hour}-${rules.close_hour}`);
  }
  if (e - s > Number(rules.max_duration_minutes)) {
    return fail(400, 'E_DURATION_TOO_LONG', `duration must not exceed ${rules.max_duration_minutes} minutes`);
  }
  if (slotInstant(date, start, rules.timezone_offset) <= Date.parse(nowIso)) {
    return fail(400, 'E_PAST_SLOT', 'start must be later than NOW');
  }

  const sameSlot = state.bookings.filter(
    (b) => b.status === 'active' && b.venueId === venueId && b.date === date
  );
  if (sameSlot.some((b) => b.start === start && b.user === user)) {
    return fail(409, 'E_DUPLICATE', `duplicate booking for ${user} at ${date} ${start}`);
  }
  const conflict = sameSlot.find((b) => overlaps(s, e, parseHM(b.start), parseHM(b.end)));
  if (conflict) {
    return fail(409, 'E_SLOT_CONFLICT', `slot conflicts with ${conflict.id}`);
  }

  const booking = { id: nextBookingId(state), venueId, date, start, end, user, status: 'active' };
  if (typeof input.note === 'string') booking.note = input.note;
  state.bookings.push(booking);
  return ok(201, booking);
}

export function listBookings(params, state) {
  const rules = state.rules;
  let page = 1;
  let pageSize = Number(rules.page_size_default);

  const pageRaw = params.get('page');
  if (pageRaw !== null && pageRaw !== '') {
    if (!/^\d+$/.test(pageRaw) || Number(pageRaw) < 1) {
      return fail(400, 'E_INVALID_QUERY', 'page must be an integer >= 1');
    }
    page = Number(pageRaw);
  }
  const sizeRaw = params.get('pageSize');
  if (sizeRaw !== null && sizeRaw !== '') {
    if (!/^\d+$/.test(sizeRaw) || Number(sizeRaw) < 1) {
      return fail(400, 'E_INVALID_QUERY', 'pageSize must be an integer >= 1');
    }
    pageSize = Number(sizeRaw);
  }

  const venue = params.get('venue') || '';
  const date = params.get('date') || '';
  const status = params.get('status') || '';
  if (status && status !== 'active' && status !== 'cancelled') {
    return fail(400, 'E_INVALID_QUERY', 'status must be active or cancelled');
  }
  if (date) {
    try {
      dayBounds(date);
    } catch (err) {
      return fail(400, 'E_INVALID_DATE', `date is not a real calendar date: ${date}`);
    }
  }

  let rows = state.bookings.slice();
  if (venue) rows = rows.filter((b) => b.venueId === venue);
  if (date) rows = rows.filter((b) => b.date === date);
  if (status) rows = rows.filter((b) => b.status === status);

  rows = sortBookings(rows);
  const total = rows.length;
  const sliced = paginate(rows, page, pageSize, rules);
  return ok(200, { items: sliced.items, page: sliced.page, pageSize: sliced.pageSize, total });
}

export function cancelBooking(id, state, nowIso) {
  const booking = state.bookings.find((b) => b.id === id);
  if (!booking) return fail(404, 'E_NOT_FOUND', `booking not found: ${id}`);
  if (booking.status === 'cancelled') {
    return fail(409, 'E_ALREADY_CANCELLED', `booking ${id} is already cancelled`);
  }
  if (!canCancel(booking, state.rules, nowIso)) {
    return fail(409, 'E_CANCEL_WINDOW', `cancellation window closed for ${id}`);
  }
  booking.status = 'cancelled';
  return ok(200, { id: booking.id, status: booking.status });
}

export function pageView(params, state) {
  const venue = params.get('venue') || '';
  const date = params.get('date') || '';
  let error = '';
  if (date) {
    try {
      dayBounds(date);
    } catch (err) {
      error = 'E_INVALID_DATE';
    }
  }
  let rows = state.bookings.slice();
  if (venue) rows = rows.filter((b) => b.venueId === venue);
  if (error) {
    rows = [];
  } else if (date) {
    rows = rows.filter((b) => b.date === date);
  }
  rows = sortBookings(rows);
  return {
    venues: state.venues,
    rules: state.rules,
    venue,
    date,
    error,
    total: rows.length,
    rows: rows.slice(0, 50)
  };
}
