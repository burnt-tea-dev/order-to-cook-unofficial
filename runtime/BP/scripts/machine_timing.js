// SPDX-License-Identifier: GPL-3.0-only
// OrderMachineBlockEntity: refresh progress is saved; walkInTimer is transient.
import { DEFAULT_CONFIG } from './config.js';

export const MACHINE_TICKS = 'ordertocook:machine_ticks:';
const ticks = milliseconds => Math.max(1, Math.ceil(milliseconds / 50));
const refreshInterval = restaurant => ticks(restaurant.config?.refreshMs ?? DEFAULT_CONFIG.refreshMs);

export function createMachineTiming(ctx) {
  const arrivals = new Map();
  const clocks = new Map();

  function clock(id) {
    let current = clocks.get(id);
    if (!current) {
      const saved = ctx.world.getDynamicProperty(MACHINE_TICKS + id);
      if (saved !== undefined && (!Number.isSafeInteger(saved) || saved < 0)) throw Error('Invalid saved machine progress; preserved');
      current = { ticks: saved ?? 0, saved: saved ?? 0 };
      clocks.set(id, current);
    }
    return current;
  }

  function total(restaurant) {
    return clock(restaurant.id).ticks;
  }

  function flush(id, current) {
    if (current.saved === current.ticks) return;
    ctx.world.setDynamicProperty(MACHINE_TICKS + id, current.ticks);
    current.saved = current.ticks;
  }

  function forget(id) {
    const current = clocks.get(id);
    if (current) flush(id, current);
    clocks.delete(id);
    arrivals.delete(id);
  }

  function adopt(restaurant, time) {
    if (restaurant.machineRefreshOrigin !== undefined) {
      if (!Number.isSafeInteger(restaurant.machineRefreshOrigin)) throw Error('Invalid saved refresh origin; preserved');
      return false;
    }
    const interval = refreshInterval(restaurant);
    const remaining = Number.isFinite(restaurant.nextRefreshAt)
      ? Math.max(0, Math.ceil((restaurant.nextRefreshAt - time.wall) / 50)) : interval;
    restaurant.machineRefreshOrigin = total(restaurant) - Math.max(0, interval - remaining);
    // Old wall deadlines are consumed once. New runtime never uses them.
    delete restaurant.nextRefreshAt;
    delete restaurant.nextWalkInAt;
    return true;
  }

  function remaining(restaurant) {
    return Math.max(0, refreshInterval(restaurant) - Math.max(0, total(restaurant) - restaurant.machineRefreshOrigin));
  }

  function placed(restaurant) {
    // setPlacedBy schedules 20 initialization ticks, even while closed. A
    // future origin reserves them in the existing saved counters; load resumes
    // the remainder without adding fields or resetting an initialized machine.
    restaurant.machineRefreshOrigin = total(restaurant) + 20;
    arrivals.delete(restaurant.id);
  }

  function refreshed(restaurant) {
    // The origin and the new offers commit in the same restaurant save. A
    // failed save leaves progress due, rather than losing a refresh interval.
    // An explicit refresh during initialization must not finish the warmup.
    const current = clock(restaurant.id);
    flush(restaurant.id, current);
    restaurant.machineRefreshOrigin = Math.max(current.ticks, restaurant.machineRefreshOrigin);
    delete restaurant.nextRefreshAt;
    delete restaurant.nextWalkInAt;
  }

  function tick(restaurant, block) {
    let arrival = arrivals.get(restaurant.id);
    if (!arrival) {
      // Java does not serialize walkInTimer. A newly loaded block instance
      // starts with the original 1200-tick delay, including after restart.
      arrival = { remaining: ticks(DEFAULT_CONFIG.walkInIntervalMs) };
      arrivals.set(restaurant.id, arrival);
    }
    if (restaurant.removing) return;
    const current = clock(restaurant.id);
    const elapsed = current.ticks;
    if (elapsed < restaurant.machineRefreshOrigin) {
      // Java returns on the twentieth initialization tick too. Neither order
      // progress nor walkInTimer advances until the next block callback.
      current.ticks++;
      if (current.ticks - current.saved >= 20) flush(restaurant.id, current);
      return;
    }
    if (!restaurant.active) return;
    const advanced = ++current.ticks;
    if (advanced - current.saved >= 20) flush(restaurant.id, current);
    let changed = false;
    if (advanced - restaurant.machineRefreshOrigin >= refreshInterval(restaurant)) changed = ctx.refresh(restaurant, block);
    if (arrival.remaining > 0) arrival.remaining--;
    else {
      arrival.remaining = ticks(restaurant.config?.walkInIntervalMs ?? DEFAULT_CONFIG.walkInIntervalMs);
      changed = ctx.arrive(restaurant, block) || changed;
    }
    // A nested customer save can fail and restore a different canonical
    // snapshot. Never recommit this stale object after that rollback.
    if (ctx.getRestaurant(restaurant.id) !== restaurant) {
      throw Error('Machine restaurant changed during tick; stale timer save aborted');
    }
    if (changed) ctx.saveRestaurant(restaurant);
  }

  return { adopt, placed, remaining, refreshed, tick, forget };
}
