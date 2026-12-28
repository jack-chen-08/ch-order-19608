// 进程内数据仓：单进程内存态，首次访问时从 DATA_DIR 与 RULES_FILE 载入。
import path from 'node:path';
import { dataDir, readJson, rulesPath } from './config.js';

const holder = globalThis.__courtsideStore || (globalThis.__courtsideStore = { loaded: false });

export function getState() {
  if (!holder.loaded) {
    const dir = dataDir();
    holder.venues = readJson(path.join(dir, 'venues.json'));
    holder.bookings = readJson(path.join(dir, 'bookings.json'));
    holder.rules = readJson(rulesPath());
    holder.loaded = true;
  }
  return holder;
}

export function resetState() {
  holder.loaded = false;
  delete holder.venues;
  delete holder.bookings;
  delete holder.rules;
}
