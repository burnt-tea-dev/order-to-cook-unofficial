// SPDX-License-Identifier: GPL-3.0-only
// Bedrock adapter. World state, inventory and UI stay outside the pure order core.
import { world, system, ItemStack, ItemTypes, BlockPermutation, CommandPermissionLevel, EquipmentSlot, GameMode, MolangVariableMap } from '@minecraft/server';
import {
  createRestaurant, refreshOrders, acceptOrder, packOrder, completeOrder,
  cancelOrder, expireOrders, upgradeRestaurant, getUpgradeQuote,
  getMenuNutrition, getNearbyBoardNutrition, addMenuFood, removeMenuFood, generateWalkInOrder,
  getWalkInChance, synchronizeOfferRewards, normalizeFoodId, normalizeMenu,
  orderRemainingMs, adoptOrderDeadline, orderCarrier, getEffectiveBenefitLevel
} from './core.js';
import { VANILLA_FOODS, DEFAULT_MENU, DEFAULT_CONFIG, TIER_COLORS } from './config.js';
import {
  initStore, setRestaurantSettings, locationId, getRestaurant, restaurants, saveRestaurant, deleteRestaurant, getProfile, saveProfile,
  getStation, getStationById, findStation, stations, saveStation, deleteStation,
  nearbyStations, nearestRestaurant, hasMachinePlacementConflict, loadedBlock, distanceSquared, setBlockState
} from './store.js';
import {
  containerOf, heldItem, offhandItem, freeSlot, countItem, planExtraction, applyExtraction,
  restoreExtraction, consumeHeld, consumeOffhand, giveStack, giveItems, coinBalance, giveCoins, payCoins
} from './inventory.js';
import { inspectSenluoFood, matchesSenluoFoodSnapshot, snapshotMenuFood, menuFoodKey, menuFoodsOverlap } from './senluo_food.js';
import { message, translate as tr, joinMessages, menuFoodText, foodAmountText } from './i18n.js';
import { createFoodCatalog, connectFoodCatalog } from './food_catalog.js';
import { createEquipmentVisual } from './block_visual.js';
import { guideBookScreen } from './guide_book.js';
import { notify, choose, chooseScreen, guiTexture, chooseMany, textInput, settingsInput, safely } from './ui.js';
import { createEntityService } from './entities.js';
import { createApplianceService } from './appliances.js';
import { isFridge, isUpperFridge } from './native_fridge.js';
import { createSmokingRecipeRegistry } from './smoking_recipes.js';
import { createDiningService, DINING_ENTITY, DINING_BLOCK, LEGACY_DINING_BLOCK, isDiningPlate } from './dining.js';
import { progressRows } from './progression.js';
import { createProgressionService, creditBonusEarnings, creditCompletedOrder, queueProgressEvent } from './progression_service.js';
import { playEffects, playbackVolume, plateSound, freshMealEffects, newOrderEffects } from './audiovisual.js';
import { writePortableBlock, readPortableBlock } from './portable_blocks.js';
import { createMachineTiming } from './machine_timing.js';
import { defaultRestaurantName, restaurantNameIsDefault, sanitizeRestaurantName } from './restaurant_name.js';
import { SHOP_KINDS, SHOP_ADDONS, normalizeShopType, shopOrderPool, shopTypeCounts } from './shop_type.js';
import { tickCarriedOrderAlerts, alertCustomerName, ITEM_CUSTOMER_NAME, ORDER_CARRIER_ITEMS } from './carried_order_alerts.js';
import { MAX_CUSTOM_NUTRITION, registerCommands } from './commands.js';
import { CONFIG_SECTIONS, extendWorldSettings, restaurantSettingOverrides, settingValue, parseSetting } from './settings.js';

const PREFIX = 'ordertocook:';
const WORLD_SETTINGS = 'ordertocook:settings';
const ITEM_RESTAURANT = 'ordertocook:restaurant';
const ITEM_ORDER = 'ordertocook:order_id';
const ITEM_PROOF = 'ordertocook:proof';
const ITEM_EXPIRY = 'ordertocook:expires_at';
const ITEM_EXPIRY_TICK = 'ordertocook:expires_tick';
const PARCEL_USE_HINT = { translate: 'otc.parcel.use_hint' };
function orderTime() { return { wall: Date.now(), tick: system.currentTick }; }
const pendingPlacements = new Map();
const liveStatus = new Set(['offered', 'accepted', 'packed']);
const foods = new Map(VANILLA_FOODS.map(food => [food.typeId, food]));
const foodOverrides = new Map();
const foodCatalog = createFoodCatalog();
const requestFoodCatalogs = connectFoodCatalog(system, foodCatalog);
const weatherByDimension = new Map();
let settings = { devMode: false, customMultipleCustomerSkins: DEFAULT_CONFIG.customMultipleCustomerSkins, deliveryRate: Number(DEFAULT_CONFIG.deliveryRate), maxOrderMachinesWithin24: Number(DEFAULT_CONFIG.maxOrderMachinesWithin24), countertopConsumeLeather: DEFAULT_CONFIG.countertopConsumeLeather, currencyItem: '', refreshMs: Number(DEFAULT_CONFIG.refreshMs), orderMachineUpgradeBoardHunger: [...DEFAULT_CONFIG.orderMachineUpgradeBoardHunger] };
let ready = false;
/** @type {any} */ let entities;
/** @type {any} */ let appliances;
/** @type {any} */ let dining;
/** @type {any} */ let progression;
/** @type {any} */ let machineTiming;
const activeHudPlayers = new Set();
/** @type {Set<string>} */
const orderCarriers = new Set();
const interactionTicks = new Map();
// Cosmetic playback only: the restaurant/order store remains authoritative.
// Java raises the paper for 20 ticks, then holds it through a 45-tick PRINTING state.
const printerStarts = new Map();
const printerVisual = createEquipmentVisual('ordertocook:order_machine');
const bagVisual = createEquipmentVisual('ordertocook:takeout_bag');
const movingBags = new Map();
const bagMotionClocks = new WeakMap();
const BAG_CLIP_TICKS = 10;
const menuChecks = new WeakMap();
/** @type {Set<string>} */
const pendingLegacyDisplays = new Set();
let lastRankingInputs;
const blockNames = {
  order_machine: '打單機', board: '菜單立牌', countertop: '操作台', shelf: '包裝架',
  plate_shelf: '餐盤架', washingtable: '洗碗池', chair: '椅子', dishwasher: '洗碗機',
  refrigerator: '冰箱', stove: '爐灶', motorcycle: '小電驢', otc_upgrade_box: 'oTc 升級工具箱',
  clean_plate: '乾淨餐盤', guide: '餐廳指南', controller: '小電驢遙控器'
};
const SHOP = [
  ['chair', 2], ['board', 2], ['countertop', 3], ['shelf', 3], ['plate_shelf', 3],
  ['washingtable', 5], ['clean_plate', 1], ['otc_upgrade_box', 20], ['motorcycle', 100], ['controller', 1]
];

// Java declares this setting as int and clamps its effective value to at least one.
function isMachineLimit(value) { return Number.isInteger(value) && value >= -2147483648 && value <= 2147483647; }
function isDeliveryRate(value) { return Number.isFinite(value) && value >= 0 && value <= 1; }
function isAdmin(player) { return player?.hasTag('otc_admin') || player?.getGameMode() === GameMode.Creative; }
function canManage(player, restaurant) {
  return !!restaurant && !restaurant.removing && (restaurant.ownerId === player.id || restaurant.staff?.includes(player.id) || isAdmin(player));
}
function nearBlock(player, block, radius = 8) {
  return player?.isValid && block?.isValid && player.dimension.id === block.dimension.id && distanceSquared(player.location, block.location) <= radius * radius;
}
function validRestaurant(player, restaurant, block) {
  return nearBlock(player, block) && block.typeId === 'ordertocook:order_machine' && getRestaurant(restaurant.id) === restaurant && canManage(player, restaurant);
}
function canUseStation(player, value) {
  if (!player?.isValid) return false;
  const block = value.dimension ? value : loadedBlock(value);
  if (!block?.isValid) return false;
  const station = findStation(block) || value;
  const restaurant = nearestRestaurant(block);
  if (restaurant) return canManage(player, restaurant);
  return !station.ownerId || station.ownerId === player.id || isAdmin(player);
}
function validStationAction(player, block, station) {
  return nearBlock(player, block) && findStation(block) === station && block.typeId === station.typeId && canUseStation(player, station);
}
function playAt(block, sound, volume = 1, pitch = 1) {
  const location = { x: block.location.x + 0.5, y: block.location.y + 0.5, z: block.location.z + 0.5 };
  try { block.dimension.playSound(`ordertocook:${sound}`, location, { volume: playbackVolume(volume), pitch }); } catch { /* Cosmetic only. */ }
}
function bagAge(motion) {
  const clock = bagMotionClocks.get(motion);
  const elapsed = clock === undefined ? world.getAbsoluteTime() - motion.started : system.currentTick - clock;
  return Math.min(BAG_CLIP_TICKS, motion.age + Math.max(0, elapsed));
}

function saveBagMotion(station, motion) {
  if (motion) station.bagMotion = motion;
  else delete station.bagMotion;
  saveStation(station);
}

function syncBag(block, station, placed = false) {
  if (block?.typeId !== 'ordertocook:takeout_bag' || !station) return;
  try {
    // The legacy frame is read once so an older save can finish mid-motion.
    /** @type {any} */ const permutation = block.permutation;
    const oldFrame = Number(permutation.getState('ordertocook:frame'));
    let motion = station.bagMotion;
    if (placed || (oldFrame > 0 && !motion)) {
      motion = { age: placed ? 0 : oldFrame - 1 };
    }
    if (motion && motion.started === undefined) {
      motion = { age: motion.age, started: world.getAbsoluteTime() };
      saveBagMotion(station, motion);
      bagMotionClocks.set(motion, system.currentTick);
    }
    if (oldFrame > 0) block.setPermutation(permutation.withState('ordertocook:frame', 0));
    const age = motion ? bagAge(motion) : BAG_CLIP_TICKS;
    if (motion && !bagMotionClocks.has(motion)) bagMotionClocks.set(motion, system.currentTick - (age - motion.age));
    const moving = age < BAG_CLIP_TICKS;
    const entity = bagVisual.sync(block, {}, { key: moving ? motion.started : 'settled', age });
    if (!moving) {
      movingBags.delete(entity.id);
      if (motion) saveBagMotion(station, undefined);
      return;
    }
    if (movingBags.get(entity.id)?.motion === motion) return;
    const entry = { id: station.id, motion };
    movingBags.set(entity.id, entry);
    system.runTimeout(() => {
      if (movingBags.get(entity.id) !== entry || !entity.isValid) return;
      const current = getStationById(entry.id);
      syncBag(current && loadedBlock(current), current);
    }, BAG_CLIP_TICKS - age);
  } catch { /* The signed parcel and its container already committed. */ }
}

function pauseBag(entityId) {
  const entry = movingBags.get(entityId);
  if (!entry) return;
  movingBags.delete(entityId);
  const station = getStationById(entry.id);
  if (station?.bagMotion !== entry.motion) return;
  const age = bagAge(entry.motion);
  try { saveBagMotion(station, age < BAG_CLIP_TICKS ? { age } : undefined); }
  catch { /* Retain the previous saved motion if the cosmetic write failed. */ }
}

function removeEquipmentVisual(visual, block) {
  try { visual.remove(block.dimension, block.location); }
  catch { /* A later entity load checks whether the anchor still exists. */ }
}

function syncPrinter(restaurant, block = restaurant && loadedBlock(restaurant)) {
  if (block?.typeId !== 'ordertocook:order_machine') return;
  const pending = !restaurant?.removing && restaurant?.orders.some(order => order.status === 'offered' && !order.walkIn);
  const started = printerStarts.get(restaurant?.id);
  const elapsed = started === undefined ? 45 : Math.max(0, system.currentTick - started);
  const printing = pending && elapsed < 45;
  if (!printing) printerStarts.delete(restaurant?.id);
  const mode = !pending ? 0 : printing ? 1 : 2;
  try {
    const key = printing && elapsed < 20 ? started : mode ? 'paper_ready' : 'idle';
    printerVisual.sync(block, { mode }, { key,
      age: mode === 0 ? 0 : Math.min(elapsed, 20) });
  } catch { /* The cosmetic actor must not undo a valid order transaction. */ }
}

function initOrderVisuals() {
  function onLoad(visual, entity) {
    try {
      const block = visual.onLoad(entity);
      if (!block) return;
      const id = locationId(block.dimension.id, block.location);
      if (visual === printerVisual) syncPrinter(getRestaurant(id), block);
      else syncBag(block, getStationById(id));
    } catch { /* The regular station pass retries when its anchor is readable. */ }
  }

  world.afterEvents.entityLoad.subscribe(({ entity }) => {
    if (entity.typeId === printerVisual.typeId) onLoad(printerVisual, entity);
    else if (entity.typeId === bagVisual.typeId) onLoad(bagVisual, entity);
  });
  world.afterEvents.entityRemove.subscribe(({ removedEntityId }) => {
    printerVisual.forget(removedEntityId);
    bagVisual.forget(removedEntityId);
    pauseBag(removedEntityId);
  });
  for (const dimensionId of ['overworld', 'nether', 'the_end']) {
    try {
      const dimension = world.getDimension(dimensionId);
      for (const visual of [printerVisual, bagVisual]) {
        for (const entity of dimension.getEntities({ type: visual.typeId })) onLoad(visual, entity);
      }
    } catch { /* Unavailable dimensions notify the service when their actors load. */ }
  }
}

