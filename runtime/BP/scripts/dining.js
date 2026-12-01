// SPDX-License-Identifier: GPL-3.0-only
// Original timing: FoodPlateBlockEntity.java at pinned upstream e59e3db.
// Entity geometry is cosmetic. Only restaurant.pendingDishes can mint a plate.

import { orderCarrier } from './core.js';

export const DINING_ENTITY = 'ordertocook:dining_plate';
export const DINING_BLOCK = 'ordertocook:dining_plate_block';
export const MEAL_TOKEN = 'ordertocook:meal_token';
const RESTAURANT = 'ordertocook:restaurant_id';
const ORDER = 'ordertocook:order_id';
const STAGE = 'ordertocook:stage';
const PLACEMENT_AGE = 'ordertocook:placement_age';
const DIRTY_PLATE = 'ordertocook:dirty_plate';
const FOOD_TICKS = 100;
const FOOD_CLOCK = 'ordertocook:food_tick:';
const DIRECTIONS = { north: [0, -1], east: [1, 0], south: [0, 1], west: [-1, 0] };

function distance2(a, b) { return (a.x - b.x) ** 2 + (a.y - b.y) ** 2 + (a.z - b.z) ** 2; }
function validLocation(value) { return value && ['x', 'y', 'z'].every(key => Number.isFinite(value[key])); }
function clampVariant(value) { return Math.min(9, Math.max(0, Math.floor(Number(value) || 0))); }
function floorLocation(value) { return { x: Math.floor(value.x), y: Math.floor(value.y), z: Math.floor(value.z) }; }

/** Ten food variants each have four stages; stage zero is the shared placement. */
export function mealStage(meal, ticks) {
  const phase = ticks < 15 ? 0 : ticks < 60 ? 1 : ticks < 80 ? 2 : ticks < FOOD_TICKS ? 3 : 4;
  return phase ? clampVariant(meal.variant) * 4 + phase : 0;
}

/** Prefer Java's chair-front position, then an adjacent clear table surface.
 * Unlike Java destroyBlock, this never replaces a player's occupied block.
 */
export function resolveMealAnchor(entity, chair) {
  const dimension = entity.dimension;
  const yaw = Number(entity.getRotation?.().y) || 0;
  const direction = chair?.permutation?.getState('minecraft:cardinal_direction');
  const forward = DIRECTIONS[String(direction)] || (Math.abs(Math.sin(yaw * Math.PI / 180)) > Math.abs(Math.cos(yaw * Math.PI / 180))
    ? [Math.sin(yaw * Math.PI / 180) < 0 ? 1 : -1, 0] : [0, Math.cos(yaw * Math.PI / 180) < 0 ? -1 : 1]);
  const base = floorLocation(chair?.location || entity.location);
  const front = { x: base.x + forward[0], y: base.y + 1, z: base.z + forward[1] };
  const clear = location => {
    try { const block = dimension.getBlock(location); return !!block && (block.isAir || block.typeId === DINING_BLOCK); } catch { return false; }
  };
  const center = location => ({ x: location.x + 0.5, y: location.y + 0.0125, z: location.z + 0.5 });
  if (clear(front)) return { dimensionId: dimension.id, location: center(front), rotationY: yaw + 180 };
  const candidates = Object.values(DIRECTIONS).map(([x, z]) => ({ x: base.x + x, y: base.y + 1, z: base.z + z }));
  candidates.sort((a, b) => distance2(a, front) - distance2(b, front));
  for (const candidate of candidates) {
    if (!clear(candidate)) continue;
    try {
      const support = dimension.getBlock({ ...candidate, y: candidate.y - 1 });
      if (support && !support.isAir && !support.isLiquid && support.typeId !== 'ordertocook:chair') {
        return { dimensionId: dimension.id, location: center(candidate), rotationY: yaw + 180 };
      }
    } catch { /* The next loaded surface is sufficient. */ }
  }
  for (const candidate of candidates) if (clear(candidate)) {
    return { dimensionId: dimension.id, location: center(candidate), rotationY: yaw + 180 };
  }
  // A native plate occupies one grid cell. Admission rejects an occupied
  // final candidate rather than replacing a player's block.
  return { dimensionId: dimension.id, location: center(front), rotationY: yaw + 180 };
}

