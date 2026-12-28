// 既有测试（happy path）：覆盖 HH:MM 解析、日期校验、区间重叠、建单、取消与排序的常规路径。
// 运行：npm test（即 node --test tests/*.test.js）
import test from 'node:test';
import assert from 'node:assert/strict';

import { dayBounds, overlaps, parseHM, sortBookings, toHM } from '../src/lib/domain.js';
import { cancelBooking, createBooking } from '../src/lib/bookings.js';

const NOW = '2027-01-05T09:00:00+08:00';

function baseState() {
  return {
    venues: [{ id: 'v1', name: '滨河体育馆一号场', zone: '东区', capacity: 24 }],
    bookings: [],
    rules: {
      timezone_offset: '+08:00',
      open_hour: '08:00',
      close_hour: '22:00',
      slot_minutes: 30,
      max_duration_minutes: 180,
      cancel_window_minutes: 120,
      page_size_default: 10,
      page_size_max: 50
    }
  };
}

test('parseHM 与 toHM 对整点与半点互相可逆', () => {
  assert.equal(parseHM('09:30'), 570);
  assert.equal(parseHM('00:00'), 0);
  assert.equal(parseHM('22:00'), 1320);
  assert.equal(toHM(570), '09:30');
  assert.equal(toHM(parseHM('13:00')), '13:00');
});

test('dayBounds 接受真实日历日并给出连续的 epochDay', () => {
  const a = dayBounds('2027-01-06');
  const b = dayBounds('2027-01-07');
  assert.equal(a.date, '2027-01-06');
  assert.equal(b.epochDay - a.epochDay, 1);
});

test('overlaps 对明显重叠的两段返回 true', () => {
  assert.equal(overlaps(parseHM('09:30'), parseHM('10:30'), parseHM('10:00'), parseHM('11:00')), true);
  assert.equal(overlaps(parseHM('09:00'), parseHM('12:00'), parseHM('10:00'), parseHM('10:30')), true);
});

test('overlaps 对完全分离的两段返回 false', () => {
  assert.equal(overlaps(parseHM('09:00'), parseHM('10:00'), parseHM('11:00'), parseHM('12:00')), false);
  assert.equal(overlaps(parseHM('14:00'), parseHM('15:00'), parseHM('08:00'), parseHM('09:00')), false);
});

test('createBooking 在空日程上建单成功并回显字段', () => {
  const state = baseState();
  const res = createBooking(
    { venueId: 'v1', date: '2027-01-06', start: '09:00', end: '10:00', user: 'u_lin', note: '首次预约' },
    state, NOW
  );
  assert.equal(res.ok, true);
  assert.equal(res.status, 201);
  assert.equal(res.payload.id, 'b001');
  assert.equal(res.payload.status, 'active');
  assert.equal(res.payload.note, '首次预约');
  assert.equal(state.bookings.length, 1);
});

test('createBooking 对未知场地返回 404 E_VENUE_NOT_FOUND', () => {
  const res = createBooking(
    { venueId: 'v9', date: '2027-01-06', start: '09:00', end: '10:00', user: 'u_lin' },
    baseState(), NOW
  );
  assert.equal(res.ok, false);
  assert.equal(res.status, 404);
  assert.equal(res.code, 'E_VENUE_NOT_FOUND');
});

test('createBooking 对缺失字段返回 400 E_VALIDATION', () => {
  const res = createBooking({ venueId: 'v1', date: '2027-01-06', start: '09:00' }, baseState(), NOW);
  assert.equal(res.ok, false);
  assert.equal(res.status, 400);
  assert.equal(res.code, 'E_VALIDATION');
});

test('createBooking 拒绝早于 NOW 的时段（400 E_PAST_SLOT）', () => {
  const res = createBooking(
    { venueId: 'v1', date: '2027-01-05', start: '08:00', end: '09:00', user: 'u_lin' },
    baseState(), NOW
  );
  assert.equal(res.ok, false);
  assert.equal(res.status, 400);
  assert.equal(res.code, 'E_PAST_SLOT');
});

test('createBooking 撞上已有时段返回 409 E_SLOT_CONFLICT', () => {
  const state = baseState();
  createBooking({ venueId: 'v1', date: '2027-01-06', start: '09:00', end: '10:00', user: 'u_lin' }, state, NOW);
  const res = createBooking(
    { venueId: 'v1', date: '2027-01-06', start: '09:30', end: '10:30', user: 'u_zhou' }, state, NOW
  );
  assert.equal(res.ok, false);
  assert.equal(res.status, 409);
  assert.equal(res.code, 'E_SLOT_CONFLICT');
});

test('cancelBooking 对未知编号返回 404 E_NOT_FOUND', () => {
  const res = cancelBooking('b999', baseState(), NOW);
  assert.equal(res.ok, false);
  assert.equal(res.status, 404);
  assert.equal(res.code, 'E_NOT_FOUND');
});

test('sortBookings 先按日期再按开始时刻排序', () => {
  const rows = [
    { id: 'b003', date: '2027-01-06', start: '10:00' },
    { id: 'b002', date: '2027-01-05', start: '12:00' },
    { id: 'b001', date: '2027-01-06', start: '09:00' }
  ];
  const got = sortBookings(rows).map((r) => r.id);
  assert.deepEqual(got, ['b002', 'b001', 'b003']);
});