function refreshMachineOrders(restaurant, block = loadedBlock(restaurant), now = orderTime()) {
  // Rollback replaces the canonical object. Never adopt a stale caller or save
  // its orders just to repair a config snapshot. All machine generation entries
  // pass here; the confirmed global rate wins even after partial propagation or
  // reload. The caller commits this config with the generated offers.
  if (getRestaurant(restaurant.id) !== restaurant) throw new Error('Stale machine restaurant; canonical refresh required');
  restaurant.config = { ...restaurant.config, deliveryRate: settings.deliveryRate };
  const result = refreshOrders(restaurant, now, Math.random, candidate => {
    const resolved = entities.resolveDeliveryDestination(restaurant, candidate);
    // An unloaded address is still an offer in Java; only customer placement
    // waits for the destination chunk. Do not lose a whole refresh interval.
    return resolved.status === 'unloaded' ? candidate : resolved.destination;
  });
  machineTiming.refreshed(restaurant);
  if (result.orders.length) printerStarts.set(restaurant.id, system.currentTick);
  else printerStarts.delete(restaurant.id);
  if (block?.typeId === 'ordertocook:order_machine') {
    if (result.orders.length) playEffects(block.dimension, newOrderEffects(block.location), MolangVariableMap);
    syncPrinter(restaurant, block);
  }
  return result;
}
function foodFromStack(stack) {
  if (!stack) return undefined;
  const typeId = normalizeFoodId(stack.typeId);
  const configured = foodOverrides.get(typeId);
  if (configured) return snapshotMenuFood(stack, configured);
  const supplied = foodCatalog.resolve(stack);
  if (supplied.known) return supplied.food;
  const vanilla = foods.get(typeId);
  if (vanilla) return snapshotMenuFood(stack, vanilla);
  try {
    const component = stack.getComponent('minecraft:food');
    if (Number.isFinite(component?.nutrition) && component.nutrition >= 1) return snapshotMenuFood(stack, { typeId, nutrition: Math.min(10000, Math.floor(component.nutrition)), label: stack.nameTag || typeId });
  } catch { /* Vanilla food properties are supplied by the pinned catalog. */ }
  return undefined;
}
class UnavailableMenuBoardError extends Error {}
function withinMenuRange(restaurant, station) {
  return station.dimensionId === restaurant.dimensionId &&
    (station.location.x - restaurant.location.x) ** 2 + (station.location.z - restaurant.location.z) ** 2 <= 24 * 24 &&
    Math.abs(station.location.y - restaurant.location.y) <= 8;
}
function stationChanged(station) {
  if (station.typeId !== 'ordertocook:board') return;
  for (const restaurant of restaurants()) {
    if (withinMenuRange(restaurant, station)) menuChecks.delete(restaurant);
  }
}
function syncMenu(restaurant) {
  const eligible = station => station?.typeId === 'ordertocook:board' && withinMenuRange(restaurant, station) &&
    (!station.ownerId || station.ownerId === restaurant.ownerId || restaurant.staff?.includes(station.ownerId));
  const access = JSON.stringify([restaurant.ownerId, restaurant.staff]);
  const config = restaurant.config;
  const rewardInputs = JSON.stringify([restaurant.level, config?.orderMachineUpgradeBoardHunger,
    config?.defaultCoinArray, config?.rushBonus, config?.deliveryMultiplier, config?.longDistanceDeliveryMultiplier]);
  const cached = menuChecks.get(restaurant);
  // Stable Script API has no chunk-load event. Check only the already matched
  // boards so loaded/unloaded changes still invalidate the cached menu.
  const boardIds = cached?.access === access ? cached.boardIds : stations().filter(eligible).map(station => station.id);
  const boards = boardIds.map(getStationById);
  const types = boards.map(station => station && loadedBlock(station)?.typeId);
  if (cached?.access === access && cached.rewardInputs === rewardInputs &&
      types.every((type, index) => type === cached.types[index])) return false;
  // A missing chunk is not evidence that a saved board was removed. Defer both
  // rebinding and dependent actions until this eligible binding can be checked.
  const bound = restaurant.boardId ? getStationById(restaurant.boardId) : undefined;
  const boundType = types[boardIds.indexOf(restaurant.boardId)];
  if (eligible(bound) && !boundType) throw new UnavailableMenuBoardError('Bound menu board chunk is unavailable; defer menu synchronization');
  const candidates = boards.filter((station, index) => station && types[index] === station.typeId);
  // Java scans x, z, then y. Distance breaks equal nutrition; exact ties retain
  // that coordinate order instead of depending on Bedrock registration history.
  candidates.sort((a, b) => getMenuNutrition(b.menu) - getMenuNutrition(a.menu) ||
    distanceSquared(a.location, restaurant.location) - distanceSquared(b.location, restaurant.location) ||
    a.location.x - b.location.x || a.location.z - b.location.z || a.location.y - b.location.y);
  // A valid existing binding supplies dishes even if a richer board appears.
  // Upgrade eligibility and benefit use a separate highest-single-board value.
  const selected = boundType === 'ordertocook:board' ? bound : candidates[0];
  // Registration is a snapshot. Catalog/override reloads affect new entries only.
  // Detect menu identity and reward-only changes so every caller can commit them,
  // including idle machines and forms that return without generating an order.
  const oldMenu = JSON.stringify(restaurant.menu);
  const oldBoardId = restaurant.boardId || '';
  const oldNearbyNutrition = restaurant.nearbyBoardNutrition;
  const offered = restaurant.orders.filter(order => order.status === 'offered')
    .map(order => [order, order.reward, order.benefitLevel]);
  restaurant.menu = normalizeMenu(selected?.menu || []);
  restaurant.boardId = selected?.id || '';
  restaurant.nearbyBoardNutrition = getMenuNutrition(candidates[0]?.menu || []);
  synchronizeOfferRewards(restaurant);
  menuChecks.set(restaurant, { access, boardIds, types, rewardInputs });
  return oldBoardId !== restaurant.boardId || oldMenu !== JSON.stringify(restaurant.menu) ||
    oldNearbyNutrition !== restaurant.nearbyBoardNutrition ||
    offered.some(([order, reward, benefit]) => order.reward !== reward || order.benefitLevel !== benefit);
}
function getMachine(player, block, placedByPlayer = false) {
  const id = locationId(block.dimension.id, block.location);
  let restaurant = getRestaurant(id);
  if (restaurant?.removing) return restaurant;
  if (!restaurant) {
    restaurant = createRestaurant({ id, name: defaultRestaurantName(player.name), ownerId: player.id, ownerName: player.name, dimensionId: block.dimension.id, location: block.location, menu: [], config: { deliveryRate: settings.deliveryRate, refreshMs: settings.refreshMs, orderMachineUpgradeBoardHunger: settings.orderMachineUpgradeBoardHunger } });
    restaurant.nameIsDefault = true;
    restaurant.staff = [];
    restaurant.pendingDishes = [];
    machineTiming.adopt(restaurant, orderTime());
    if (placedByPlayer) machineTiming.placed(restaurant);
    if (placedByPlayer) queueProgressEvent(restaurant, player.id, { type: 'order_machine_placed' });
    saveRestaurant(restaurant);
  } else if (placedByPlayer) {
    machineTiming.placed(restaurant);
    queueProgressEvent(restaurant, player.id, { type: 'order_machine_placed' });
    saveRestaurant(restaurant);
  }
  if (placedByPlayer) reconcileProgress(restaurant);
  if (syncMenu(restaurant)) saveRestaurant(restaurant);
  return restaurant;
}
function balance(player) { return settings.currencyItem ? countItem([containerOf(player)], settings.currencyItem) : coinBalance(player); }
/** @param {{ actions: any[] }} [receipt] */
function pay(player, value, receipt) {
  if (!settings.currencyItem) return payCoins(player, value, receipt);
  const plan = planExtraction([containerOf(player)], [{ typeId: settings.currencyItem, amount: value }]);
  const paid = applyExtraction(plan);
  if (paid && receipt) receipt.actions.push(...plan.actions);
  return paid;
}
function reward(player, value) {
  if (settings.currencyItem) giveItems(player, settings.currencyItem, value); else giveCoins(player, value);
}
function currencyLabel() { return settings.currencyItem || 'oTc 幣'; }
function currencyText() { return settings.currencyItem ? menuFoodText({ typeId: settings.currencyItem }) : tr('otc.currency'); }
function orderHeading(order) {
  return message(TIER_COLORS[order.tier] || '§f', tr(`order.ordertocook.name.type${order.tier}`), '§r ',
    tr(order.walkIn ? 'otc.order.walk_in' : order.type === 'delivery' ? (order.longDistance ? 'otc.order.long_delivery' : 'otc.order.delivery') : 'otc.order.dine_in'),
    ...(order.rush ? [' §c', tr('otc.order.rush'), '§r'] : []));
}
function orderBody(order) {
  const minutes = Math.ceil(orderRemainingMs(order, orderTime()) / 60000);
  return joinMessages([orderHeading(order), ...order.items.map(foodAmountText),
    tr('otc.order.reward', order.reward, currencyText()), tr('otc.order.remaining', minutes),
    ...(order.destination ? [tr('otc.order.destination', order.destination.x, order.destination.y, order.destination.z, order.destination.distance)] : [])]);
}
function reasonText(reason) {
  return tr(['expired', 'already_completed', 'already_packed', 'already_accepted', 'not_found', 'menu_nutrition', 'max_level', 'already_cancelled'].includes(reason) ? `otc.reason.${reason}` : 'otc.reason.unavailable', reason);
}
function parcelType(order) {
  const carrier = orderCarrier(order);
  return carrier === 'bag' ? 'ordertocook:takeout_bag' : carrier === 'plate' ? 'ordertocook:food_plate' : undefined;
}
function parcelDisplayType(order) {
  const type = parcelType(order);
  return type === 'ordertocook:food_plate' ? 'ordertocook:food_plate_display' : type;
}
function destinationLore(order) {
  return order.destination ? tr('otc.parcel.destination', order.destination.x, order.destination.z) : undefined;
}
function parcelFor(restaurant, order, typeId) {
  const carrierType = typeId || parcelType(order);
  if (!carrierType) throw new Error('餐點承載物資料無效。');
  const stack = new ItemStack(carrierType);
  // nameTag only accepts literal strings. Keep the native translated item name;
  // put the restaurant and carrier title in RawMessage lore for every viewer.
  const title = typeId === 'ordertocook:order' ? 'order' : order.type === 'delivery' ? 'delivery' : stack.typeId === 'ordertocook:takeout_bag' ? 'bag' : 'plate';
  stack.setDynamicProperty(ITEM_RESTAURANT, restaurant.id);
  stack.setDynamicProperty(ITEM_ORDER, order.id);
  if (order.proof) stack.setDynamicProperty(ITEM_PROOF, order.proof);
  if (['ordertocook:order', 'ordertocook:takeout_bag'].includes(stack.typeId)) {
    const name = alertCustomerName(order.customerName);
    if (name) stack.setDynamicProperty(ITEM_CUSTOMER_NAME, name);
  }
  if (stack.typeId === 'ordertocook:takeout_bag') stack.setDynamicProperty(ITEM_EXPIRY, order.expiresAt);
  if (order.expiresTick !== undefined) stack.setDynamicProperty(ITEM_EXPIRY_TICK, order.expiresTick);
  stack.setLore([tr(`otc.parcel.${title}`, restaurant.name), orderHeading(order), ...order.items.map(foodAmountText), tr('otc.parcel.reward', order.reward), ...(order.destination ? [destinationLore(order)] : []), PARCEL_USE_HINT]);
  return stack;
}
function itemOrder(stack) {
  if (!stack || !['ordertocook:order', 'ordertocook:takeout_bag', 'ordertocook:food_plate'].includes(stack.typeId)) return undefined;
  const restaurant = getRestaurant(stack.getDynamicProperty(ITEM_RESTAURANT));
  const order = restaurant?.orders.find(entry => entry.id === stack.getDynamicProperty(ITEM_ORDER));
  if (!restaurant || !order) return undefined;
  return { restaurant, order, proof: stack.getDynamicProperty(ITEM_PROOF) };
}
function removeTickets(player, orderId) {
  const container = containerOf(player);
  if (!container) return;
  for (let slot = 0; slot < container.size; slot++) {
    const stack = container.getItem(slot);
    if (stack?.typeId === 'ordertocook:order' && stack.getDynamicProperty(ITEM_ORDER) === orderId) container.setItem(slot, undefined);
  }
}

async function machineForm(player, block) {
  const restaurant = getMachine(player, block);
  if (restaurant.removing) { notify(player, tr('otc.machine.removing')); return; }
  if (!canManage(player, restaurant)) { notify(player, tr('otc.machine.owner', restaurant.ownerName)); return; }
  expireOrders(restaurant, orderTime());
  saveRestaurant(restaurant);
  const available = restaurant.orders.filter(order => order.status === 'offered');
  const candidates = available.filter(order => !order.walkIn).slice(0, 5);
  const otherOffers = available.filter(order => !candidates.includes(order));
  const next = Math.ceil(machineTiming.remaining(restaurant) / 20);
  const benefitLevel = getEffectiveBenefitLevel(restaurant);
  const selection = await chooseScreen(player, 'machine', restaurant.name,
    message(restaurant.active ? tr('otc.screen.machine.time', Math.floor(next / 60), String(next % 60).padStart(2, '0')) : tr('otc.screen.machine.paused'), '\n',
      tr(candidates.length ? 'otc.screen.machine.choose' : restaurant.active ? 'otc.screen.machine.wait' : 'otc.screen.machine.open_to_start')),
    [...Array.from({ length: 5 }, (_, slot) => {
      const order = candidates[slot];
      return order ? { label: `${TIER_COLORS[order.tier] || '§f'}${slot + 1}`, icon: 'textures/ordertocook/item/order' } : '';
    }), restaurant.level < 8 ? tr('otc.screen.machine.upgrade') : '',
    tr(restaurant.active ? 'otc.screen.machine.rest' : 'otc.screen.machine.open'), tr('otc.screen.machine.rank'),
    tr('otc.screen.machine.rename'), tr('otc.screen.machine.more'), tr('otc.ui.close'),
    message(tr('otc.screen.machine.level', restaurant.level), ...(benefitLevel < restaurant.level
      ? ['\n§c', tr('otc.screen.machine.effective', benefitLevel), '§r'] : []))]);
  if (selection === undefined || !validRestaurant(player, restaurant, block)) return;
  if (selection < 5) {
    const order = candidates[selection];
    if (order) await offeredOrderForm(player, block, restaurant, order);
  } else if (selection === 5 && restaurant.level < 8) await upgradeForm(player, block, restaurant);
  else if (selection === 6) {
    if (!restaurant.active && !nearbyStations(restaurant.dimensionId, restaurant.location, 24, 'ordertocook:chair', { shape: 'cylinder', halfHeight: 8 }).length) {
      player.onScreenDisplay.setActionBar(message('§c', tr('otc.machine.no_chair')));
      return;
    }
    restaurant.active = !restaurant.active;
    // Java preserves progress across open/close, clears only machine offers
    // when closing, and does not award a free round on the first opening.
    if (!restaurant.active) {
      for (const order of restaurant.orders) {
        if (order.status === 'offered' && !order.walkIn) cancelOrder(restaurant, order.id, orderTime());
      }
    }
    saveRestaurant(restaurant);
    syncPrinter(restaurant, block);
  } else if (selection === 7) await leaderboardForm(player);
  else if (selection === 8) {
    if (restaurant.ownerId !== player.id && !isAdmin(player)) { notify(player, tr('otc.screen.machine.rename_owner')); return; }
    await renameForm(player, block, restaurant);
  } else if (selection === 9) {
    const working = restaurant.orders.filter(order => ['accepted', 'packed'].includes(order.status));
    const actions = [
      { label: message(tr('otc.order.working'), ` (${working.length})`), run: () => orderList(player, block, restaurant) },
      { label: tr('otc.machine.shop'), run: () => shopForm(player, block, restaurant) },
      { label: tr('otc.machine.settings'), run: () => settingsForm(player, block, restaurant) },
      { label: tr('otc.machine.progress'), run: () => progressForm(player) },
      { label: tr('otc.machine.guide'), run: () => guideForm(player) },
      { label: tr('otc.machine.shop_type'), run: () => shopTypeForm(player, block, restaurant) },
    ];
    if (otherOffers.length) actions.unshift({ label: message(tr('otc.order.offers'), ` (${otherOffers.length})`), run: async () => {
      const index = await choose(player, tr('otc.order.offers'), tr('otc.order.accept_hint'), otherOffers.map(orderHeading));
      if (index !== undefined && otherOffers[index] && validRestaurant(player, restaurant, block)) {
        await offeredOrderForm(player, block, restaurant, otherOffers[index]);
      }
    } });
    const more = await choose(player, tr('otc.screen.machine.more'), message(
      tr('otc.machine.summary', restaurant.menu.length, getMenuNutrition(restaurant), getNearbyBoardNutrition(restaurant), restaurant.stats.completed, restaurant.stats.earnings, available.length, working.length, next, balance(player), currencyText()),
      '\n', tr('otc.machine.shop_type_line', shopTypeText(restaurant))), actions.map(({ label }) => label));
    if (more !== undefined && actions[more] && validRestaurant(player, restaurant, block)) await actions[more].run();
  }
}

/** Names the chosen restaurant type and how much of the bound menu it covers. */
function shopTypeText(restaurant) {
  const type = normalizeShopType(restaurant.shopType);
  if (!type) return tr('otc.shop_type.none');
  const names = [...type.kinds.map(id => tr(`otc.shop_type.kind.${id}`)), ...type.addons.map(id => tr(`otc.shop_type.addon.${id}`))];
  const fit = shopOrderPool(restaurant.menu, type);
  return message(joinMessages(names, '、'), ' · ', tr('otc.shop_type.match', fit.matched, restaurant.menu.length),
    ...(fit.fallback ? ['\n', tr('otc.shop_type.fallback')] : []));
}
async function shopTypeForm(player, block, restaurant) {
  const owner = () => restaurant.ownerId === player.id || isAdmin(player);
  if (!owner()) { notify(player, tr('otc.shop_type.owner_only')); return; }
  const selection = await choose(player, tr('otc.shop_type.title'), message(tr('otc.shop_type.hint'), '\n\n', tr('otc.machine.shop_type_line', shopTypeText(restaurant))),
    [tr('otc.shop_type.by_kind'), tr('otc.shop_type.by_addon'), tr('otc.shop_type.clear'), tr('otc.ui.close')]);
  if (selection === undefined || selection === 3 || !validRestaurant(player, restaurant, block) || !owner()) return;
  const current = normalizeShopType(restaurant.shopType) || { kinds: [], addons: [] };
  let next;
  if (selection !== 2) {
    const axis = selection === 0 ? 'kinds' : 'addons';
    const ids = axis === 'kinds' ? SHOP_KINDS : SHOP_ADDONS.map(addon => addon.id);
    const counts = shopTypeCounts(restaurant.menu)[axis];
    const picked = await chooseMany(player, tr(selection === 0 ? 'otc.shop_type.by_kind' : 'otc.shop_type.by_addon'), ids.map(id => ({
      label: message(tr(`otc.shop_type.${axis === 'kinds' ? 'kind' : 'addon'}.${id}`), ' ', tr('otc.shop_type.count', counts[id])),
      selected: current[axis].includes(id)
    })));
    if (!picked || !validRestaurant(player, restaurant, block) || !owner()) return;
    // The other axis may have changed while this form was open; keep its saved value.
    const latest = normalizeShopType(restaurant.shopType) || { kinds: [], addons: [] };
    next = normalizeShopType({ ...latest, [axis]: ids.filter((_, index) => picked[index]) });
  }
  if (next) restaurant.shopType = next; else delete restaurant.shopType;
  saveRestaurant(restaurant);
  notify(player, tr('otc.shop_type.saved', shopTypeText(restaurant)));
}

