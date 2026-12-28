import { json } from '@sveltejs/kit';
import { getState } from '$lib/store.js';

export function GET() {
  const state = getState();
  return json({ items: state.venues, total: state.venues.length });
}