/** Dependency injection lets tests exercise state and failed native writes.
 * ctx: world, ItemStack, restaurants/getRestaurant/saveRestaurant, canManage,
 * getCustomerSeat, resumeCustomerMeal, interruptCustomerMeal.
 */
export function createDiningService(ctx) {
  const gameWorld = ctx.world;
  const lastStages = new Map();
  const blockMeals = new Set();
  const foodClocks = new Map();
  let lastSweepAt = -Infinity;
  let lookupTick;
  let mealIndexes = new WeakMap();

  function clearMealIndexes() {
    lookupTick = undefined;
    mealIndexes = new WeakMap();
  }

  function cellKey(dimensionId, location) {
    return `${dimensionId}:${Math.floor(location.x)}:${Math.floor(location.y)}:${Math.floor(location.z)}`;
  }

  function foodTicks(meal, now) {
    if (foodClocks.has(meal.token)) return foodClocks.get(meal.token);
    const saved = gameWorld.getDynamicProperty(FOOD_CLOCK + meal.token);
    if (typeof saved === 'number') {
      foodClocks.set(meal.token, saved);
      return saved;
    }
    // Old saves contain wall timestamps only. Adopt their visible progress
    // once when a loaded block can represent the saved meal.
    return meal.clock === 'loaded' ? 0 : Math.min(FOOD_TICKS,
      Math.max(0, Math.floor((now - (meal.foodStartedAt ?? meal.startedAt)) / 50)));
  }

  function adoptFoodClock(meal, ticks) {
    if (foodClocks.has(meal.token)) return;
    if (meal.clock !== 'loaded') gameWorld.setDynamicProperty(FOOD_CLOCK + meal.token, ticks);
    foodClocks.set(meal.token, ticks);
  }

  function canonical(restaurant) { return ctx.getRestaurant(restaurant.id) === restaurant; }
  function loadedDimension(meal) {
    try {
      const dimension = gameWorld.getDimension(meal.dimensionId);
      return dimension.getBlock(floorLocation(meal.location)) ? dimension : undefined;
    } catch { return undefined; }
  }
  function validMeal(meal) {
    return meal && typeof meal.id === 'string' && typeof meal.dimensionId === 'string' && validLocation(meal.location) &&
      Number.isFinite(meal.startedAt) && Number.isFinite(meal.finishAt) && typeof meal.token === 'string' &&
      ['eating', 'dirty', 'claiming'].includes(meal.status);
  }

  /** Keep alpha.1's pending dueAt; do not infer new plates from paid history. */
  function migrate(restaurant) {
    if (!Array.isArray(restaurant.pendingDishes)) return false;
    let changed = false;
    const unique = new Map();
    const retained = [];
    for (const old of restaurant.pendingDishes) {
      if (!old || typeof old.id !== 'string' || typeof old.dimensionId !== 'string' || !validLocation(old.location)) {
        retained.push(old); continue; // Preserve invalid saved data for recovery.
      }
      let meal = old;
      if (meal.version !== 2) {
        if (!Number.isFinite(meal.dueAt)) { retained.push(old); continue; }
        const order = restaurant.orders?.find(order => order.id === old.id);
        meal = { ...old, version: 2, orderId: old.id, restaurantId: restaurant.id,
          startedAt: old.dueAt - 5500, finishAt: old.dueAt, action: 6, boomBonus: 0,
          variant: clampVariant(order?.platedVariant), rotationY: 0, status: 'eating',
          token: `${restaurant.id}|${old.id}` };
        changed = true;
      }
      if (meal.action === 7 && meal.clock !== 'loaded' && meal.reactionPending === undefined) {
        // Old claimed interruptions used a wall deadline. Adopt that contract
        // once; a finished legacy tombstone must not wait for a missing actor.
        meal = { ...meal, reactionPending: Date.now() < meal.finishAt };
        changed = true;
      }
      const previous = unique.get(meal.id);
      if (previous) {
        // A claimed copy dominates an eating copy, so a duplicated legacy row
        // or repeated callback cannot create a second dirty plate.
        if (meal.status === 'claiming') unique.set(meal.id, meal);
        changed = true;
      } else unique.set(meal.id, meal);
    }
    if (changed) {
      clearMealIndexes();
      restaurant.pendingDishes = [...retained, ...unique.values()];
      ctx.saveRestaurant(restaurant);
    }
    return changed;
  }

  function queueMeal(restaurant, order, customer, now = Date.now(), playerId) {
    if (!canonical(restaurant) || order.status !== 'completed' || orderCarrier(order) !== 'plate') return undefined;
    restaurant.pendingDishes ||= [];
    const existing = restaurant.pendingDishes.find(meal => meal?.id === order.id);
    if (existing) return existing;
    const timing = order.meal || { startedAt: now, finishAt: now + 5500, action: 6, boomBonus: 0 };
    const anchor = resolveMealAnchor(customer, ctx.getCustomerSeat?.(customer));
    const meal = { id: order.id, orderId: order.id, restaurantId: restaurant.id, version: 2,
      ...timing, ...anchor, foodStartedAt: timing.startedAt, dueAt: timing.finishAt, variant: clampVariant(order.platedVariant),
      token: `${restaurant.id}|${order.id}`, status: 'eating', reactionPending: true };
    if (meal.boomBonus > 0 && playerId) meal.bonusPlayerId = playerId;
    clearMealIndexes();
    restaurant.pendingDishes.push(meal);
    return meal; // The caller saves payment + meal in the same restaurant record.
  }

  function hasVacancy(restaurant, customer) {
    const anchor = resolveMealAnchor(customer, ctx.getCustomerSeat?.(customer));
    const dimension = loadedDimension(anchor);
    const block = dimension?.getBlock(floorLocation(anchor.location));
    if (!block || (!block.isAir && block.typeId !== DINING_BLOCK)) return false;
    return !ctx.restaurants().some(owner => (owner.pendingDishes || []).some(meal => meal && meal.status !== 'claiming' &&
      meal.dimensionId === anchor.dimensionId && validLocation(meal.location) && distance2(meal.location, anchor.location) < 0.64));
  }

  function queryVisuals(dimension, token) {
    return dimension.getEntities({ type: DINING_ENTITY }).filter(entity => entity.isValid && entity.getDynamicProperty(MEAL_TOKEN) === token);
  }
  function removeActors(meal, dimension = loadedDimension(meal)) {
    if (!dimension) return false;
    let complete = true;
    for (const entity of queryVisuals(dimension, meal.token)) {
      try { lastStages.delete(entity.id); entity.remove(); } catch { complete = false; }
    }
    return complete;
  }
  function removeVisuals(meal, dimension = loadedDimension(meal)) {
    if (!dimension) return false;
    let complete = removeActors(meal, dimension);
    const block = dimension.getBlock(floorLocation(meal.location));
    const retained = ctx.restaurants().some(owner => (owner.pendingDishes || []).some(other => other !== meal &&
      other.status !== 'claiming' && other.dimensionId === meal.dimensionId && validLocation(other.location) &&
      distance2(floorLocation(other.location), floorLocation(meal.location)) === 0));
    if (block?.typeId === DINING_BLOCK && !retained) {
      try { block.setType('minecraft:air'); } catch { complete = false; }
    }
    blockMeals.delete(meal.token);
    if (complete) {
      gameWorld.setDynamicProperty(FOOD_CLOCK + meal.token, undefined);
      foodClocks.delete(meal.token);
    }
    return complete;
  }

  function syncVisual(restaurant, meal, now) {
    const dimension = loadedDimension(meal);
    if (!dimension) return;
    const block = dimension.getBlock(floorLocation(meal.location));
    if (!block.isAir && block.typeId !== DINING_BLOCK) return;
    if (block.isAir) block.setType(DINING_BLOCK);
    const ticks = foodTicks(meal, now);
    adoptFoodClock(meal, ticks);
    const stage = mealStage(meal, ticks);
    const facing = ['south', 'west', 'north', 'east'][((Math.round((Number(meal.rotationY) || 0) / 90) % 4) + 4) % 4];
    if (block.permutation.getState(STAGE) !== stage % 16 || block.permutation.getState(`${STAGE}_high`) !== Math.floor(stage / 16) ||
        block.permutation.getState('minecraft:cardinal_direction') !== facing) {
      block.setPermutation(block.permutation.withState(STAGE, stage % 16).withState(`${STAGE}_high`, Math.floor(stage / 16))
        .withState('minecraft:cardinal_direction', facing));
    }
    if (stage > 0) {
      if (!blockMeals.has(meal.token)) { if (removeActors(meal, dimension)) blockMeals.add(meal.token); }
      delete meal.visualEntityId;
      return;
    }
    let entity;
    try { entity = meal.visualEntityId ? gameWorld.getEntity(meal.visualEntityId) : undefined; } catch { /* Query a loaded anchor below. */ }
    if (!entity?.isValid || entity.typeId !== DINING_ENTITY || entity.getDynamicProperty(MEAL_TOKEN) !== meal.token) {
      const matching = queryVisuals(dimension, meal.token);
      entity = matching[0];
      for (const duplicate of matching.slice(1)) duplicate.remove();
    }
    if (!entity?.isValid) {
      // This helper is never loot: a failed metadata write removes it, and a
      // crash leaving an unbound actor is removed by the orphan sweep.
      try {
        entity = dimension.spawnEntity(DINING_ENTITY, meal.location);
        entity.setDynamicProperty(MEAL_TOKEN, meal.token);
        entity.setDynamicProperty(RESTAURANT, restaurant.id);
        entity.setDynamicProperty(ORDER, meal.id);
        entity.setRotation({ x: 0, y: meal.rotationY || 0 });
      } catch (error) { try { entity?.remove(); } catch { /* Cosmetic cleanup retries. */ } throw error; }
      meal.visualEntityId = entity.id;
      // Entity ID is a cache. A stale/missing ID never decides plate ownership.
    }
    // Stage zero uses Java's placed-food model and half-second maked clip.
    // A helper restored partway through placement seeks to the saved meal age.
    if (stage === 0) entity.setProperty(PLACEMENT_AGE, Math.min(0.5, Math.max(0, ticks / 20)));
    if (lastStages.get(entity.id) !== stage) {
      entity.setProperty(STAGE, stage);
      lastStages.set(entity.id, stage);
    }
  }

  function finishClaim(restaurant, meal, now = Date.now()) {
    if (!removeVisuals(meal)) return false;
    // A claimed plate remains the restart source for its unfinished reaction,
    // including when completed order history has already been pruned.
    if (meal.reactionPending || meal.bonusPlayerId) return false;
    clearMealIndexes();
    restaurant.pendingDishes = restaurant.pendingDishes.filter(value => value?.id !== meal.id);
    ctx.saveRestaurant(restaurant);
    return true;
  }

  /** Called only after the original native customer counter has finished. */
  function finishReaction(restaurantId, orderId, now = Date.now()) {
    const restaurant = ctx.getRestaurant(restaurantId);
    const meal = restaurant?.pendingDishes?.find(value => value?.id === orderId);
    if (!meal) return true;
    return ctx.settleMealBonus(restaurant, meal, now) !== false;
  }

  /** Native callbacks stop when the region unloads. Save at the stage boundary
   * so reloading the world resumes from the last visible milestone.
   */
  function tickFood(block, now = Date.now()) {
    const linked = atBlock(block, false);
    if (!linked || linked.restaurant.removing || block.typeId !== DINING_BLOCK) return;
    const { restaurant, meal } = linked;
    const ticks = foodTicks(meal, now);
    adoptFoodClock(meal, ticks);
    if (ticks < FOOD_TICKS) {
      const advanced = ticks + 1;
      if (mealStage(meal, advanced) !== mealStage(meal, ticks)) {
        gameWorld.setDynamicProperty(FOOD_CLOCK + meal.token, advanced);
      }
      foodClocks.set(meal.token, advanced);
    }
    if (ticks + 1 >= FOOD_TICKS && meal.status !== 'dirty') {
      meal.status = 'dirty'; ctx.saveRestaurant(restaurant);
    }
    syncVisual(restaurant, meal, now);
  }

  function tick(now = Date.now()) {
    // The existing housekeeping pass also releases the last lookup batch when
    // no native food callback remains. No new interval or saved index is needed.
    clearMealIndexes();
    for (const restaurant of ctx.restaurants()) {
      if (restaurant.removing) continue;
      try {
        migrate(restaurant);
        for (const meal of [...(restaurant.pendingDishes || [])]) {
          if (!validMeal(meal) || !canonical(restaurant)) continue;
          if (meal.status === 'claiming') {
            if (meal.reactionPending || meal.bonusPlayerId) {
              const order = restaurant.orders?.find(order => order.id === meal.id);
              ctx.resumeCustomerMeal?.(restaurant, order || { id: meal.id, type: 'dine_in', status: 'completed', meal }, meal);
            }
            finishClaim(restaurant, meal, now); continue;
          }
          if (foodTicks(meal, now) >= FOOD_TICKS && meal.status !== 'dirty') {
            meal.status = 'dirty'; ctx.saveRestaurant(restaurant);
          }
          // A persisted false means the customer reaction has already settled.
          // Its unclaimed dirty plate still reconciles, but cannot need another
          // all-dimension customer search. Legacy unknowns and owed bonuses retry.
          if (meal.reactionPending !== false || meal.bonusPlayerId) {
            const order = restaurant.orders?.find(order => order.id === meal.id);
            ctx.resumeCustomerMeal?.(restaurant, order || { id: meal.id, type: 'dine_in', status: 'completed', meal }, meal);
          }
          syncVisual(restaurant, meal, now);
        }
      } catch (error) { console.warn(`[OrderToCook] Dining ${restaurant.id}: ${String(error)}`); }
    }
    if (now - lastSweepAt >= 1000) { lastSweepAt = now; sweepOrphans(); }
  }

  function sweepOrphans() {
    for (const id of ['overworld', 'nether', 'the_end']) {
      try {
        const seen = new Set();
        for (const entity of gameWorld.getDimension(id).getEntities({ type: DINING_ENTITY })) {
          try {
            const token = entity.getDynamicProperty(MEAL_TOKEN);
            const restaurant = ctx.getRestaurant(entity.getDynamicProperty(RESTAURANT));
            const meal = restaurant?.pendingDishes?.find(meal => validMeal(meal) && meal.token === token && meal.status !== 'claiming');
            if (!meal || meal.dimensionId !== entity.dimension.id || seen.has(token) || distance2(entity.location, meal.location) > 0.25) {
              lastStages.delete(entity.id); entity.remove();
            } else seen.add(token);
          } catch { /* A helper may unload during the scan; retry when loaded. */ }
        }
      } catch { /* No dimension or chunk is loaded by a cleanup scan. */ }
    }
  }

  function resolveEntity(entity) {
    if (!entity?.isValid || entity.typeId !== DINING_ENTITY) return undefined;
    const restaurant = ctx.getRestaurant(entity.getDynamicProperty(RESTAURANT));
    const token = entity.getDynamicProperty(MEAL_TOKEN);
    const meal = restaurant?.pendingDishes?.find(value => validMeal(value) && value.token === token);
    return meal ? { restaurant, meal } : undefined;
  }

  function indexMeals(restaurant) {
    const tick = ctx.system?.currentTick;
    if (!Number.isSafeInteger(tick)) return undefined;
    if (tick !== lookupTick) { clearMealIndexes(); lookupTick = tick; }
    const dishes = restaurant.pendingDishes;
    const cached = mealIndexes.get(restaurant);
    if (cached?.dishes === dishes && cached.length === dishes.length) return cached.cells;
    const cells = new Map();
    for (let index = 0; index < dishes.length; index++) {
      const meal = dishes[index];
      if (!validMeal(meal) || meal.status === 'claiming') continue;
      const key = cellKey(meal.dimensionId, meal.location), previous = cells.get(key);
      // Strict comparison preserves the original stable-sort tie: earlier rows
      // in the authoritative pendingDishes array win equal startedAt values.
      if (!previous || meal.startedAt < previous.meal.startedAt) cells.set(key, { meal, index });
    }
    mealIndexes.set(restaurant, { dishes, length: dishes.length, cells });
    return cells;
  }

  /** Native plate lookup, with the existing supporting-table pickup shortcut. */
  function atBlock(block, includeSupport = block.typeId !== DINING_BLOCK) {
    const key = cellKey(block.dimension.id, block.location);
    const supportKey = includeSupport ? cellKey(block.dimension.id, { ...block.location, y: block.location.y + 1 }) : undefined;
    let selected;
    // Enumerate the canonical restaurant list on EVERY lookup. Store rollback,
    // deletion and portable replacement can replace whole records outside this
    // service; a global negative/location cache would miss those same-tick edits.
    for (const restaurant of ctx.restaurants()) {
      if (!restaurant.pendingDishes?.length) continue;
      const cells = indexMeals(restaurant);
      let candidate;
      if (cells) {
        candidate = cells.get(key);
        const above = supportKey && cells.get(supportKey);
        if (above && (!candidate || above.meal.startedAt < candidate.meal.startedAt ||
            (above.meal.startedAt === candidate.meal.startedAt && above.index < candidate.index))) candidate = above;
      } else {
        // Dependency-injected callers without a native tick keep an uncached
        // lookup, so a missing clock never creates a cache with unlimited life.
        for (const meal of restaurant.pendingDishes) {
          if (!validMeal(meal) || meal.status === 'claiming') continue;
          const mealKey = cellKey(meal.dimensionId, meal.location);
          if (mealKey !== key && mealKey !== supportKey) continue;
          if (!candidate || meal.startedAt < candidate.meal.startedAt) candidate = { meal };
        }
      }
      if (candidate && (!selected || candidate.meal.startedAt < selected.meal.startedAt)) selected = { restaurant, meal: candidate.meal };
    }
    return selected;
  }

  function reservePlateSlot(player) {
    const container = player.getComponent('minecraft:inventory')?.container;
    if (!container) return undefined;
    const item = new ctx.ItemStack(DIRTY_PLATE);
    let empty = -1;
    for (let slot = 0; slot < container.size; slot++) {
      const before = container.getItem(slot);
      if (!before) { if (empty < 0) empty = slot; continue; }
      if (before.amount < before.maxAmount && before.isStackableWith(item)) {
        const after = before.clone(); after.amount++;
        return { container, slot, before, after };
      }
    }
    return empty < 0 ? undefined : { container, slot: empty, before: undefined, after: item };
  }

  /** A plain stackable plate cannot hold ItemStack dynamic properties. If a
   * native spawn throws, compare loaded item-actor identities in the same call
   * before deciding whether retrying could duplicate its physical output.
   */
  function dropPlate(dimension, location) {
    const item = new ctx.ItemStack(DIRTY_PLATE);
    const at = { ...location, y: Math.floor(location.y) + 0.2 };
    const items = () => dimension.getEntities({ type: 'minecraft:item', location: at, maxDistance: 2 });
    let before;
    try { before = new Set(items().map(entity => entity.id)); } catch { /* A normal successful spawn needs no readback. */ }
    let dropped;
    try { dropped = dimension.spawnItem(item, at); }
    catch (error) {
      if (!before) return { ok: false, retryable: false, error };
      try {
        const added = items().filter(entity => !before.has(entity.id));
        const matching = added.filter(entity => {
          const stack = entity.getComponent('minecraft:item')?.itemStack;
          return stack?.amount === 1 && stack.isStackableWith(item);
        });
        if (added.length === 1 && matching.length === 1) dropped = matching[0];
        else return { ok: false, retryable: added.length === 0, error };
      } catch { return { ok: false, retryable: false, error }; }
    }
    try { dropped?.clearVelocity(); dropped?.applyImpulse({ x: 0, y: 0.1, z: 0 }); }
    catch { /* The delivered item remains valid if its cosmetic toss fails. */ }
    return { ok: true };
  }

  /** Java FoodPlateBlock queries the inflated block box in native iteration
   * order. The affected customer can belong to a different nearby plate.
   */
  function interruptNearbyMeal(dimension, location, now) {
    const block = floorLocation(location);
    // Bedrock volume includes its endpoint block: extent 6 spans Java's 7 units.
    for (const customer of dimension.getEntities({ type: 'ordertocook:customer',
      location: { x: block.x - 3, y: block.y - 3, z: block.z - 3 },
      volume: { x: 6, y: 6, z: 6 }
    })) {
      const orderId = customer.getDynamicProperty(ORDER);
      const restaurant = ctx.getRestaurant(customer.getDynamicProperty(RESTAURANT));
      const meal = restaurant?.pendingDishes?.find(value => value?.id === orderId);
      const order = restaurant?.orders?.find(value => value.id === orderId);
      // Native visual properties apply on the next tick; the just-committed
      // meal already owns the reaction selected by the handoff.
      const action = meal?.action ?? order?.meal?.action ?? order?.completion?.action ?? customer.getProperty('ordertocook:action');
      if (![5, 6, 7].includes(Number(action))) continue;
      const timing = { startedAt: now, finishAt: now + 500, action: 7, clock: 'loaded' };
      if (meal) {
        clearMealIndexes();
        // Customer reaction and food consumption have independent Java clocks.
        meal.foodStartedAt ??= meal.startedAt;
        // Adopting an old reaction must not restart the independent food.
        if (meal.status !== 'claiming') adoptFoodClock(meal, foodTicks(meal, now));
        Object.assign(meal, timing, { reactionPending: true });
        delete meal.bonusPlayerId;
      }
      if (order) order.meal = { ...order.meal, ...timing };
      if (meal || order) ctx.saveRestaurant(restaurant);
      ctx.interruptCustomerMeal?.(orderId, timing, customer);
      return customer.nameTag || '顧客';
    }
  }

  /** Claim is durable before touching native inventory. Retries and restart
   * cannot issue twice, even if visual removal/the final cleanup save fails.
   * Bedrock cannot atomically commit world DPs and inventory: an abrupt process
   * kill between the durable claim and native write can lose this one plate.
   * We prefer that bounded loss to a replayable duplication path.
   */
  function claim(player, restaurant, meal, now = Date.now()) {
    if (!canonical(restaurant) || !restaurant.pendingDishes?.includes(meal) || !validMeal(meal) || meal.status === 'claiming') return { ok: false, reason: 'already_claimed' };
    if (!player?.isValid || player.dimension.id !== meal.dimensionId || distance2(player.location, meal.location) > 36) return { ok: false, reason: 'too_far' };
    if (ctx.canManage && !ctx.canManage(player, restaurant)) return { ok: false, reason: 'permission' };
    const reservation = reservePlateSlot(player);
    const dropped = !reservation;
    const previousStatus = meal.status;
    const early = foodTicks(meal, now) < FOOD_TICKS;
    clearMealIndexes();
    meal.status = 'claiming';
    meal.claimedAt = now;
    meal.claimedBy = player.id;
    ctx.saveRestaurant(restaurant);
    function restoreClaim() {
      meal.status = previousStatus;
      delete meal.claimedAt; delete meal.claimedBy;
      ctx.saveRestaurant(restaurant);
    }
    if (dropped) {
      const outcome = dropPlate(player.dimension, meal.location);
      if (!outcome.ok) {
        if (outcome.retryable) restoreClaim();
        throw outcome.error;
      }
    } else try {
      reservation.container.setItem(reservation.slot, reservation.after);
    } catch (error) {
      // Native setItem can throw before OR after accepting the value. Roll back
      // the exact reserved slot before making its saved claim retryable.
      try {
        reservation.container.setItem(reservation.slot, reservation.before);
        restoreClaim();
      } catch (rollbackError) {
        console.warn(`[OrderToCook] Dirty plate claim retained after uncertain inventory write: ${String(rollbackError)}`);
      }
      throw error;
    }
    const interruptedCustomer = early ? interruptNearbyMeal(player.dimension, meal.location, now) : undefined;
    try { finishClaim(restaurant, meal, now); }
    catch (error) { console.warn(`[OrderToCook] Claimed plate cleanup deferred: ${String(error)}`); }
    return { ok: true, early, dropped, interruptedCustomer };
  }

  function releaseMeal(restaurant, meal, dimension, now, reason) {
    if (meal.status !== 'claiming') {
      const previousStatus = meal.status;
      clearMealIndexes();
      meal.status = 'claiming'; meal.claimedAt = now; meal.claimedBy = reason;
      ctx.saveRestaurant(restaurant);
      const outcome = dropPlate(dimension, meal.location);
      if (!outcome.ok) {
        if (outcome.retryable && canonical(restaurant)) {
          meal.status = previousStatus; delete meal.claimedAt; delete meal.claimedBy;
          ctx.saveRestaurant(restaurant);
        }
        throw outcome.error;
      }
    }
    return finishClaim(restaurant, meal, now);
  }

  /** Native block removal returns its contents. Java onRemove does not run
   * the early-pickup penalty from use; the customer keeps its original action.
   */
  function removeBlock(block, now = Date.now()) {
    const linked = atBlock(block, false);
    if (!linked || !canonical(linked.restaurant)) return false;
    return releaseMeal(linked.restaurant, linked.meal, block.dimension, now, 'block_removed');
  }

  /** Machine removal returns each outstanding plate once at its own anchor. */
  function cleanupRestaurant(restaurant, now = Date.now()) {
    if (!canonical(restaurant)) return false;
    migrate(restaurant);
    for (const meal of [...(restaurant.pendingDishes || [])]) {
      if (!validMeal(meal)) return false;
      const dimension = loadedDimension(meal);
      if (!dimension) return false;
      // Machine removal also removes its customers. No future boom can pay.
      if (meal.reactionPending || meal.bonusPlayerId) {
        meal.reactionPending = false; delete meal.bonusPlayerId;
        ctx.saveRestaurant(restaurant);
      }
      if (!releaseMeal(restaurant, meal, dimension, now, 'restaurant_removed')) return false;
    }
    return !(restaurant.pendingDishes || []).length;
  }

  return { queueMeal, hasVacancy, tick, tickFood, finishReaction, migrate, claim, resolveEntity, atBlock, cleanupRestaurant, removeBlock, sweepOrphans };
}