async function offeredOrderForm(player, block, restaurant, order) {
  const accepted = await choose(player, tr('otc.order.details'), orderBody(order), [tr('otc.order.accept'), tr('otc.ui.back')]);
  if (accepted === 0 && validRestaurant(player, restaurant, block)) acceptWithTicket(player, restaurant, order);
}

async function orderList(player, block, restaurant) {
  const choices = restaurant.orders.filter(order => ['accepted', 'packed'].includes(order.status));
  if (!choices.length) { notify(player, tr('otc.order.no_working')); return; }
  const selected = await choose(player, tr('otc.order.working'), tr('otc.order.accept_hint'), choices.map(order =>
    message(orderHeading(order), '\n', tr('otc.order.list_reward', order.reward), ' · ', order.status === 'packed' ? tr('otc.order.ready') : tr('otc.order.dishes', order.items.length))));
  if (selected === undefined || !validRestaurant(player, restaurant, block)) return;
  const order = choices[selected];
  if (order) {
    const action = await choose(player, tr('otc.order.details'), message(orderBody(order), '\n', tr(order.status === 'packed' ? 'otc.order.status_ready' : 'otc.order.status_accepted')), [tr('otc.order.reprint'), tr('otc.order.cancel'), tr('otc.ui.back')]);
    if (action === undefined || !validRestaurant(player, restaurant, block)) return;
    if (action === 0 && liveStatus.has(order.status)) {
      const slot = freeSlot(containerOf(player));
      if (slot < 0) { notify(player, tr('otc.order.free_slot')); return; }
      removeTickets(player, order.id);
      giveStack(player, parcelFor(restaurant, order, 'ordertocook:order'));
    } else if (action === 1) {
      const confirm = await choose(player, tr('otc.order.cancel'), tr('otc.order.cancel_hint'), [tr('otc.order.keep'), tr('otc.order.confirm_cancel')]);
      if (confirm !== 1 || !validRestaurant(player, restaurant, block)) return;
      const result = cancelOrder(restaurant, order.id, orderTime());
      saveRestaurant(restaurant);
      if (result.ok) { entities.cleanupOrder(order.id, true); removeTickets(player, order.id); notify(player, tr('otc.order.cancelled')); }
      else notify(player, reasonText(result.reason));
    }
  }
}

function acceptWithTicket(player, restaurant, order) {
  if (getRestaurant(restaurant.id) !== restaurant || !canManage(player, restaurant) || loadedBlock(restaurant)?.typeId !== 'ordertocook:order_machine') {
    notify(player, tr('otc.order.restaurant_changed')); return;
  }
  if (freeSlot(containerOf(player)) < 0) { notify(player, tr('otc.order.ticket_slot')); return; }
  // Ordinary machine diners can use the upstream standing fallback. Only
  // independently arriving walk-ins require a restaurant chair to accept.
  if (order.walkIn && order.type === 'dine_in' && !nearbyStations(restaurant.dimensionId, restaurant.location, 24, 'ordertocook:chair', { shape: 'cylinder', halfHeight: 8 }).length) {
    notify(player, tr('otc.order.chair_required')); return;
  }
  const result = acceptOrder(restaurant, order.id, orderTime());
  saveRestaurant(restaurant);
  if (!result.ok) { notify(player, reasonText(result.reason)); return; }
  syncPrinter(restaurant);
  giveStack(player, parcelFor(restaurant, order, 'ordertocook:order'));
  const customer = entities.spawnCustomer(restaurant, order);
  if (order.walkIn && customer) playEffects(customer.dimension,
    [{ sound: 'random.orb', location: customer.location, volume: 1, pitch: 1 }], MolangVariableMap);
  notify(player, tr('otc.order.accepted'));
}

async function upgradeForm(player, block, restaurant) {
  if (syncMenu(restaurant)) saveRestaurant(restaurant);
  const quote = getUpgradeQuote(restaurant);
  if (quote.reason === 'max_level') { notify(player, reasonText(quote.reason)); return; }
  const choice = await choose(player, `升級至 Lv.${quote.nextLevel}`, `費用 ${quote.cost} ${currencyLabel()}\n附近單牌營養要求 ${quote.requiredNutrition} · 範圍內最高 ${quote.currentNutrition}\n每種菜只按一份計算，堆疊數量不會增加菜單營養。`, ['升級', '返回']);
  if (choice !== 0 || !validRestaurant(player, restaurant, block)) return;
  if (syncMenu(restaurant)) saveRestaurant(restaurant);
  const current = getUpgradeQuote(restaurant);
  if (!current.ok) { notify(player, reasonText(current.reason)); return; }
  if (!pay(player, current.cost)) { notify(player, '貨幣不足，或背包放不下找零；請空出幾格。'); return; }
  try {
    const result = upgradeRestaurant(restaurant);
    if (!result.ok) { reward(player, current.cost); notify(player, reasonText(result.reason)); return; }
    if (restaurant.level === 8) queueProgressEvent(restaurant, player.id, { type: 'restaurant_upgraded', level: 8 });
    saveRestaurant(restaurant);
  } catch (error) {
    reward(player, current.cost);
    throw error;
  }
  playAt(block, 'order_refresh', 1, 1.2);
  notify(player, `餐廳已升至 Lv.${restaurant.level}。`);
  reconcileProgress(restaurant);
}

async function shopForm(player, block, restaurant) {
  const selection = await choose(player, '設備商店', `隨身餘額：${balance(player)} ${currencyLabel()}\n基岩版提供基本设备合成及此商店作為取得途徑。`, SHOP.map(([id, price]) => `${blockNames[id] || id}\n${price} ${currencyLabel()}`));
  if (selection === undefined || !validRestaurant(player, restaurant, block)) return;
  const [id, price] = SHOP[selection];
  if (!pay(player, price)) { notify(player, '貨幣不足，或背包放不下找零；請空出幾格。'); return; }
  giveItems(player, `${PREFIX}${id}`, 1);
  notify(player, `已購入 ${blockNames[id] || id}。`);
}

async function settingsForm(player, block, restaurant) {
  const selection = await choose(player, '餐廳設定', `店主 ${restaurant.ownerName}\n員工 ${restaurant.staff?.length || 0} 人\n拆除後的打單機物品會保留名稱、店主、員工、等級與統計；放置後保持暫停營業，訂單不會搬移。`, ['更改餐廳名稱', '加入在線員工', '移除員工', '返回']);
  if (selection === undefined || !validRestaurant(player, restaurant, block)) return;
  if ((selection === 1 || selection === 2) && restaurant.ownerId !== player.id && !isAdmin(player)) { notify(player, '只有店主可以加入或移除員工。'); return; }
  if (selection === 0) {
    if (restaurant.ownerId !== player.id && !isAdmin(player)) { notify(player, '只有店主可以更改餐廳名稱。'); return; }
    await renameForm(player, block, restaurant);
  } else if (selection === 1) {
    const players = world.getAllPlayers().filter(other => other.id !== restaurant.ownerId && !restaurant.staff?.includes(other.id));
    if (!players.length) { notify(player, '沒有可加入的在線玩家。'); return; }
    const index = await choose(player, '加入員工', '員工可共同接單、管理菜單及廚房。', players.map(other => other.name));
    if (index !== undefined && validRestaurant(player, restaurant, block) && (restaurant.ownerId === player.id || isAdmin(player))) { restaurant.staff ||= []; if (!restaurant.staff.includes(players[index].id)) restaurant.staff.push(players[index].id); saveRestaurant(restaurant); }
  } else if (selection === 2) {
    const ids = restaurant.staff || [];
    if (!ids.length) return;
    const index = await choose(player, '移除員工', '', ids.map(id => world.getAllPlayers().find(p => p.id === id)?.name || id));
    if (index !== undefined && validRestaurant(player, restaurant, block) && (restaurant.ownerId === player.id || isAdmin(player))) { restaurant.staff = (restaurant.staff || []).filter(id => id !== ids[index]); saveRestaurant(restaurant); }
  }
}

async function renameForm(player, block, restaurant) {
  const valid = () => validRestaurant(player, restaurant, block) &&
    locationId(block.dimension.id, block.location) === restaurant.id &&
    (restaurant.ownerId === player.id || isAdmin(player));
  if (!valid()) return;
  const quote = { name: restaurant.name, marker: restaurant.nameIsDefault,
    ownerId: restaurant.ownerId, ownerName: restaurant.ownerName,
    currencyItem: settings.currencyItem, cost: restaurantNameIsDefault(restaurant) ? 0 : 1 };
  const value = await textInput(player, '餐廳名稱',
    `最多 32 字；留空清除自訂名稱。\n本次${quote.cost ? `費用 1 ${currencyLabel()}` : '免費'}；目前有自訂名稱時，確認相同名稱或清除也會收費。`, restaurant.name);
  if (value === undefined) return;
  if (!valid() || restaurant.name !== quote.name || restaurant.nameIsDefault !== quote.marker ||
      restaurant.ownerId !== quote.ownerId || restaurant.ownerName !== quote.ownerName ||
      settings.currencyItem !== quote.currencyItem || (restaurantNameIsDefault(restaurant) ? 0 : 1) !== quote.cost) {
    notify(player, '餐廳狀態、權限或貨幣已改變，沒有收費；請重新開啟設定。'); return;
  }
  const name = sanitizeRestaurantName(value);
  if (name === undefined) { notify(player, '餐廳名稱資料無效，沒有收費。'); return; }
  // No await between validation, payment and canonical save. Receipts retain
  // complete native ItemStacks, not reconstructed denominations or item JSON.
  const receipt = { actions: [] };
  if (quote.cost && !pay(player, quote.cost, receipt)) {
    notify(player, '貨幣不足，或背包放不下找零；請空出幾格。'); return;
  }
  try {
    restaurant.name = name || defaultRestaurantName(restaurant.ownerName);
    restaurant.nameIsDefault = name === '';
    saveRestaurant(restaurant);
  } catch (error) {
    // saveRestaurant restores its canonical snapshot. Never save the detached
    // failed object again. Native inventory + world records are not atomic.
    for (const action of receipt.actions.reverse()) {
      try { restoreExtraction({ actions: [action] }); }
      catch (rollbackError) { console.warn(`[OrderToCook] Rename payment rollback failed: ${rollbackError}`); }
    }
    throw error;
  }
  notify(player, `餐廳名稱已${name ? '更新' : '清除'}。`);
}

async function leaderboardForm(player) {
  updateProgressRankings([player]);
  const columns = ['name', 'owner', 'level', 'completed', 'profit', 'distance', 'walk_in'];
  const ranking = restaurants().sort((a, b) => b.stats.earnings - a.stats.earnings);
  const medal = new Map(ranking.slice(0, 3).map(({ id }, index) =>
    [id, guiTexture(`medal_${['1st', '2nd', '3rd'][index]}`)]));
  const pageSize = 7;
  let column = 4, ascending = false, page = 0;
  while (player.isValid) {
    const rows = ranking.map(({ id, name, ownerName, level, stats }) => ({
      id, values: [name, ownerName, level, stats.completed, stats.earnings, stats.maxDeliveryDistance, stats.walkIn], stats
    }));
    rows.sort((a, b) => {
      const left = a.values[column], right = b.values[column];
      const result = typeof left === 'string' ? left.toLowerCase().localeCompare(String(right).toLowerCase()) : Number(left) - Number(right);
      return ascending ? result : -result;
    });
    const start = page * pageSize;
    const selection = await chooseScreen(player, 'ranking', tr('otc.screen.ranking.title'),
      rows.length ? '' : tr('otc.screen.ranking.empty'),
      [...columns.map((key, index) => message(tr(`otc.screen.ranking.${key}`), index === column ? (ascending ? ' ↑' : ' ↓') : '')),
        ...Array.from({ length: pageSize }, (_, index) => {
          const row = rows[start + index];
          if (!row) return Array(8).fill('');
          const { stats, values } = row;
          return [{ label: String(start + index + 1), icon: medal.get(row.id) },
            values[0], values[1], String(values[2]), `${stats.completed} (${stats.delivery})`,
            `${stats.earnings} (${stats.deliveryEarnings})`, String(values[5]), String(values[6])];
        }).flat(),
        page > 0 ? tr('otc.screen.previous') : '', start + pageSize < rows.length ? tr('otc.screen.next') : '', tr('otc.ui.close')]);
    if (selection === undefined || selection === 65) return;
    if (selection < columns.length) {
      ascending = selection === column && !ascending;
      column = selection;
      page = 0;
    } else if (selection === 63 && page > 0) page--;
    else if (selection === 64 && start + pageSize < rows.length) page++;
    else if (selection >= 7 && selection < 63 && (selection - 7) % 8 === 0) {
      const row = rows[start + Math.floor((selection - 7) / 8)];
      if (row) await choose(player, String(row.values[0]), tr('otc.screen.ranking.long_distance', row.stats.longDistance), [tr('otc.ui.back')]);
    }
  }
}

async function boardForm(player, block) {
  const station = getStation(block);
  if (!station.initialized) { station.menu = DEFAULT_MENU.map(food => ({ ...food })); station.initialized = true; saveStation(station); }
  // Java opens BoardScreen first; templates are added from its inventory view.
  // Holding food must not silently edit the menu instead of opening the UI.
  const pageSize = 24;
  const sortModes = ['nutrition', 'id', 'recent'];
  const byId = (a, b) => a.typeId.localeCompare(b.typeId);
  let page = 0, sortMode = 0, editing = false;
  while (validStationAction(player, block, station)) {
    const menu = [...station.menu];
    if (sortMode === 0) menu.sort((a, b) => b.nutrition - a.nutrition || byId(a, b));
    if (sortMode === 1) menu.sort((a, b) => byId(a, b) || b.nutrition - a.nutrition);
    if (sortMode === 2) menu.reverse();
    page = Math.min(page, Math.max(0, Math.ceil(menu.length / pageSize) - 1));
    const start = page * pageSize;
    const cells = menu.slice(start, start + pageSize);
    const selection = await chooseScreen(player, 'board', tr('otc.menu.title'),
      tr('otc.screen.board.total', getMenuNutrition(station.menu)),
      [...Array.from({ length: pageSize }, (_, index) => {
        const food = cells[index];
        return food ? message(menuFoodText(food), ` · ${food.nutrition}`) : '';
      }),
        { label: tr(editing ? 'otc.screen.board.edit_on' : 'otc.screen.board.edit_off'), icon: guiTexture('board_tab') },
        editing ? tr(`otc.screen.board.sort_${sortModes[sortMode]}`) : '',
        editing ? tr('otc.screen.board.add') : '', page > 0 ? tr('otc.screen.previous') : '',
        start + pageSize < menu.length ? tr('otc.screen.next') : '', tr('otc.ui.close')]);
    if (selection === undefined || selection === 29 || !validStationAction(player, block, station)) return;
    if (selection === 24) editing = !editing;
    else if (selection === 25 && editing) { sortMode = (sortMode + 1) % sortModes.length; page = 0; }
    else if (selection === 26 && editing) await addBoardFoodForm(player, block, station);
    else if (selection === 27 && page > 0) page--;
    else if (selection === 28 && start + pageSize < menu.length) page++;
    else if (selection < pageSize && cells[selection]) {
      const food = cells[selection];
      const button = editing ? { label: tr('otc.screen.board.remove'), icon: guiTexture('board_delete') } : tr('otc.ui.back');
      const action = await choose(player, menuFoodText(food), tr('otc.food.nutrition', food.nutrition),
        editing ? [button, tr('otc.ui.back')] : [button]);
      if (editing && action === 0 && validStationAction(player, block, station)) {
        const result = removeMenuFood(station, food.typeId, food.foodIdentity);
        if (result.ok) saveStation(station);
      }
    }
  }
}

