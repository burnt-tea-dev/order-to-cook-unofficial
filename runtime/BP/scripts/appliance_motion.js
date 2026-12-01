// SPDX-License-Identifier: GPL-3.0-only
// Pure timing for dishwasher poses baked from the pinned Order To Cook animation.
export const APPLIANCE_TICK_INTERVAL = 2;
export const DISHWASHER_LAST_FRAME = 15;

const clamp = (value, minimum, maximum) => Math.max(minimum, Math.min(maximum, value));

/** A persisted phase and remaining timer fully determine the cosmetic pose. */
export function dishwasherFrame(appliance) {
  const phase = appliance.phase;
  if (phase === 0) return 0;
  if (phase === 5) return DISHWASHER_LAST_FRAME;
  const duration = phase === 1 ? 14 : phase === 2 ? 30 : phase === 3 ? (appliance.plates > 8 ? 80 : 40) : 24;
  const elapsed = clamp(duration - appliance.remainingTicks, 0, duration);
  if (phase === 3) return Math.min(DISHWASHER_LAST_FRAME, Math.floor((elapsed % 40) / 40 * (DISHWASHER_LAST_FRAME + 1)));
  return clamp(Math.floor(elapsed / duration * DISHWASHER_LAST_FRAME), 0, DISHWASHER_LAST_FRAME);
}
