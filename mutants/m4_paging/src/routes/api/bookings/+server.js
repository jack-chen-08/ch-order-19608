import { json } from '@sveltejs/kit';
import { createBooking, listBookings } from '$lib/bookings.js';
import { nowIso } from '$lib/config.js';
import { getState } from '$lib/store.js';

export function GET({ url }) {
  const state = getState();
  const result = listBookings(url.searchParams, state);
  if (!result.ok) {
    return json({ error: { code: result.code, message: result.message } }, { status: result.status });
  }
  return json(result.payload);
}

export async function POST({ request }) {
  const state = getState();
  let body;
  try {
    body = await request.json();
  } catch (err) {
    return json({ error: { code: 'E_VALIDATION', message: 'body must be valid JSON' } }, { status: 400 });
  }
  const result = createBooking(body, state, nowIso());
  if (!result.ok) {
    return json({ error: { code: result.code, message: result.message } }, { status: result.status });
  }
  return json(result.payload, { status: 201 });
}