async function addBoardFoodForm(player, block, station) {
  const inventory = containerOf(player);
  const available = new Map();
  for (let slot = 0; slot < inventory.size; slot++) {
    const stack = inventory.getItem(slot);
    const food = foodFromStack(stack);
    if (food && !station.menu.some(item => menuFoodsOverlap(item, food))) {
      const key = menuFoodKey(food);
      if (!available.has(key)) available.set(key, { food, slot, typeId: stack.typeId, snapshot: inspectSenluoFood(stack) });
    }
  }
  const options = [...available.values()];
  if (!options.length) { notify(player, tr('otc.menu.no_food')); return; }
  const index = await choose(player, tr('otc.menu.add_title'), tr('otc.menu.add_hint'), options.map(({ food }) =>
    message(menuFoodText(food), ...(food.servingKind === 'drink' ? [' · ', tr('otc.food.drink')] : []), ' · ', tr('otc.food.nutrition', food.nutrition))));
  if (index === undefined || !validStationAction(player, block, station)) return;
  const selected = options[index];
  const stack = selected && inventory.getItem(selected.slot);
  const current = stack && foodFromStack(stack);
  if (!selected || !current || stack.typeId !== selected.typeId || menuFoodKey(current) !== menuFoodKey(selected.food) ||
      current.nutrition !== selected.food.nutrition || current.label !== selected.food.label ||
      current.servingKind !== selected.food.servingKind ||
      JSON.stringify(current.aliases) !== JSON.stringify(selected.food.aliases) ||
      !matchesSenluoFoodSnapshot(stack, selected.snapshot)) {
    notify(player, tr('otc.menu.food_changed')); return;
  }
  const result = addMenuFood(station, selected.food);
  if (result.ok) saveStation(station);
  else notify(player, tr(`otc.menu.${result.reason}`));
}

function shelfInput(player, block) {
  const plates = block.typeId === 'ordertocook:plate_shelf';
  const typeId = plates ? 'ordertocook:clean_plate' : 'minecraft:leather';
  const maximum = plates ? 18 : 10;
  // Java: plate shelf falls back to the offhand only when the main hand is empty;
  // packaging shelf falls back whenever the main hand is not leather.
  let source = 'main';
  let supply = heldItem(player);
  if (plates ? !supply : supply?.typeId !== typeId) { supply = offhandItem(player); source = 'offhand'; }
  return supply?.typeId === typeId ? { plates, typeId, maximum, source } : undefined;
}

function shelfInteract(player, block) {
  const input = shelfInput(player, block);
  if (!input) return;
  const { plates, typeId, maximum, source } = input;
  const station = getStation(block);
  if (station.supplies >= maximum) return;
  if (player.getGameMode() !== GameMode.Creative) {
    const consumed = source === 'offhand' ? consumeOffhand(player, typeId, 1) : consumeHeld(player, typeId, 1);
    if (!consumed) return;
  }
  station.supplies += 1;
  saveStation(station);
  setBlockState(block, plates ? 'ordertocook:plates' : 'ordertocook:papers', station.supplies);
  playAt(block, plates ? 'plate_place' : 'bag_place', plates ? 0.75 : 1, plates ? 0.95 + Math.random() * 0.1 : 1);
}

function ingredientContainers(player, block) {
  const fridges = nearbyStations(block.dimension.id, block.location, 24, 'ordertocook:refrigerator').filter(station => canUseStation(player, station));
  return [...fridges.map(station => appliances.getStorage(station)).filter(Boolean), containerOf(player)].filter(Boolean);
}

async function countertopForm(player, block) {
  const restaurant = nearestRestaurant(block);
  if (!restaurant || !canManage(player, restaurant)) { notify(player, tr('otc.counter.machine_required')); return; }
  expireOrders(restaurant, orderTime());
  saveRestaurant(restaurant);
  const chooseCarrier = !!player.isSneaking;
  if (heldItem(player)?.typeId === 'ordertocook:order') {
    const linked = itemOrder(heldItem(player));
    if (!linked || linked.restaurant !== restaurant || linked.order.status !== 'accepted' ||
        linked.proof !== linked.order.proof || orderRemainingMs(linked.order, orderTime()) <= 0) {
      notify(player, tr('otc.counter.invalid_ticket')); return;
    }
    return chooseCarrier && linked.order.type === 'dine_in'
      ? takeoutOrderForm(player, block, restaurant, linked.order, true, linked)
      : prepareOrderAtCountertop(player, block, restaurant, linked.order);
  }
  const orders = restaurant.orders.filter(order => order.status === 'accepted');
  if (!orders.length) { notify(player, tr('otc.counter.no_orders')); return; }
  const ingredients = ingredientContainers(player, block);
  const outputBlocked = !block.above()?.isAir;
  const labels = orders.map(order => {
    const plan = planExtraction(ingredients, order.items);
    const shelfId = order.type === 'delivery' ? 'ordertocook:shelf' : 'ordertocook:plate_shelf';
    const supplies = (order.type === 'delivery' && !settings.countertopConsumeLeather) || nearbyStations(block.dimension.id, block.location, 5, shelfId, { shape: 'cube' })
      .some(station => station.supplies > 0 && canUseStation(player, station));
    const problems = [];
    if (outputBlocked && order.type !== 'delivery' && !chooseCarrier) problems.push(tr('otc.counter.blocked'));
    if (!supplies) problems.push(tr(order.type === 'delivery' ? 'otc.counter.no_packaging' : 'otc.counter.no_plate'));
    if (!plan.ok) problems.push(plan.missingFoods.length ? tr('otc.counter.missing', joinMessages(plan.missingFoods.map(foodAmountText), ', ')) : tr('otc.counter.unreadable'));
    const dishes = joinMessages(order.items.map(foodAmountText), ', ');
    return message(orderHeading(order), '\n', dishes, '\n', problems.length ? joinMessages(problems, '; ') : tr('otc.counter.ready'), ' · ',
      tr(order.type === 'delivery' ? 'otc.counter.bag' : chooseCarrier ? 'otc.counter.choose_carrier' : 'otc.counter.plate'));
  });
  const index = await choose(player, tr('otc.counter.title'), tr('otc.counter.hint'), labels);
  if (index === undefined || !nearBlock(player, block) || block.typeId !== 'ordertocook:countertop' || !canManage(player, restaurant)) return;
  const order = orders[index];
  if (!order) return;
  return takeoutOrderForm(player, block, restaurant, order, chooseCarrier);
}

async function takeoutOrderForm(player, block, restaurant, order, chooseCarrier, ticket = undefined) {
  const canPack = order.type === 'delivery' || chooseCarrier;
  const canPlate = order.type === 'dine_in';
  const valid = () => nearBlock(player, block) && block.typeId === 'ordertocook:countertop' &&
    nearestRestaurant(block) === restaurant && canManage(player, restaurant) && restaurant.orders.includes(order) &&
    order.status === 'accepted' && orderRemainingMs(order, orderTime()) > 0;
  while (valid()) {
    const plan = planExtraction(ingredientContainers(player, block), order.items);
    const selection = await chooseScreen(player, 'takeout', tr('otc.counter.title'), orderHeading(order),
      [canPack ? tr('otc.counter.bag') : '', canPlate ? tr('otc.counter.plate') : '',
        { label: tr('otc.screen.takeout.query'), icon: guiTexture(plan.ok ? 'takeout_query_ready' : 'takeout_query_missing') },
        tr('otc.ui.back'), ...Array.from({ length: 12 }, (_, slot) => {
          const food = order.items[slot];
          return food ? `×${food.amount}` : '';
        })]);
    if (selection === undefined || selection === 3 || !valid()) return;
    if (ticket) {
      const stack = heldItem(player);
      const linked = itemOrder(stack);
      if (stack?.typeId !== 'ordertocook:order' || linked?.restaurant !== restaurant || linked?.order !== order ||
          linked.proof !== ticket.proof || linked.proof !== order.proof) {
        notify(player, tr('otc.counter.ticket_changed')); return;
      }
    }
    if (selection === 2) {
      const current = planExtraction(ingredientContainers(player, block), order.items);
      const status = current.ok ? tr('otc.counter.ready') : current.missingFoods.length
        ? tr('otc.counter.missing', joinMessages(current.missingFoods.map(foodAmountText), ', ')) : tr('otc.counter.unreadable');
      await choose(player, tr('otc.screen.takeout.query'), message(orderBody(order), '\n', status, '\n',
        tr(settings.countertopConsumeLeather ? 'otc.counter.carrier_leather' : 'otc.counter.carrier_free')), [tr('otc.ui.back')]);
    } else if (selection === 0 && canPack) return prepareOrderAtCountertop(player, block, restaurant, order, 'bag');
    else if (selection === 1 && canPlate) return prepareOrderAtCountertop(player, block, restaurant, order, 'plate');
  }
}

