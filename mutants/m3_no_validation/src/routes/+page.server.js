import { pageView } from '$lib/bookings.js';
import { getState } from '$lib/store.js';

export function load({ url }) {
  const state = getState();
  const view = pageView(url.searchParams, state);
  const venueName = {};
  for (const v of view.venues) venueName[v.id] = v.name;
  return {
    ...view,
    venueName,
    openHour: view.rules.open_hour,
    closeHour: view.rules.close_hour,
    slotMinutes: view.rules.slot_minutes
  };
}
