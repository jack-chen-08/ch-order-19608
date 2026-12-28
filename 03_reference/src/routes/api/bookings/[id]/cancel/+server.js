import { json } from '@sveltejs/kit';
import { cancelBooking } from '$lib/bookings.js';
import { nowIso } from '$lib/config.js';
import { getState } from '$lib/store.js';

export function POST({ params }) {
  const state = getState();
  const result = cancelBooking(params.id, state, nowIso());
  if (!result.ok) {
    return json({ error: { code: result.code, message: result.message } }, { status: result.status });
  }
  return json(result.payload);
}