function prepareOrderAtCountertop(player, block, restaurant, order, carrier = undefined) {
  if (!nearBlock(player, block) || block.typeId !== 'ordertocook:countertop' || !canManage(player, restaurant) || getRestaurant(restaurant.id) !== restaurant || loadedBlock(restaurant)?.typeId !== 'ordertocook:order_machine' || nearestRestaurant(block)?.id !== restaurant.id) return;
  if (!restaurant.orders.includes(order)) return;
  const selected = orderCarrier({ ...order, carrier });
  if (!selected) { notify(player, tr('otc.counter.invalid_carrier')); return; }
  const bag = selected === 'bag';
  if (order.status !== 'accepted' || orderRemainingMs(order, orderTime()) <= 0) { notify(player, tr('otc.counter.order_changed')); return; }
  const output = block.above();
  if (!output || (!bag && !output.isAir)) { notify(player, tr('otc.counter.clear_output')); return; }
  const dropBag = bag && !output.isAir;
  const dropPosition = { x: block.location.x + 0.5, y: block.location.y + 1.2, z: block.location.z + 0.5 };
  const shelfId = bag ? 'ordertocook:shelf' : 'ordertocook:plate_shelf';
  // Java RestaurantSupplyCompatApi scans each axis from -5 through +5.
  // Read the current global setting here, after any awaited picker/carrier form.
  // Disabled leather bypasses shelf discovery and every supply transaction.
  const needsSupply = !bag || settings.countertopConsumeLeather;
  const supply = needsSupply ? nearbyStations(block.dimension.id, block.location, 5, shelfId, { shape: 'cube' }).find(station => station.supplies > 0 && canUseStation(player, station)) : undefined;
  if (needsSupply && !supply) { notify(player, tr(bag ? 'otc.counter.shelf_required' : 'otc.counter.plate_shelf_required')); return; }
  const plan = planExtraction(ingredientContainers(player, block), order.items);
  if (!plan.ok) {
    const reasons = plan.missingFoods.length ? plan.missingFoods.map(foodAmountText) : [tr('otc.counter.food_unreadable')];
    notify(player, tr('otc.counter.missing_details', joinMessages(reasons))); return;
  }
  // All inventory/currency/state changes below are synchronous: another form
  // callback cannot interleave between the preflight and this commit.
  const before = JSON.stringify(restaurant);
  const supplyBefore = supply?.supplies;
  if (!applyExtraction(plan)) { notify(player, tr('otc.counter.food_changed')); return; }
  let dropped, placedDisplay = false;
  try {
    const result = packOrder(restaurant, order.id, orderTime(), selected);
    if (!result.ok) throw new Error(result.reason);
    order.proof = `${restaurant.orderSequence.toString(36)}-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;
    order.outputLocation = dropBag ? dropPosition : { ...output.location };
    order.platedVariant = Math.floor(Math.random() * 10);
    if (supply) { supply.supplies--; saveStation(supply); }
    saveRestaurant(restaurant);
    if (dropBag) {
      // Java PACK preserves an occupied output and drops the same full bag.
      dropped = block.dimension.spawnItem(parcelFor(restaurant, order), dropPosition);
      dropped.clearVelocity();
      dropped.applyImpulse({ x: 0, y: 0.2, z: 0 });
    } else {
      placedDisplay = true;
      output.setPermutation(BlockPermutation.resolve(bag ? 'ordertocook:takeout_bag' : 'ordertocook:food_plate_display'));
      const display = getStation(output);
      Object.assign(display, { restaurantId: restaurant.id, orderId: order.id, proof: order.proof, ownerId: restaurant.ownerId, nativeParcel: true });
      saveStation(display);
      parcelInventory(output, display).setItem(0, parcelFor(restaurant, order));
      if (!bag) setBlockState(output, 'ordertocook:stage', order.platedVariant * 4 + 1);
    }
    if (supply) {
      const supplyBlock = loadedBlock(supply);
      if (supplyBlock) setBlockState(supplyBlock, bag ? 'ordertocook:papers' : 'ordertocook:plates', supply.supplies);
    }
    removeTickets(player, order.id);
    if (!bag) playAt(block, 'food_plate_place', 0.9);
    playEffects(output.dimension, freshMealEffects(output.location), MolangVariableMap);
    notify(player, tr(dropBag ? 'otc.counter.dropped' : 'otc.counter.prepared'));
  } catch (error) {
    if (dropped?.isValid) dropped.remove();
    restoreExtraction(plan);
    if (supply) { supply.supplies = supplyBefore; saveStation(supply); }
    saveRestaurant(JSON.parse(before));
    if (placedDisplay && isParcelDisplay(output)) {
      containerOf(output)?.setItem(0, undefined);
      output.setType('minecraft:air');
    }
    const display = placedDisplay && findStation(output);
    if (display) deleteStation(display);
    throw error;
  }
  if (!dropBag && bag) syncBag(output, findStation(output), true);
}

function isParcelDisplay(block) {
  return ['ordertocook:takeout_bag', 'ordertocook:food_plate_display'].includes(block?.typeId);
}

// Only pre-native displays lack a physical carrier. This one-time adoption
// cannot recover annotations already discarded by the former implementation.
function legacyDisplayStack(station) {
  const restaurant = getRestaurant(station.restaurantId);
  const order = restaurant?.orders.find(entry => entry.id === station.orderId);
  if (!order || order.status !== 'packed' || station.proof !== order.proof || station.typeId !== parcelDisplayType(order)) return undefined;
  return parcelFor(restaurant, order);
}

function parcelInventory(block, station) {
  const inventory = containerOf(block);
  if (!inventory?.isValid || inventory.size !== 1) throw new Error('餐點原生儲存格尚未就緒，請保留展示稍後再試。');
  if (!station.nativeParcel) {
    const stored = inventory.getItem(0);
    const stack = stored || legacyDisplayStack(station);
    // Commit ownership before adding cargo: a failed record save must not leave
    // a legacy reconstruction path alongside a native item that will spill.
    station.nativeParcel = true;
    saveStation(station);
    try { if (!stored && stack) inventory.setItem(0, stack); }
    catch (error) {
      if (!inventory.getItem(0)) {
        delete station.nativeParcel;
        saveStation(station);
      }
      throw error;
    }
  }
  return inventory;
}

function adoptLegacyDisplays() {
  for (const id of pendingLegacyDisplays) {
    const station = getStationById(id);
    if (!isParcelDisplay(station) || station.nativeParcel) {
      pendingLegacyDisplays.delete(id);
      continue;
    }
    const block = loadedBlock(station);
    if (!block?.isValid) continue;
    if (!isParcelDisplay(block) || isDiningPlate(block.permutation)) {
      pendingLegacyDisplays.delete(id);
      continue;
    }
    try {
      parcelInventory(block, station);
      pendingLegacyDisplays.delete(id);
    } catch (error) { console.warn(`[OrderToCook] Display adoption deferred: ${error}`); }
  }
}

function pickupDisplay(player, block) {
  const station = getStation(block);
  const storage = parcelInventory(block, station);
  const stack = storage.getItem(0);
  if (!stack) { notify(player, tr('otc.parcel.empty_display')); return; }
  const inventory = containerOf(player);
  const slot = freeSlot(inventory);
  if (slot < 0) { notify(player, tr('otc.order.free_slot')); return; }
  const before = block.permutation;
  try {
    storage.moveItem(0, slot, inventory);
    block.setType('minecraft:air');
    deleteStation(station);
  } catch (error) {
    // The reserved slot was empty. Move this attempt's complete carrier back
    // into its restored display if a later write failed.
    const issued = inventory.getItem(slot);
    block.setPermutation(before);
    if (issued && !containerOf(block).getItem(0)) {
      inventory.moveItem(slot, 0, containerOf(block));
    }
    saveStation(station);
    throw error;
  }
  if (before.type.id === 'ordertocook:takeout_bag') removeEquipmentVisual(bagVisual, block);
  playAt(block, stack.typeId === 'ordertocook:food_plate' ? 'food_plate_place' : 'bag_pickup');
}
function placeParcel(player, clickedBlock, face) {
  if (!nearBlock(player, clickedBlock) || face !== 'Up' || !player.isSneaking) {
    notify(player, tr('otc.parcel.place_hint')); return;
  }
  const stack = heldItem(player);
  const linked = itemOrder(stack);
  if (!linked || linked.order.status !== 'packed' || linked.order.proof !== linked.proof ||
      stack.typeId !== parcelType(linked.order)) { notify(player, tr('otc.parcel.invalid')); return; }
  const output = clickedBlock.above();
  if (!output?.isAir) { notify(player, tr('otc.parcel.no_space')); return; }
  let station;
  const slot = player.selectedSlotIndex;
  const inventory = containerOf(player);
  try {
    output.setPermutation(BlockPermutation.resolve(parcelDisplayType(linked.order)));
    station = getStation(output);
    Object.assign(station, { restaurantId: linked.restaurant.id, orderId: linked.order.id, proof: linked.proof, ownerId: player.id, nativeParcel: true });
    saveStation(station);
    if (orderCarrier(linked.order) === 'plate') setBlockState(output, 'ordertocook:stage', (linked.order.platedVariant || 0) * 4 + 1);
    inventory.moveItem(slot, 0, parcelInventory(output, station));
  } catch (error) {
    // A native write may throw after consuming the item; keep exactly one
    // carrier by removing the failed display before restoring its source slot.
    const storage = containerOf(output);
    if (storage?.getItem(0)) {
      if (!inventory.getItem(slot)) storage.moveItem(0, slot, inventory);
      else storage.setItem(0, undefined);
    }
    output.setType('minecraft:air');
    const failed = station || findStation(output);
    if (failed) deleteStation(failed);
    if (!inventory.getItem(slot)) inventory.setItem(slot, stack);
    throw error;
  }
  syncBag(output, station, true);
}

function customerInteract(player, entity, linkage, options = {}) {
  const restaurant = getRestaurant(linkage.restaurantId);
  const order = restaurant?.orders.find(entry => entry.id === linkage.orderId);
  if (!restaurant || restaurant.removing || !order || !entity?.isValid || entity.typeId !== 'ordertocook:customer') { notify(player, tr('otc.order.ended')); return; }
  if (order.walkIn && order.status === 'offered') {
    if (!canManage(player, restaurant)) { notify(player, tr('otc.order.staff_required')); return; }
    safely(player, async () => {
      const confirm = await choose(player, tr('otc.order.walk_in'), orderBody(order), [tr('otc.order.accept'), tr('otc.ui.later')]);
      if (confirm === 0 && entity.isValid && player.dimension.id === entity.dimension.id && distanceSquared(player.location, entity.location) < 36) acceptWithTicket(player, restaurant, order);
    });
    return;
  }
  const stack = heldItem(player);
  const linked = itemOrder(stack);
  if (!linked || linked.restaurant !== restaurant || linked.order !== order ||
      stack.typeId !== parcelType(order) ||
      linked.proof !== order.proof || order.status !== 'packed') {
    notify(player, message(orderBody(order), '\n', tr('otc.order.deliver_hint'))); return;
  }
  if (player.dimension.id !== entity.dimension.id || distanceSquared(player.location, entity.location) > 36) return;
  if (order.type === 'delivery' && (!order.destination || player.dimension.id !== order.destination.dimensionId ||
    (player.location.x - order.destination.x) ** 2 + (player.location.z - order.destination.z) ** 2 > 12 ** 2)) {
    notify(player, tr('otc.order.not_arrived')); return;
  }
  if (orderCarrier(order) === 'plate' && !dining.hasVacancy(restaurant, entity)) {
    notify(player, tr('otc.order.collect_plate')); return;
  }
  const weather = weatherByDimension.get(restaurant.dimensionId.replace('minecraft:', ''));
  const now = Date.now();
  const before = JSON.stringify(restaurant);
  const inventory = containerOf(player);
  const slot = player.selectedSlotIndex;
  let result;
  try {
    // Consume the already-verified physical carrier before committing payment.
    // No await or form callback may interleave this synchronous transaction.
    if (!consumeHeld(player, stack.typeId, 1)) { notify(player, tr('otc.parcel.moved')); return; }
    result = completeOrder(restaurant, order.id, orderTime(), {
      raining: weather === 'Rain' || weather === 'Thunder', easterEgg: !!order.easterEgg,
      customerSeated: !!entity.getComponent('minecraft:riding')?.entityRidingOn,
      rng: typeof options.rng === 'function' ? options.rng : Math.random
    });
    if (!result.ok) {
      inventory.setItem(slot, stack);
      saveRestaurant(restaurant);
      notify(player, reasonText(result.reason)); return;
    }
    if (orderCarrier(order) === 'plate') dining.queueMeal(restaurant, order, entity, now, player.id);
    creditCompletedOrder(restaurant, player.id, order);
    saveRestaurant(restaurant);
  } catch (error) {
    // Persisted order state and the exact unstackable parcel are restored before
    // a retry. The canonical store rejects stale restaurant objects afterwards.
    try { saveRestaurant(JSON.parse(before)); } catch (restoreError) { console.warn(`[OrderToCook] Submission state rollback failed: ${restoreError}`); }
    try { if (!inventory.getItem(slot)) inventory.setItem(slot, stack); } catch (restoreError) { console.warn(`[OrderToCook] Submission parcel rollback failed: ${restoreError}`); }
    throw error;
  }
  removeTickets(player, order.id);
  reward(player, result.reward);
  reconcileProgress(restaurant);
  if (orderCarrier(order) === 'plate') playEffects(entity.dimension,
    [{ sound: 'ordertocook:food_plate_place', location: entity.location, volume: 1, pitch: 1 }], MolangVariableMap);
  entities.finishCustomer(order.id, result.completion);
  dining.tick(now);
  notify(player, message(tr('otc.order.completed', result.reward, currencyText()),
    ...(result.tip ? [' ', tr('otc.order.tip', result.tip)] : []),
    ...(orderCarrier(order) === 'plate' ? ['\n', tr('otc.order.dirty_plate_hint')] : [])));
}

/** Java grants the extra coins at the end of the boom action. A disconnected
 * player receives no coins/prestige, but the restaurant still earns the bonus.
 */
function settleMealBonus(restaurant, meal, now) {
  const playerId = meal.bonusPlayerId;
  if (getRestaurant(restaurant.id) !== restaurant || !restaurant.pendingDishes.includes(meal)) return false;
  if (!playerId) {
    if (meal.reactionPending) {
      meal.reactionPending = false;
      try { saveRestaurant(restaurant); } catch (error) { meal.reactionPending = true; throw error; }
    }
    return true;
  }
  const player = world.getAllPlayers().find(value => value.isValid && value.id === playerId);
  const amount = meal.boomBonus;
  const before = JSON.stringify(restaurant);
  try {
    // The existing restaurant save claims this payment before native output.
    // Replayed ticks and trimmed order history cannot mint it again.
    delete meal.bonusPlayerId;
    meal.reactionPending = false;
    restaurant.stats.earnings += amount;
    restaurant.updatedAt = now;
    if (player) {
      creditBonusEarnings(restaurant, playerId, amount);
      const order = restaurant.orders.find(value => value.id === meal.id);
      if (order) order.paidReward += amount;
    }
    saveRestaurant(restaurant);
  } catch (error) {
    saveRestaurant(JSON.parse(before));
    throw error;
  }
  if (player) reward(player, amount);
  reconcileProgress(restaurant);
  world.sendMessage(`「${restaurant.name}」的顧客好吃到爆炸！驚喜加賞 ${amount} ${currencyLabel()}。`);
  return true;
}

function collectDiningPlate(player, value) {
  const linked = value?.meal ? value : dining?.atBlock(value);
  if (!linked) return false;
  const result = dining.claim(player, linked.restaurant, linked.meal);
  if (result.ok) {
    const location = { x: Math.floor(linked.meal.location.x) + 0.5, y: Math.floor(linked.meal.location.y) + 0.5, z: Math.floor(linked.meal.location.z) + 0.5 };
    playEffects(player.dimension, result.early
      ? [{ sound: 'ordertocook:food_plate_place', location, volume: 1, pitch: 1 }]
      : plateSound(location), MolangVariableMap);
    notify(player, (result.interruptedCustomer ? `${result.interruptedCustomer}還沒吃完就被收盤了；顧客提前離開。` : '') +
      (result.dropped ? '髒餐盤已落地，可拾起清洗。' : '已收回一個髒餐盤，可送去清洗。'));
  } else if (result.reason === 'permission') notify(player, '只有餐廳店主或員工可收取餐盤。');
  return true;
}

function upgradeAppliance(player, block) {
  if (heldItem(player)?.typeId !== 'ordertocook:otc_upgrade_box') return false;
  const before = block.permutation;
  let target;
  let upper;
  if (block.typeId === 'minecraft:barrel') {
    upper = block.above();
    if (upper?.typeId !== 'minecraft:barrel') { notify(player, '冰箱需要上下堆疊的兩個空木桶，點擊下方木桶升級。'); return true; }
    if ([block, upper].some(value => {
      const container = value.getComponent('minecraft:inventory')?.container;
      return container && container.emptySlotsCount !== container.size;
    })) { notify(player, '先取出兩個木桶內的全部物品，再升級冰箱。'); return true; }
    target = 'ordertocook:refrigerator';
  } else if (block.typeId === 'minecraft:smoker' || block.typeId === 'minecraft:lit_smoker') {
    const container = block.getComponent('minecraft:inventory')?.container;
    if (container && container.emptySlotsCount !== container.size) { notify(player, '先取出煙燻爐內的食品與燃料。'); return true; }
    target = 'ordertocook:stove';
  } else if (block.typeId === 'ordertocook:washingtable') {
    const station = getStation(block);
    if (station.appliance?.plates > 0) { notify(player, '先洗完並取出洗碗池的盤子。'); return true; }
    target = 'ordertocook:dishwasher';
  } else return false;
  const upperBefore = upper?.permutation;
  const oldStation = findStation(block);
  try {
    if (upper) upper.setType('minecraft:air');
    if (oldStation) deleteStation(oldStation);
    block.setPermutation(BlockPermutation.resolve(target));
    const station = getStation(block);
    station.ownerId = player.id;
    if (target === 'ordertocook:dishwasher') queueProgressEvent(station, player.id, { type: 'dishwasher_upgraded' });
    saveStation(station);
    appliances.onPlace(block);
    if (!consumeHeld(player, 'ordertocook:otc_upgrade_box', 1)) throw new Error('工具箱已被移動');
    notify(player, `已升級為${blockNames[target.split(':')[1]]}。`);
  } catch (error) {
    block.setPermutation(before);
    if (upper && upperBefore) upper.setPermutation(upperBefore);
    const newStation = findStation(block);
    if (newStation) deleteStation(newStation);
    if (oldStation) saveStation(oldStation);
    throw error;
  }
  if (target === 'ordertocook:dishwasher') reconcileStationProgress(findStation(block));
  return true;
}

function recordProgress(player, event) {
  if (!ready || !player?.isValid || !progression) return false;
  try { progression.recordEvent(player.id, event); return true; }
  catch (error) { console.warn(`[OrderToCook] Personal progress ${player.id}: ${error}`); return false; }
}
function reconcileProgress(restaurant) {
  try { progression?.reconcileRestaurant(restaurant); return true; }
  catch (error) {
    console.warn(`[OrderToCook] Pending progress ${restaurant.id}; ledger retained: ${error}`);
    return false;
  }
}
function reconcileStationProgress(station) {
  if (!station) return true;
  try { progression?.reconcileStation(station); return true; }
  catch (error) {
    console.warn(`[OrderToCook] Pending station progress ${station.id}; event retained: ${error}`);
    return false;
  }
}
function progressionRankingRecords() {
  return restaurants().map(restaurant => {
    let isPlaced = true;
    try {
      const block = loadedBlock(restaurant);
      if (block?.isValid) isPlaced = block.typeId === 'ordertocook:order_machine';
    } catch { /* Persisted, unloaded placed restaurants still count. */ }
    return { id: restaurant.id, ownerId: restaurant.ownerId, dimensionId: restaurant.dimensionId,
      stats: restaurant.stats, removing: restaurant.removing, isPlaced };
  });
}
function updateProgressRankings(players = world.getAllPlayers()) {
  if (!ready || !progression) return;
  const current = progressionRankingRecords();
  for (const player of players) recordProgress(player, { type: 'restaurant_ranking', playerId: player.id, restaurants: current });
}
async function progressForm(player) {
  if (!ready || !player?.isValid || !progression) return;
  progression.reconcilePlayer(player.id);
  updateProgressRankings([player]);
  while (player.isValid) {
    const state = progression.getState(player.id);
    const rows = progressRows(state);
    const supported = rows.filter(row => row.supported);
    const unlocked = supported.filter(row => row.unlocked).length;
    const selection = await choose(player, '下單了 · 個人進度',
      `已達成 ${unlocked}/${supported.length} 項；原作共 ${rows.length} 項\n` +
      `本世界個人累積結算 ${state.totals.earned} · 完成 ${state.totals.completed} 單\n` +
      '個人收入自本版開始記錄，包含小費與驚喜加賞；不按目前餘額計算。\n' +
      '進度不另發金幣，也不會解鎖 Xbox 官方成就。點選條目查看條件。',
      [...rows.map(row => `${row.unlocked ? '§a✓' : row.supported ? '§7○' : '§8—'} ${row.title}\n§r${row.supported ? row.current + '/' + row.target : '尚未移植'}`), '關閉']);
    if (!player.isValid || selection === undefined || selection >= rows.length || selection < 0) return;
    const row = rows[selection];
    const action = await choose(player, row.title,
      row.description + '\n\n' + row.status +
      (row.supported ? ` · ${row.current}/${row.target}` : '') +
      (row.id === 'expired_bag_eaten' ? '\n長按食用已逾時的外送包裹，吃完才解鎖；不增加飽食度。' : ''),
      ['返回個人進度', '關閉']);
    if (action !== 0) return;
  }
}

async function guideForm(player) {
  // One native ActionForm at a time. This reuses the existing OTC guide item,
  // with its own chapter/topic/page tree; no Cookery host or extra guide item.
  let route = { kind: 'home' };
  for (let pageTurns = 0; pageTurns < 128 && player?.isValid; pageTurns++) {
    const screen = guideBookScreen(route, isAdmin(player));
    const selection = await choose(player, screen.title, screen.body, screen.buttons);
    if (selection === undefined) return;
    const action = screen.buttons[selection]?.action;
    if (!action || action.kind === 'close') return;
    if (action.kind === 'goto') { route = action.view; continue; }
    if (action.kind === 'progress') await progressForm(player);
    else if (action.kind === 'leaderboard') await leaderboardForm(player);
    else if (action.kind === 'about') await aboutAndLicenseForm(player);
    else if (action.kind === 'test_kit' && isAdmin(player)) giveTestKit(player);
    else return;
    // Returning from a secondary feature retains the place in this book.
  }
}

async function aboutAndLicenseForm(player) {
  await choose(player, '關於與授權 · Order To Cook',
    'Order To Cook／下單了\n原作者：breezeth（breezeth-CN）\n原作：github.com/breezeth-CN/OrdertoCook\n原作發布：curseforge.com/minecraft/mc-mods/order-to-cook\n\n基岩版移植與維護：casama233／burnt-tea-dev\n專案：github.com/burnt-tea-dev/order-to-cook-unofficial\n上游基準：e59e3dbcabe19b783d9adb933db5fcb8bc1e4642\n\n授權：GNU GPL v3（本移植標示 GPL-3.0-only）\n本作品是非官方的基岩版改編，未獲 Mojang／Microsoft 或原作者背書，亦不代表原 Java 模組。\n原作程式及素材的來源、轉換與已知授權範圍請查看專案內 LICENSE、THIRD_PARTY_NOTICES.md 及 docs/ASSET_LICENSE_REGISTER.md。',
    ['關閉']);
}

function giveTestKit(player) {
  const kit = [['order_machine', 1], ['board', 1], ['countertop', 1], ['shelf', 1], ['plate_shelf', 1], ['chair', 4], ['washingtable', 1], ['clean_plate', 18], ['otc_upgrade_box', 3], ['motorcycle', 1], ['controller', 1]];
  for (const [id, amount] of kit) giveItems(player, PREFIX + id, amount);
  for (const typeId of ['minecraft:cooked_porkchop', 'minecraft:cooked_chicken', 'minecraft:cooked_mutton', 'minecraft:bread', 'minecraft:leather']) giveItems(player, typeId, 64);
  notify(player, '測試套組已發放。請先放立牌，再開打單機開始營業。');
}

function claimStation(player, block) {
  const normalized = appliances?.normalizeBlock(block) || block;
  const restaurant = nearestRestaurant(normalized);
  // Deny before getStation can create a record or claim an unowned legacy one.
  if (restaurant && !canManage(player, restaurant)) return false;
  const station = getStation(normalized);
  if (!station.ownerId) { station.ownerId = player.id; saveStation(station); }
  if (restaurant) return true;
  return station.ownerId === player.id || isAdmin(player);
}
function handlesUpgrade(player, block) {
  return heldItem(player)?.typeId === 'ordertocook:otc_upgrade_box' &&
    ['minecraft:barrel', 'minecraft:smoker', 'minecraft:lit_smoker', 'ordertocook:washingtable'].includes(block.typeId);
}

// Read-only: Java's block use can PASS without cancelling the held item's use.
// Read again in the deferred owner before claiming a station or taking supplies.
function handlesBlockInteraction(player, block) {
  if (player.isSneaking && (heldItem(player) || offhandItem(player))) return false;
  if (['ordertocook:order_machine', 'ordertocook:board', 'ordertocook:countertop',
    'ordertocook:takeout_bag', DINING_BLOCK, LEGACY_DINING_BLOCK].includes(block.typeId)) return true;
  if (['ordertocook:shelf', 'ordertocook:plate_shelf'].includes(block.typeId)) {
    if (!shelfInput(player, block)) return false;
    // ShelfBlock consumes the action even when full; PlateShelfBlock returns PASS.
    return block.typeId === 'ordertocook:shelf' || !((findStation(block)?.supplies ?? 0) >= 18);
  }
  if (block.typeId === 'ordertocook:chair') {
    if (player.getComponent('minecraft:riding')?.entityRidingOn) return false;
    return !!block.above()?.isAir && !!block.above(2)?.isAir;
  }
  return appliances?.handlesInteraction(player, block) ?? false;
}

async function interactBlock(player, block, { nativeEntryCancelled = false } = {}) {
  if (!ready || !nearBlock(player, block)) return;
  if (!handlesBlockInteraction(player, block) && !handlesUpgrade(player, block)) return;
  if (isDiningPlate(block.permutation)) { collectDiningPlate(player, block); return; }
  const tick = interactionTicks.get(player.id) ?? -100;
  if (system.currentTick - tick < 3) return;
  interactionTicks.set(player.id, system.currentTick);
  if (block.typeId === 'ordertocook:order_machine') { await machineForm(player, block); return; }
  if (block.typeId.startsWith(PREFIX) && !claimStation(player, block)) { notify(player, '這是其他玩家的餐廳設備。'); return; }
  if (heldItem(player)?.typeId === 'ordertocook:otc_upgrade_box') {
    const nearby = nearestRestaurant(block);
    if (nearby && !canManage(player, nearby)) return;
    if (upgradeAppliance(player, block)) return;
  }
  if (appliances?.onInteract(player, block, { nativeEntryCancelled })) return;
  if (entities?.onBlockInteract(player, block)) return;
  if (block.typeId === 'ordertocook:board') await boardForm(player, block);
  else if (block.typeId === 'ordertocook:countertop') await countertopForm(player, block);
  else if (['ordertocook:shelf', 'ordertocook:plate_shelf'].includes(block.typeId)) shelfInteract(player, block);
  else if (['ordertocook:takeout_bag', 'ordertocook:food_plate_display'].includes(block.typeId)) pickupDisplay(player, block);
}

function onUse(player, itemStack) {
  if (!ready || !player?.isValid) return;
  itemStack = adoptHeldBag(player, itemStack);
  itemStack = updateHeldDestinationLore(player, itemStack);
  if (['ordertocook:motorcycle', 'ordertocook:controller'].includes(itemStack?.typeId)) { entities?.onItemUse?.(player, itemStack); return; }
  if (itemStack?.typeId === 'ordertocook:guide') { safely(player, () => guideForm(player)); return; }
  if (itemStack?.typeId === 'ordertocook:otc_upgrade_box') { notify(player, '使用工具箱點擊：兩個空木桶的下方木桶、空煙燻爐、或沒有餐盤的洗碗池。'); return; }
  const linked = itemOrder(itemStack);
  if (linked) notify(player, orderBody(linked.order));
  else {
    const remaining = bagRemainingMs(itemStack);
    if (remaining !== undefined) notify(player, tr('otc.parcel.remaining', Math.ceil(remaining / 60000)));
  }
}

function updateHeldDestinationLore(player, requested) {
  const stack = heldItem(player);
  if (stack?.typeId !== 'ordertocook:takeout_bag' || requested?.typeId !== stack.typeId ||
      [ITEM_RESTAURANT, ITEM_ORDER, ITEM_PROOF].some(key => stack.getDynamicProperty(key) !== requested.getDynamicProperty(key))) return requested;
  const linked = itemOrder(stack);
  if (!linked || !['accepted', 'packed'].includes(linked.order.status) || linked.proof !== linked.order.proof ||
      orderRemainingMs(linked.order, orderTime()) <= 0) return requested;
  const destination = destinationLore(linked.order);
  if (!destination) return requested;
  const lore = stack.getRawLore();
  // Recognize only our factory's coordinate line followed by its own use hint.
  // Extra player lore, names and all native metadata remain on this same stack.
  const index = lore.findIndex((line, index) =>
    (line.translate === 'otc.parcel.destination' && (lore[index + 1]?.translate === PARCEL_USE_HINT.translate || lore[index + 1]?.text === '使用查看詳情；蹲下點擊方塊頂面可擺放')) ||
    (/^目的地 X:-?\d+ Z:-?\d+$/.test(line.text || '') && lore[index + 1]?.text === '使用查看詳情；蹲下點擊方塊頂面可擺放'));
  if (index < 0 || JSON.stringify(lore[index]) === JSON.stringify(destination)) return requested;
  lore[index] = destination;
  stack.setLore(lore);
  containerOf(player).setItem(player.selectedSlotIndex, stack);
  return stack;
}

function bagRemainingMs(stack, time = orderTime()) {
  if (stack?.typeId !== 'ordertocook:takeout_bag') return undefined;
  // New parcels keep their deadline even after restaurant history is trimmed.
  const linked = itemOrder(stack)?.order;
  const tick = stack.getDynamicProperty(ITEM_EXPIRY_TICK) ?? linked?.expiresTick;
  if (tick !== undefined) return Number.isSafeInteger(tick) && tick >= 0
    ? orderRemainingMs({ expiresTick: tick }, time) : undefined;
  const expiry = stack.getDynamicProperty(ITEM_EXPIRY) ?? linked?.expiresAt;
  return Number.isSafeInteger(expiry) && expiry >= 0 ? orderRemainingMs({ expiresAt: expiry }, time) : undefined;
}

function expiredBag(stack) {
  return bagRemainingMs(stack) === 0;
}

/** An old held bag is rewritten only in read/write mode, preserving its full
 * ItemStack. Unloaded legacy bags retain Java's timestamp adoption contract.
 */
function adoptHeldBag(player, requested) {
  const stack = heldItem(player);
  if (stack?.typeId !== 'ordertocook:takeout_bag' || requested?.typeId !== stack.typeId ||
      [ITEM_RESTAURANT, ITEM_ORDER, ITEM_PROOF].some(key => stack.getDynamicProperty(key) !== requested.getDynamicProperty(key)) ||
      stack.getDynamicProperty(ITEM_EXPIRY_TICK) !== undefined) return requested;
  const linked = itemOrder(stack)?.order;
  const time = orderTime();
  const expiry = stack.getDynamicProperty(ITEM_EXPIRY) ?? linked?.expiresAt;
  if (!Number.isSafeInteger(expiry) || expiry < 0) return requested;
  const tick = linked?.expiresTick ?? time.tick + Math.max(0, Math.ceil((expiry - time.wall) / 50));
  stack.setDynamicProperty(ITEM_EXPIRY_TICK, tick);
  containerOf(player).setItem(player.selectedSlotIndex, stack);
  return stack;
}

function consumeBag(player, stack) {
  if (!ready || !player?.isValid || !expiredBag(stack)) return;
  if (!recordProgress(player, { type: 'expired_bag_eaten' })) {
    giveStack(player, stack.clone());
    notify(player, '個人進度未能保存，已退回包裹，稍後再試。');
  }
}

function capturePortablePlacement(event) {
  const typeId = event.permutationToPlace.type.id;
  if (!event.player || !['ordertocook:board', 'ordertocook:order_machine'].includes(typeId)) return;
  const stack = heldItem(event.player);
  if (stack?.typeId !== typeId) return;
  const id = locationId(event.block.dimension.id, event.block.location);
  pendingPlacements.delete(id);
  try {
    const data = readPortableBlock(stack);
    if (data) {
      const pending = { playerId: event.player.id, typeId, tick: system.currentTick, data, stack: stack.clone() };
      pendingPlacements.set(id, pending);
      system.run(() => { if (pendingPlacements.get(id) === pending) pendingPlacements.delete(id); });
    }
  } catch (error) {
    event.cancel = true;
    system.run(() => notify(event.player, '設備物品資料無法讀取；已保留原物品，沒有放置。'));
  }
}

function onPlace(block) {
  if (!ready || !block?.isValid || !block.typeId.startsWith(PREFIX) || isDiningPlate(block.permutation)) return;
  // The refrigerator's upper half is owned by the lower-half station.
  if (isUpperFridge(block)) return;
  const station = getStation(block);
  if (block.typeId === 'ordertocook:board' && !station.initialized) { station.menu = DEFAULT_MENU.map(food => ({ ...food })); station.initialized = true; saveStation(station); }
  appliances?.onPlace(block);
  if (block.typeId === 'ordertocook:order_machine') {
    syncPrinter(getRestaurant(station.id), block);
  } else if (block.typeId === 'ordertocook:takeout_bag') {
    syncBag(block, station);
  }
}
function onBreak(event) {
  if (!ready) return;
  const block = event.block;
  const typeId = event.brokenBlockPermutation.type.id;
  if (isDiningPlate(event.brokenBlockPermutation)) { dining.removeBlock(block); return; }
  const station = findStation(block);
  // Native loot is empty: emit one data-bearing item before record cleanup.
  if (['ordertocook:board', 'ordertocook:order_machine'].includes(typeId)) {
    const record = typeId === 'ordertocook:board' ? station : getRestaurant(locationId(block.dimension.id, block.location));
    const stack = new ItemStack(typeId);
    if (record) writePortableBlock(stack, record);
    block.dimension.spawnItem(stack, { ...block.location, y: block.location.y + 0.5 });
  }
  if (typeId === 'ordertocook:order_machine') removeEquipmentVisual(printerVisual, block);
  else if (typeId === 'ordertocook:takeout_bag') removeEquipmentVisual(bagVisual, block);
  if (appliances?.onBreak(block, station, event.brokenBlockPermutation)) return;
  entities?.onBlockBreak(block, station, event.brokenBlockPermutation);
  if (typeId === 'ordertocook:order_machine') {
    const restaurant = getRestaurant(locationId(block.dimension.id, block.location));
    if (restaurant) {
      printerStarts.delete(restaurant.id);
      machineTiming.forget(restaurant.id);
      restaurant.removing = true;
      saveRestaurant(restaurant);
      for (const order of restaurant.orders) entities.cleanupOrder(order.id);
      if (reconcileProgress(restaurant) && dining.cleanupRestaurant(restaurant)) deleteRestaurant(restaurant.id);
    }
  }
  if (station) {
    if (['ordertocook:shelf', 'ordertocook:plate_shelf'].includes(typeId) && station.supplies > 0) {
      block.dimension.spawnItem(new ItemStack(typeId === 'ordertocook:shelf' ? 'minecraft:leather' : 'ordertocook:clean_plate', station.supplies), { ...block.location, y: block.location.y + 0.5 });
    }
    if (['ordertocook:takeout_bag', 'ordertocook:food_plate_display'].includes(typeId) && !station.nativeParcel) {
      // Old records never had native cargo. Retain their former single drop
      // until adoption; native displays already spill their actual full stack.
      const stack = legacyDisplayStack(station);
      if (stack) block.dimension.spawnItem(stack, { ...block.location, y: block.location.y + 0.5 });
    }
    deleteStation(station);
  }
}

function tickMachine(block) {
  if (!ready || block.typeId !== 'ordertocook:order_machine') return;
  const restaurant = getRestaurant(locationId(block.dimension.id, block.location));
  const started = printerStarts.get(restaurant?.id);
  const elapsed = started === undefined ? -1 : system.currentTick - started;
  if (!printerVisual.has(block) || elapsed === 20 || elapsed >= 45) syncPrinter(restaurant, block);
  if (restaurant) machineTiming.tick(restaurant, block);
}

function* loadedOrderCarriers() {
  for (const id of orderCarriers) {
    try {
      const entity = world.getEntity(id);
      if (entity?.typeId === 'minecraft:player' && entity.isValid) {
        yield /** @type {import('@minecraft/server').Player} */ (entity);
      }
    } catch { /* A transient native lookup failure must not drop the player. */ }
  }
}

function tickRestaurants() {
  if (!ready) return;
  if (pendingLegacyDisplays.size) adoptLegacyDisplays();
  tickCarriedOrderAlerts(loadedOrderCarriers(), orderTime(), getRestaurant, player => orderCarriers.delete(player.id));
  const now = Date.now();
  const rankingInputs = [];
  for (const restaurant of restaurants()) {
    try {
      if (restaurant.removing) {
        for (const order of restaurant.orders) entities.cleanupOrder(order.id);
        if (reconcileProgress(restaurant) && dining.cleanupRestaurant(restaurant, now)) deleteRestaurant(restaurant.id);
        continue;
      }
      const time = orderTime();
      const expired = expireOrders(restaurant, time);
      for (const order of expired.orders) entities.cleanupOrder(order.id, true);
      // Expiry is independent of board chunk availability. Commit it before a
      // deferred menu check can interrupt this restaurant's remaining work.
      if (expired.expired > 0) saveRestaurant(restaurant);
      const machine = loadedBlock(restaurant);
      rankingInputs.push([restaurant.id, restaurant.ownerId, restaurant.dimensionId,
        restaurant.stats?.earnings, !machine?.isValid || machine.typeId === 'ordertocook:order_machine']);
      if (machine?.typeId === 'ordertocook:order_machine') {
        try { if (syncMenu(restaurant)) saveRestaurant(restaurant); }
        catch (error) {
          // Only defer the menu. Printer state and unrelated progress can still
          // advance. Persistence failures must exit: the canonical cache rolled
          // back and this restaurant object is no longer safe to commit.
          if (!(error instanceof UnavailableMenuBoardError)) throw error;
        }
        syncPrinter(restaurant, machine);
      } else {
        if (machine?.isValid && machine.typeId !== 'minecraft:unknown' && printerVisual.has(machine)) {
          removeEquipmentVisual(printerVisual, machine);
        }
        machineTiming.forget(restaurant.id);
        const started = printerStarts.get(restaurant.id);
        if (started !== undefined && system.currentTick - started >= 45) printerStarts.delete(restaurant.id);
      }
      reconcileProgress(restaurant);
    } catch (error) { console.warn(`[OrderToCook] Restaurant ${restaurant.id}: ${error}`); }
  }
  for (const station of stations()) {
    if (station.progressEvents?.length) reconcileStationProgress(station);
    if (station.typeId === 'ordertocook:takeout_bag') {
      const block = loadedBlock(station);
      if (block?.typeId === station.typeId && !bagVisual.has(block)) syncBag(block, station);
      else if (block?.isValid && block.typeId !== station.typeId && block.typeId !== 'minecraft:unknown' && bagVisual.has(block)) {
        removeEquipmentVisual(bagVisual, block);
      }
    }
  }
  const rankingState = JSON.stringify(rankingInputs);
  if (rankingState !== lastRankingInputs) {
    updateProgressRankings();
    lastRankingInputs = rankingState;
  }
}

function deliveryHint(player) {
  const linked = itemOrder(heldItem(player));
  const destination = linked?.order.destination;
  if (!destination || !['accepted', 'packed'].includes(linked.order.status) || orderRemainingMs(linked.order, orderTime()) <= 0) return undefined;
  if (player.dimension.id !== destination.dimensionId) return '§e外送目的地位於另一個維度';
  const dx = destination.x - player.location.x, dz = destination.z - player.location.z;
  const distance = Math.round(Math.sqrt(dx * dx + dz * dz));
  const cardinal = `${dz < -5 ? '北' : dz > 5 ? '南' : ''}${dx < -5 ? '西' : dx > 5 ? '東' : ''}` || '已到達';
  return `§6外送 ${cardinal} · ${distance} 格 §fX:${destination.x} Z:${destination.z} · ${Math.ceil(orderRemainingMs(linked.order, orderTime()) / 60000)} 分`;
}

function updateHud() {
  if (!ready) return;
  for (const player of world.getAllPlayers()) {
    if (!player.isValid) { activeHudPlayers.delete(player.id); continue; }
    let navigation, primary;
    try { navigation = deliveryHint(player); } catch { /* Inventory/player unloaded. */ }
    try { primary = appliances?.getWashingProgress?.(player); } catch { /* Cosmetic read only. */ }
    const message = [primary, navigation].filter(Boolean).join('\n§r');
    try {
      if (message) {
        player.onScreenDisplay.setActionBar(message);
        activeHudPlayers.add(player.id);
      } else if (activeHudPlayers.delete(player.id)) {
        // Clear our last hint once; idle players do not repeatedly erase other HUDs.
        player.onScreenDisplay.setActionBar('');
      }
    } catch { activeHudPlayers.delete(player.id); }
  }
}

function refreshRestaurantForCommand(restaurant) {
  if (syncMenu(restaurant)) saveRestaurant(restaurant);
  refreshMachineOrders(restaurant);
  saveRestaurant(restaurant);
}

function developmentMachine(player) {
  const origin = { x: Math.floor(player.location.x), y: Math.floor(player.location.y), z: Math.floor(player.location.z) };
  return restaurants().filter(restaurant => !restaurant.removing && restaurant.dimensionId === player.dimension.id &&
    Math.abs(restaurant.location.x - origin.x) <= 64 && Math.abs(restaurant.location.z - origin.z) <= 64 &&
    Math.abs(restaurant.location.y - origin.y) <= 8)
    .sort((a, b) => distanceSquared(a.location, origin) - distanceSquared(b.location, origin) ||
      a.location.x - b.location.x || a.location.z - b.location.z || a.location.y - b.location.y)
    .find(restaurant => loadedBlock(restaurant)?.typeId === 'ordertocook:order_machine');
}

/** @param {import('@minecraft/server').CustomCommandOrigin} origin */
function developmentRanking(origin) {
  const dimensionId = origin.sourceEntity?.dimension.id ?? origin.sourceBlock?.dimension.id ?? 'minecraft:overworld';
  const ranking = restaurants().filter(restaurant => restaurant.dimensionId === dimensionId);
  if (!ranking.length) return '目前沒有餐廳統計。';
  // The Java command reverses the entire comparator after adding its tiebreaker.
  ranking.sort((a, b) => a.stats.earnings - b.stats.earnings);
  const rows = ranking.slice(0, 30).map(({ id, name, ownerName, level, stats }, index) =>
    `#${index + 1} ${name} · ${ownerName} · Lv.${level} (${id}) · 收益 ${stats.earnings} · 完成 ${stats.completed} · 外送 ${stats.delivery} · 遠距 ${stats.longDistance} · 外送收益 ${stats.deliveryEarnings} · 最遠外送 ${stats.maxDeliveryDistance} · 到店 ${stats.walkIn}`);
  return [`餐廳統計（${rows.length}/${ranking.length}）`, ...rows].join('\n');
}

function spawnWalkInAt(restaurant, block, easterEgg = false) {
  const order = generateWalkInOrder(restaurant, orderTime(), Math.random, easterEgg);
  let noEligibleChair = false;
  const spawned = entities.spawnCustomer(restaurant, order, () => { noEligibleChair = true; });
  if (spawned) {
    playAt(block, 'order_refresh');
    return 'spawned';
  }
  if (noEligibleChair && getRestaurant(restaurant.id) === restaurant) {
    const index = restaurant.orders.indexOf(order);
    if (index >= 0) restaurant.orders.splice(index, 1);
  }
  return noEligibleChair ? 'no_chair' : 'pending';
}

function saveFoodOverride(typeId, nutrition, label) {
  if (foodOverrides.size >= 150 && !foodOverrides.has(typeId)) return false;
  const food = { typeId, nutrition, label: String(label || typeId).slice(0, 100) };
  world.setDynamicProperty('ordertocook:food_override:' + typeId, JSON.stringify(food));
  foodOverrides.set(typeId, food);
  return true;
}

function customMenu(player, mode, nutrition) {
  if (mode === 'hand') {
    const stack = heldItem(player);
    if (!stack) return '主手沒有物品。';
    const typeId = normalizeFoodId(stack.typeId);
    const label = stack.nameTag || typeId;
    if (!saveFoodOverride(typeId, nutrition, label)) return '最多 150 個虛擬食品設定。';
    return `已設定 ${label}，營養 ${nutrition}。`;
  }

  const items = [];
  const container = containerOf(player);
  for (let slot = 0; slot < (container?.size ?? 0); slot++) items.push(container.getItem(slot));
  const equipment = player.getComponent('minecraft:equippable');
  for (const slot of [EquipmentSlot.Feet, EquipmentSlot.Legs, EquipmentSlot.Chest, EquipmentSlot.Head, EquipmentSlot.Offhand]) {
    items.push(equipment?.getEquipment(slot));
  }
  const stacks = items.filter(Boolean);
  if (!stacks.length) return '物品欄沒有可登記的物品。';
  let added = 0;
  for (const stack of stacks) {
    const typeId = normalizeFoodId(stack.typeId);
    if (saveFoodOverride(typeId, nutrition, stack.nameTag)) added++;
  }
  const skipped = stacks.length - added;
  return `已登記 ${added} 格物品，營養 ${nutrition}。${skipped ? `虛擬食品設定已滿，略過 ${skipped} 格。` : ''}`;
}

function saveWorldSettings(data, canSetDevMode, canSetExtended) {
  const next = { ...settings };
  const hasDevModeSetting = Object.hasOwn(data, 'devMode');
  if (hasDevModeSetting) {
    if (!canSetDevMode) throw new Error('只有主機管理員可以設定開發模式。');
    if (typeof data.devMode !== 'boolean') throw new Error('devMode 必須為 boolean（true 或 false）');
    next.devMode = data.devMode;
  }
  const hasCustomSkinSetting = Object.hasOwn(data, 'customMultipleCustomerSkins');
  if (hasCustomSkinSetting) {
    if (typeof data.customMultipleCustomerSkins !== 'boolean') throw new Error('customMultipleCustomerSkins 必須為 boolean（true 或 false）');
    next.customMultipleCustomerSkins = data.customMultipleCustomerSkins;
  }
  const hasDeliveryRateSetting = Object.hasOwn(data, 'deliveryRate');
  if (hasDeliveryRateSetting) {
    if (!isDeliveryRate(data.deliveryRate)) throw new Error('deliveryRate 必須為 0..1 有限數字');
    next.deliveryRate = data.deliveryRate;
  }
  const hasMachineLimitSetting = Object.hasOwn(data, 'maxOrderMachinesWithin24');
  if (hasMachineLimitSetting) {
    if (!isMachineLimit(data.maxOrderMachinesWithin24)) throw new Error('maxOrderMachinesWithin24 必須為 -2147483648..2147483647 整數；小於 1 時使用 1');
    next.maxOrderMachinesWithin24 = Math.max(1, data.maxOrderMachinesWithin24);
  }
  const hasLeatherSetting = Object.hasOwn(data, 'countertopConsumeLeather');
  if (hasLeatherSetting) {
    if (typeof data.countertopConsumeLeather !== 'boolean') throw new Error('countertopConsumeLeather 必須為 boolean（true 或 false）');
    next.countertopConsumeLeather = data.countertopConsumeLeather;
  }
  const hasExtendedSettings = extendWorldSettings(next, data);
  if (hasExtendedSettings && !canSetExtended) throw new Error('只有管理員可以修改這些餐廳設定。');
  const currency = Object.hasOwn(data, 'customCurrencyItem') ? data.customCurrencyItem : data.currencyItem;
  if (typeof currency === 'string') { if (currency) new ItemStack(currency); next.currencyItem = currency; }
  const refresh = Object.hasOwn(data, 'orderMachineRefreshSeconds') ? data.orderMachineRefreshSeconds : data.refreshSeconds;
  if (Number.isInteger(refresh) && refresh >= 10 && refresh <= 86400) next.refreshMs = refresh * 1000;
  const upgrade = Object.hasOwn(data, 'orderMachineUpgradeBoardHunger') ? data.orderMachineUpgradeBoardHunger : data.upgradeNutrition;
  if (Array.isArray(upgrade) && upgrade.length === 9 && upgrade.every(n => Number.isInteger(n) && n >= 0 && n <= 10000)) next.orderMachineUpgradeBoardHunger = upgrade;
  const encoded = JSON.stringify(next);
  world.setDynamicProperty(WORLD_SETTINGS, encoded);
  // Verify these global settings before changing live behavior. Per-restaurant
  // propagation follows this commit; it is not an atomic multi-record update.
  if (world.getDynamicProperty(WORLD_SETTINGS) !== encoded) throw new Error('餐廳設定寫入未確認；全域設定未變更。');
  settings = next;
  if (hasExtendedSettings) setRestaurantSettings(restaurantSettingOverrides(settings));
  // Count-only and appearance-only commands do not rewrite restaurant records.
  // Preserve the legacy propagation when its fields are supplied.
  const legacyRestaurantFields = ['deliveryRate', 'countertopConsumeLeather', 'currencyItem', 'refreshSeconds', 'upgradeNutrition',
    'customCurrencyItem', 'orderMachineRefreshSeconds', 'orderMachineUpgradeBoardHunger'];
  if ((!hasMachineLimitSetting && !hasCustomSkinSetting && !hasDevModeSetting && !hasExtendedSettings) ||
      legacyRestaurantFields.some(key => Object.hasOwn(data, key))) {
    for (const restaurant of restaurants()) {
      restaurant.config = { ...restaurant.config, deliveryRate: settings.deliveryRate, refreshMs: settings.refreshMs,
        orderMachineUpgradeBoardHunger: settings.orderMachineUpgradeBoardHunger };
      saveRestaurant(restaurant);
    }
  }
}

function canOpenSettings(player) {
  return ready && player.isValid && player.commandPermissionLevel >= CommandPermissionLevel.Admin;
}

async function openSettings(player) {
  if (!canOpenSettings(player)) return;
  const selection = await choose(player, '餐廳設定',
    '這些設定適用於整個世界。選擇要編輯的項目。', CONFIG_SECTIONS.map(section => section.title));
  const section = CONFIG_SECTIONS[selection];
  if (!section || !canOpenSettings(player)) return;

  const fields = section.fields.filter(field => field.key !== 'devMode' || player.commandPermissionLevel >= CommandPermissionLevel.Host);
  const initial = fields.map(field => settingValue(settings, field));
  const submitted = await settingsInput(player, section.title, fields.map((field, index) => ({
    label: field.label, hint: field.hint, value: initial[index]
  })));
  if (!submitted || !canOpenSettings(player)) return;
  if (submitted.length !== fields.length) {
    notify(player, '未收到完整設定，請重新開啟表單。');
    return;
  }

  const patch = {};
  for (const [index, field] of fields.entries()) {
    const value = parseSetting(field, submitted[index]);
    if (JSON.stringify(value) === JSON.stringify(initial[index])) continue;
    if (!field.valid(value)) {
      notify(player, `${field.label}的值無效${field.hint ? `（${field.hint}）` : ''}。`);
      return;
    }
    if (JSON.stringify(settingValue(settings, field)) !== JSON.stringify(initial[index])) {
      notify(player, `${field.label}已被其他管理操作更新，請重新開啟表單。`);
      return;
    }
    patch[field.key] = value;
  }
  if (!Object.keys(patch).length) return;
  try {
    saveWorldSettings(patch, player.commandPermissionLevel >= CommandPermissionLevel.Host, true);
    notify(player, '伺服器餐廳設定已儲存。');
  } catch (error) {
    console.warn(`[OrderToCook] Config: ${error}`);
    notify(player, String(error));
  }
}

function registerConfiguration() {
  system.afterEvents.scriptEventReceive.subscribe(event => {
    if (!ready) return;
    const player = event.sourceEntity?.typeId === 'minecraft:player'
      ? /** @type {import('@minecraft/server').Player} */ (event.sourceEntity) : undefined;
    if (event.sourceType !== 'Server' && (!player || !isAdmin(player))) return;
    try {
      if (event.id === 'ordertocook:kit' && player) { giveTestKit(player); return; }
      if (event.id === 'ordertocook:refresh' && player) {
        const machine = restaurants().filter(r => r.dimensionId === player.dimension.id && distanceSquared(r.location, player.location) < 24 * 24).sort((a, b) => distanceSquared(a.location, player.location) - distanceSquared(b.location, player.location))[0];
        if (machine) {
          refreshRestaurantForCommand(machine);
          notify(player, '測試用訂單已刷新。');
        }
        return;
      }
      if (event.id === 'ordertocook:food') {
        const data = JSON.parse(event.message);
        const typeId = normalizeFoodId(data.typeId);
        new ItemStack(typeId); // Reject missing addon IDs immediately.
        if (!Number.isInteger(data.nutrition) || data.nutrition < 1 || data.nutrition > MAX_CUSTOM_NUTRITION) throw new Error('nutrition 必須為 1..10000 整數');
        if (!saveFoodOverride(typeId, data.nutrition, data.label)) throw new Error('最多 150 個虛擬食品設定');
        const food = foodOverrides.get(typeId);
        if (player) notify(player, `已註冊 ${food.label}，營養 ${food.nutrition}。`);
      } else if (event.id === 'ordertocook:config') {
        const data = JSON.parse(event.message);
        const server = event.sourceType === 'Server';
        saveWorldSettings(data, server || player?.commandPermissionLevel >= CommandPermissionLevel.Host,
          server || player?.commandPermissionLevel >= CommandPermissionLevel.Admin);
        if (player) notify(player, '伺服器餐廳設定已儲存。新刷新間隔於下次刷新後使用。');
      }
    } catch (error) { console.warn(`[OrderToCook] Config: ${error}`); if (player) notify(player, String(error)); }
  }, { namespaces: ['ordertocook'] });
}

system.beforeEvents.startup.subscribe(event => {
  registerCommands(event.customCommandRegistry, {
    isReady: () => ready,
    devEnabled: () => settings.devMode,
    rank: developmentRanking,
    newOrder: player => {
      const restaurant = developmentMachine(player);
      if (!restaurant) return '附近找不到打單機。';
      refreshRestaurantForCommand(restaurant);
      return '已刷新最近的打單機。';
    },
    newNpc: (player, easterEgg) => {
      const restaurant = developmentMachine(player);
      if (!restaurant) return '附近找不到打單機。';
      if (syncMenu(restaurant)) saveRestaurant(restaurant);
      const result = spawnWalkInAt(restaurant, loadedBlock(restaurant), easterEgg);
      if (getRestaurant(restaurant.id) === restaurant) saveRestaurant(restaurant);
      if (result === 'no_chair') return '找不到空椅子或可用的生成位置。';
      if (result === 'pending') return '顧客尚未出現。';
      const { x, y, z } = restaurant.location;
      return `已為打單機（${x}, ${y}, ${z}）召喚顧客。`;
    },
    removeNpc: player => {
      const removed = entities.removeNearbyCustomers(player);
      return removed ? `已移除附近 ${removed} 位顧客。` : '附近沒有顧客。';
    },
    customMenu,
    openSettings: player => safely(player, () => openSettings(player)),
    notify
  });
  event.blockComponentRegistry.registerCustomComponent('ordertocook:meal_tick', {
    onTick: event => { if (ready) dining.tickFood(event.block); }
  });
  const blocksHandledOnBreak = ['ordertocook:board', 'ordertocook:order_machine',
    DINING_BLOCK, LEGACY_DINING_BLOCK, 'ordertocook:takeout_bag'];
  event.blockComponentRegistry.registerCustomComponent('ordertocook:interact', {
    beforeOnPlayerPlace: event => {
      if (!ready) { event.cancel = true; return; }
      const typeId = event.permutationToPlace.type.id;
      if (typeId === 'ordertocook:order_machine') {
        const retained = getRestaurant(locationId(event.block.dimension.id, event.block.location));
        if (retained?.removing) {
          event.cancel = true;
          if (event.player) system.run(() => notify(event.player, '舊餐廳仍在保存帳簿或清理餐盤，請完成後再放置。'));
        }
        const maxAllowed = settings.maxOrderMachinesWithin24;
        if (hasMachinePlacementConflict(event.block, maxAllowed)) {
          event.cancel = true;
          if (event.player) system.run(() => {
            if (event.player.isValid) event.player.sendMessage({ rawtext: [
              { text: '§6[下單了]§r ' }, { translate: 'otc.error.machine_placement_conflict', with: [String(maxAllowed)] }
            ] });
          });
        }
      }
      if (typeId === 'ordertocook:refrigerator') {
        const upper = event.block.above();
        if (!upper?.isAir) { event.cancel = true; if (event.player) system.run(() => notify(event.player, '冰箱需要兩格高的空間。')); }
      }
      if (!event.cancel) capturePortablePlacement(event);
    },
    onPlace: event => system.run(() => { try { onPlace(event.block); } catch (error) { console.warn(`[OrderToCook] Place: ${error}`); } }),
    onBreak: event => {
      try {
        appliances?.onVisualBreak(event.block, event.brokenBlockPermutation);
        if (blocksHandledOnBreak.includes(event.brokenBlockPermutation.type.id)) onBreak(event);
      } catch (error) { console.warn(`[OrderToCook] Device break: ${error}`); }
    },
    onPlayerBreak: event => {
      if (!blocksHandledOnBreak.includes(event.brokenBlockPermutation.type.id)) {
        try { onBreak(event); } catch (error) { console.warn(`[OrderToCook] Break: ${error}`); }
      }
    }
  });
  event.blockComponentRegistry.registerCustomComponent('ordertocook:machine_timing', {
    onTick: event => tickMachine(event.block)
  });
  event.itemComponentRegistry.registerCustomComponent('ordertocook:use', {
    onUse: event => onUse(event.source, event.itemStack)
  });
  // Native BDS rejects onConsume on every non-food item sharing a component.
  event.itemComponentRegistry.registerCustomComponent('ordertocook:consume_bag', {
    onConsume: event => consumeBag(event.source, event.itemStack)
  });
});

world.beforeEvents.itemUse.subscribe(event => {
  if (event.itemStack?.typeId !== 'ordertocook:takeout_bag') return;
  if (!ready || !expiredBag(event.itemStack)) {
    event.cancel = true;
    system.run(() => safely(event.source, () => onUse(event.source, event.itemStack)));
  }
});

world.beforeEvents.playerInteractWithBlock.subscribe(event => {
  if (event.cancel) return;
  if (!ready) { if (isFridge(event.block) || isParcelDisplay(event.block) || event.block.typeId === 'ordertocook:stove') event.cancel = true; return; }
  const item = event.itemStack;
  const handled = handlesBlockInteraction(event.player, event.block);
  const preparedPlate = event.block.typeId === DINING_BLOCK && !isDiningPlate(event.block.permutation);
  const meal = preparedPlate ? undefined : dining.atBlock(event.block);
  if (meal && handled) {
    event.cancel = true;
    if (event.isFirstEvent) system.run(() => safely(event.player, () => collectDiningPlate(event.player, meal)));
    return;
  }
  if (handled && event.block.typeId === 'ordertocook:stove') {
    if (appliances.canOpenStove(event.player, event.block)) return;
    event.cancel = true;
    system.run(() => safely(event.player, () => interactBlock(event.player, event.block, { nativeEntryCancelled: true })));
    return;
  }
  if (handled && isFridge(event.block)) {
    // Ordinary use opens the native container; sneak-empty use opens its sorting form.
    const station = findStation(appliances.normalizeBlock(event.block));
    const compact = event.player.isSneaking && !item;
    if (!compact && station?.ownerId && appliances.canOpenFridge(event.player, event.block)) return;
    event.cancel = true;
    if (event.isFirstEvent) system.run(() => safely(event.player, () => interactBlock(event.player, event.block)));
    return;
  }
  if (handled || handlesUpgrade(event.player, event.block)) {
    event.cancel = true;
    // This before-event owns script dispatch. Do not dispatch again from the
    // component after native use: placing the last item can leave an empty hand.
    system.run(() => safely(event.player, () => interactBlock(event.player, event.block)));
    return;
  }
  // The block declined first. Keep the existing parcel item owner and its
  // complete native-stack move.
  const parcel = ['ordertocook:takeout_bag', 'ordertocook:food_plate'].includes(item?.typeId);
  if (parcel) {
    event.cancel = true;
    if (event.isFirstEvent) system.run(() => safely(event.player, () => placeParcel(event.player, event.block, event.blockFace)));
  }
});
world.beforeEvents.playerBreakBlock.subscribe(event => {
  if (!ready || !event.block.typeId.startsWith(PREFIX)) return;
  const block = appliances?.normalizeBlock(event.block) || event.block;
  const restaurant = isDiningPlate(event.block.permutation) ? dining.atBlock(block)?.restaurant
    : event.block.typeId === 'ordertocook:order_machine' ? getRestaurant(locationId(block.dimension.id, block.location)) : nearestRestaurant(block);
  const station = findStation(block);
  if ((restaurant && !canManage(event.player, restaurant)) || (!restaurant && station?.ownerId && station.ownerId !== event.player.id && !isAdmin(event.player))) {
    event.cancel = true; system.run(() => notify(event.player, '你不是這間餐廳的店主／員工。')); return;
  }
  if (event.block.typeId === 'ordertocook:order_machine' && restaurant) {
    try { restaurantNameIsDefault(restaurant); }
    catch {
      event.cancel = true;
      system.run(() => notify(event.player, '餐廳名稱資料無法讀取；已保留設備與存檔，請先修復資料。'));
      return;
    }
  }
  if (station?.progressEvents?.length) {
    event.cancel = true;
    system.run(() => {
      const current = findStation(block);
      const saved = reconcileStationProgress(current);
      notify(event.player, saved ? '個人進度已保存，請再拆除設備。' : '個人進度仍待保存；設備記錄已保留，稍後再試。');
    });
    return;
  }
  if (event.block.typeId === 'ordertocook:order_machine' && restaurant && (restaurant.active || restaurant.orders.some(order => ['accepted', 'packed'].includes(order.status)))) {
    event.cancel = true; system.run(() => notify(event.player, '先暫停營業，並完成或取消處理中的訂單，才可拆除打單機。'));
  }
});
function onPlayerPlace(event) {
  if (!ready || !event.block.typeId.startsWith(PREFIX)) return;
  const block = appliances?.normalizeBlock(event.block) || event.block;
  const id = locationId(block.dimension.id, block.location);
  const pending = pendingPlacements.get(id);
  pendingPlacements.delete(id);
  const portable = pending?.playerId === event.player.id && pending.typeId === block.typeId && pending.tick === system.currentTick ? pending.data : undefined;
  try {
    const station = getStation(block);
    station.ownerId = event.player.id;
    if (block.typeId === 'ordertocook:board' && portable) Object.assign(station, portable);
    saveStation(station);
    if (block.typeId === 'ordertocook:order_machine') {
      if (portable) {
        const restaurant = createRestaurant({ ...portable, id, dimensionId: block.dimension.id, location: block.location, config: { deliveryRate: settings.deliveryRate, refreshMs: settings.refreshMs, orderMachineUpgradeBoardHunger: settings.orderMachineUpgradeBoardHunger } });
        machineTiming.adopt(restaurant, orderTime());
        Object.assign(restaurant, portable, { pendingDishes: [] });
        machineTiming.placed(restaurant);
        queueProgressEvent(restaurant, event.player.id, { type: 'order_machine_placed' });
        saveRestaurant(restaurant);
        reconcileProgress(restaurant);
      } else getMachine(event.player, block, true);
    }
  } catch (error) {
    if (!portable) throw error;
    // A synchronous save failure must not consume the only portable snapshot.
    // Replacing the block normally does not emit destruction loot/onBreak.
    block.setType('minecraft:air');
    giveStack(event.player, pending.stack);
    try { deleteStation(id); } catch (cleanupError) { console.warn(`[OrderToCook] Placement record retained: ${cleanupError}`); }
    notify(event.player, '設備資料未能保存，已退回完整原物品，稍後再試。');
    console.warn(`[OrderToCook] Portable placement rolled back: ${error}`);
  }
}
world.afterEvents.playerPlaceBlock.subscribe(onPlayerPlace);
world.afterEvents.playerInventoryItemChange.subscribe(({ player }) => {
  if (ready) orderCarriers.add(player.id);
}, { includeItems: ORDER_CARRIER_ITEMS });
world.afterEvents.playerSpawn.subscribe(event => {
  if (!ready) return;
  orderCarriers.add(event.player.id);
  if (!event.initialSpawn) return;
  updateProgressRankings([event.player]);
  system.runTimeout(() => {
    const player = event.player;
    if (!player.isValid || player.getDynamicProperty('ordertocook:welcomed')) return;
    player.setDynamicProperty('ordertocook:welcomed', true);
    giveItems(player, 'ordertocook:guide', 1);
    notify(player, '已收到餐廳指南。合成打單機開始經營；本版為非官方移植 alpha。');
  }, 40);
});
world.afterEvents.playerLeave.subscribe(event => {
  interactionTicks.delete(event.playerId);
  activeHudPlayers.delete(event.playerId);
  orderCarriers.delete(event.playerId);
});
world.afterEvents.weatherChange.subscribe(event => {
  weatherByDimension.set(event.dimension.replace('minecraft:', ''), event.newWeather);
  if (ready) world.setDynamicProperty('ordertocook:weather', JSON.stringify([...weatherByDimension]));
});

world.afterEvents.entityLoad.subscribe(({ entity }) => {
  if (ready && entity.typeId === DINING_ENTITY) dining.retireLoadedActor(entity);
});

world.afterEvents.worldLoad.subscribe(() => {
  try {
    initStore(stationChanged);
    const rawSettings = world.getDynamicProperty(WORLD_SETTINGS);
    if (rawSettings !== undefined) {
      if (typeof rawSettings !== 'string') throw new Error('Expected settings JSON string');
      const saved = JSON.parse(rawSettings);
      if (!saved || typeof saved !== 'object' || Array.isArray(saved)) throw new Error('Expected settings object');
      // Old saves and invalid field types fail safe to the Java default. Do not
      // repair/write the saved document during load; preserve recovery evidence.
      settings = { ...settings, ...saved, devMode: saved.devMode === true, customMultipleCustomerSkins: typeof saved.customMultipleCustomerSkins === 'boolean' ? saved.customMultipleCustomerSkins : DEFAULT_CONFIG.customMultipleCustomerSkins, deliveryRate: isDeliveryRate(saved.deliveryRate) ? saved.deliveryRate : Number(DEFAULT_CONFIG.deliveryRate), maxOrderMachinesWithin24: isMachineLimit(saved.maxOrderMachinesWithin24) ? Math.max(1, saved.maxOrderMachinesWithin24) : Number(DEFAULT_CONFIG.maxOrderMachinesWithin24), countertopConsumeLeather: typeof saved.countertopConsumeLeather === 'boolean' ? saved.countertopConsumeLeather : DEFAULT_CONFIG.countertopConsumeLeather };
    }
    setRestaurantSettings(restaurantSettingOverrides(settings));
    machineTiming = createMachineTiming({ world, saveRestaurant, getRestaurant,
      refresh: (restaurant, block) => {
        if (syncMenu(restaurant)) saveRestaurant(restaurant);
        refreshMachineOrders(restaurant, block);
        return true;
      },
      arrive: (restaurant, block) => {
        if (syncMenu(restaurant)) saveRestaurant(restaurant);
        if (Math.random() >= getWalkInChance(restaurant) || !nearbyStations(restaurant.dimensionId, restaurant.location, 24, 'ordertocook:chair', { shape: 'cylinder', halfHeight: 8 }).length) return false;
        spawnWalkInAt(restaurant, block);
        // Generation consumed an ID and updatedAt, even when its new offer was
        // withdrawn. Persist that bookkeeping and any simultaneous refresh.
        return true;
      }
    });
    const time = orderTime();
    for (const restaurant of restaurants()) {
      let changed = machineTiming.adopt(restaurant, time);
      for (const order of restaurant.orders || []) changed = adoptOrderDeadline(order, time) || changed;
      if (changed) saveRestaurant(restaurant);
    }
    const rawFoods = world.getDynamicProperty('ordertocook:food_overrides');
    if (typeof rawFoods === 'string') for (const food of JSON.parse(rawFoods)) foodOverrides.set(food.typeId, food);
    for (const key of world.getDynamicPropertyIds()) {
      if (!key.startsWith('ordertocook:food_override:')) continue;
      try {
        const food = JSON.parse(String(world.getDynamicProperty(key)));
        if (food.typeId && Number.isInteger(food.nutrition) && food.nutrition > 0) foodOverrides.set(food.typeId, food);
      } catch (error) { console.warn(`[OrderToCook] Invalid virtual food entry ${key}; preserved unchanged. ${error}`); }
    }
    const rawWeather = world.getDynamicProperty('ordertocook:weather');
    if (typeof rawWeather === 'string') for (const [id, weather] of JSON.parse(rawWeather)) if (!weatherByDimension.has(id)) weatherByDimension.set(id, weather);
    const smoking = createSmokingRecipeRegistry({ hasItem: id => !!ItemTypes.get(id) });
    const context = { world, system, getStation, getStationById, findStation, saveStation, deleteStation, stations, getRestaurant, restaurants, saveRestaurant, notify, canUseStation, smokingRecipes: smoking.recipes, food: { isFood: stack => !!foodFromStack(stack) }, onCustomerInteract: customerInteract, orderTime,
      customCustomerSkins: () => settings.customMultipleCustomerSkins,
      onCustomerReactionFinished: (restaurantId, orderId) => dining?.finishReaction(restaurantId, orderId) };
    progression = createProgressionService({ getProfile, saveProfile, restaurants, saveRestaurant, saveStation,
      onUnlock: (playerId, definitions) => {
        const player = world.getAllPlayers().find(value => value.id === playerId);
        if (player?.isValid) for (const definition of definitions) notify(player, `進度達成：${definition.title}`);
      }
    });
    appliances = createApplianceService(context);
    entities = createEntityService(context);
    dining = createDiningService({ ...context, BlockPermutation, ItemStack, canManage, settleMealBonus,
      getCustomerSeat: entity => entities.getCustomerSeat?.(entity),
      resumeCustomerMeal: (...args) => entities.resumeCustomerMeal?.(...args),
      interruptCustomerMeal: (...args) => entities.interruptCustomerMeal?.(...args)
    });
    ready = true;
    for (const id of ['overworld', 'nether', 'the_end']) {
      for (const actor of world.getDimension(id).getEntities({ type: DINING_ENTITY })) dining.retireLoadedActor(actor);
    }
    for (const player of world.getAllPlayers()) orderCarriers.add(player.id);
    for (const station of stations()) {
      if (isParcelDisplay(station) && !station.nativeParcel) pendingLegacyDisplays.add(station.id);
    }
    adoptLegacyDisplays();
    initOrderVisuals();
    appliances.init?.();
    entities.init?.();
    system.runInterval(tickRestaurants, 20);

    system.runInterval(() => { if (ready) dining.tick(); }, 5);
    system.runInterval(updateHud, 10);
    registerConfiguration();
    requestFoodCatalogs();
    // Recipe suppliers announce after their own worldLoad and answer this one
    // deferred request. Both startup orders work without polling or saved caches.
    system.afterEvents.scriptEventReceive.subscribe(event => {
      if (!ready || event.id !== 'ordertocook:smoking_recipes_v1' || event.sourceType !== 'Server') return;
      try {
        const result = smoking.registerProvider(JSON.parse(event.message));
        if (!result.ok) console.warn(`[OrderToCook] Smoking provider rejected: ${result.reason}`);
      } catch (error) { console.warn(`[OrderToCook] Invalid smoking provider message: ${error}`); }
    }, { namespaces: ['ordertocook'] });
    system.run(() => system.sendScriptEvent('ordertocook:request_smoking_recipes_v1', JSON.stringify({ version: 1 })));
    console.warn('[OrderToCook] Bedrock 26.60 alpha loaded. Server API 2.11; native refrigerator containers require Upcoming Creator Features.');
  } catch (error) { console.error(`[OrderToCook] Initialization stopped; saved data was preserved. ${error}`); }
});

// Headless native-engine tests import these same adapters. No test hooks are
// exposed through chat, commands, script events or a separately installable pack.
export function getQaHooks() {
  return { ready, capturePortablePlacement, onPlayerPlace, entities, appliances, dining, progression, guideForm, boardForm, machineForm, shopTypeForm, foodFromStack, syncMenu, orderBody, parcelFor, updateHud, progressForm, recordProgress, reconcileProgress, updateProgressRankings, reconcileStationProgress, upgradeForm, getMachine, acceptWithTicket, countertopForm, prepareOrderAtCountertop, pickupDisplay, placeParcel, customerInteract, collectDiningPlate, tickRestaurants, tickMachine, machineTiming, refreshMachineOrders, syncPrinter, itemOrder, onPlace, onBreak, shelfInteract, upgradeAppliance, canUseStation };
}
