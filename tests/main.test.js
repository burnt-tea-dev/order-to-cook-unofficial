// SPDX-License-Identifier: GPL-3.0-only
import test from 'node:test';
import assert from 'node:assert/strict';
import { mainFixture, balance, itemCount } from './main.harness.js';
import { FakeItem, place } from './appliances.harness.js';

for (const isFirstEvent of [true, false]) {
  test(`registered menu-board click opens management with isFirstEvent=${isFirstEvent}`, async () => {
    const env = await mainFixture();
    const block = place(env, 'ordertocook:board', { x: 0, y: 0, z: 2 });
    env.player.container.setItem(0, undefined);
    const event = { player: env.player, block, isFirstEvent, cancel: false };
    for (const fn of env.world.beforeEvents.playerInteractWithBlock.subscriptions) fn(event);
    assert.equal(event.cancel, true);
    for (const fn of env.system.callbacks.splice(0)) await fn();
    assert.equal(env.forms.length, 1);
    assert.deepEqual(env.forms[0][1], { translate: 'otc.menu.title' });
  });

  test(`registered plate-shelf click inserts one clean plate with isFirstEvent=${isFirstEvent}`, async () => {
    const env = await mainFixture();
    const block = place(env, 'ordertocook:plate_shelf', { x: 0, y: 0, z: 2 });
    env.player.container.setItem(0, new FakeItem('ordertocook:clean_plate', 3));
    const event = { player: env.player, block, itemStack: env.player.container.getItem(0), isFirstEvent, cancel: false };
    for (const fn of env.world.beforeEvents.playerInteractWithBlock.subscriptions) fn(event);
    assert.equal(event.cancel, true);
    for (const fn of env.system.callbacks.splice(0)) await fn();
    assert.equal(env.store.getStation(block).supplies, 1);
    assert.equal(env.player.container.getItem(0).amount, 2);
    assert.equal(block.permutation.getState('ordertocook:plates'), 1);
  });
}

test('duplicate canceled clicks before and after deferred dispatch do not debit a second plate', async () => {
  const env = await mainFixture();
  const block = place(env, 'ordertocook:plate_shelf', { x: 0, y: 0, z: 2 });
  env.player.container.setItem(0, new FakeItem('ordertocook:clean_plate', 3));
  const event = { player: env.player, block, itemStack: env.player.container.getItem(0), isFirstEvent: false, cancel: false };
  for (let i = 0; i < 2; i++) {
    for (const fn of env.world.beforeEvents.playerInteractWithBlock.subscriptions) fn(event);
  }
  for (const fn of env.system.callbacks.splice(0)) await fn();
  for (const fn of env.world.beforeEvents.playerInteractWithBlock.subscriptions) fn(event);
  await Promise.resolve();
  assert.equal(env.store.getStation(block).supplies, 1);
  assert.equal(env.player.container.getItem(0).amount, 2);
});

for (const nativeReady of [false, true]) {
  test(`registered stove click ${nativeReady ? 'allows the ready native container' : 'defers pending storage to its owner'}`, async () => {
    const env = await mainFixture();
    const block = place(env, 'ordertocook:stove', { x: 0, y: 0, z: 2 });
    env.player.container.setItem(0, undefined);
    let permissionChecks = 0, ownerCalls = 0;
    env.hooks.appliances.handlesInteraction = () => true;
    // The separate appliance service owns permissions and native migration.
    // This test exercises the registered main routing against that interface.
    env.hooks.appliances.canOpenStove = (player, target) => {
      assert.equal(player, env.player); assert.equal(target, block);
      permissionChecks++; return nativeReady;
    };
    env.hooks.appliances.onInteract = (_player, target, options) => {
      assert.equal(target, block);
      assert.equal(options.nativeEntryCancelled, true);
      assert.equal(env.store.getStation(block).ownerId, env.player.id, 'the existing first interaction still claims ownership');
      ownerCalls++; return true;
    };
    const event = { player: env.player, block, isFirstEvent: false, cancel: false };
    for (const fn of env.world.beforeEvents.playerInteractWithBlock.subscriptions) fn(event);
    assert.equal(event.cancel, !nativeReady);
    for (const fn of env.system.callbacks.splice(0)) await fn();
    assert.equal(permissionChecks, 1);
    assert.equal(ownerCalls, nativeReady ? 0 : 1);
    assert.equal(env.forms.length, 0);
  });
}

test('ordinary machine dining accepts without a chair and issues its canonical ticket', async () => {
  const env = await mainFixture(); env.chair.setType('minecraft:air');
  const order = env.core.generateOrder(env.restaurant, Date.now(), () => 0.9999);
  env.store.saveRestaurant(env.restaurant);
  assert.equal(order.type, 'dine_in'); assert.equal(order.walkIn, false); assert.equal(order.status, 'offered');
  assert.equal(env.store.nearbyStations(env.restaurant.dimensionId, env.restaurant.location, 24, 'ordertocook:chair').length, 0);
  env.hooks.acceptWithTicket(env.player, env.restaurant, order);
  assert.equal(order.status, 'accepted');
  assert.equal(itemCount(env.player, 'ordertocook:order'), 1);
  const ticket = Array.from({ length: env.player.container.size }, (_, slot) => env.player.container.getItem(slot))
    .find(item => item?.typeId === 'ordertocook:order');
  assert.equal(ticket.getDynamicProperty('ordertocook:order_id'), order.id);
  assert.equal(ticket.getDynamicProperty('ordertocook:restaurant'), env.restaurant.id);
  assert.equal(itemCount(env.player, 'ordertocook:food_plate'), 1);
  assert.equal(balance(env.player), 0); assert.equal(env.restaurant.stats.completed, 0);
});

test('walk-in without a chair remains offered and does not consume or issue any item', async () => {
  const env = await mainFixture(); env.chair.setType('minecraft:air');
  const order = env.core.generateWalkInOrder(env.restaurant, Date.now(), () => 0.9999);
  env.store.saveRestaurant(env.restaurant);
  const before = Array.from({ length: env.player.container.size }, (_, slot) => env.player.container.getItem(slot));
  const stats = structuredClone(env.restaurant.stats);
  env.hooks.acceptWithTicket(env.player, env.restaurant, order);
  assert.equal(order.status, 'offered'); assert.equal(order.walkIn, true);
  assert.deepEqual(Array.from({ length: env.player.container.size }, (_, slot) => env.player.container.getItem(slot)), before);
  assert.deepEqual(env.restaurant.stats, stats);
  assert.equal(itemCount(env.player, 'ordertocook:order'), 0);
  assert.deepEqual(env.player.messages.at(-1), { translate: 'otc.order.chair_required' });
});

test('production handoff records one animation/plate and pays the canonical reward once', async () => {
  const env = await mainFixture();
  env.hooks.customerInteract(env.player, env.customer, env.linkage, { rng: () => 0.9999 });
  assert.equal(env.order.status, 'completed'); assert.equal(balance(env.player), env.order.paidReward);
  assert.equal(itemCount(env.player, 'ordertocook:food_plate'), 0);
  assert.equal(env.restaurant.pendingDishes.length, 1);
  assert.equal(env.order.meal.action, 6); assert.equal(env.endings.length, 1);
  env.player.container.setItem(5, env.parcel); env.player.selectedSlotIndex = 5;
  env.hooks.customerInteract(env.player, env.customer, env.linkage, { rng: () => { throw Error('replay rolled'); } });
  assert.equal(balance(env.player), env.order.paidReward);
  assert.equal(env.restaurant.pendingDishes.length, 1); assert.equal(env.endings.length, 1);
});

test('production boom selection persists the bonus separately from the initial payment', async () => {
  const env = await mainFixture(); env.restaurant.level = 2; env.store.saveRestaurant(env.restaurant);
  let at = 0; const values = [0.9999, 0.05, 0.9999];
  env.hooks.customerInteract(env.player, env.customer, env.linkage, { rng: () => values[at++] });
  assert.equal(env.order.meal.action, 5); assert.equal(env.order.boomBonus, 6);
  assert.equal(env.order.paidReward, env.order.reward);
  assert.equal(env.restaurant.stats.completed, 1); assert.equal(balance(env.player), env.order.paidReward);
  assert.equal(env.endings[0][1].finishAt - env.endings[0][1].startedAt, 6000);
});

test('wrong physical carrier type and wrong proof cannot complete the order', async () => {
  const env = await mainFixture();
  const wrongType = new FakeItem('ordertocook:takeout_bag');
  Object.assign(wrongType.properties, env.parcel.properties);
  env.player.container.setItem(0, wrongType);
  env.hooks.customerInteract(env.player, env.customer, env.linkage);
  assert.equal(env.order.status, 'packed'); assert.equal(balance(env.player), 0);
  const wrongProof = env.parcel.clone(); wrongProof.setDynamicProperty('ordertocook:proof', 'copied-from-other-order');
  env.player.container.setItem(0, wrongProof);
  env.hooks.customerInteract(env.player, env.customer, env.linkage);
  assert.equal(env.order.status, 'packed'); assert.equal(env.restaurant.pendingDishes.length, 0);
});

test('handoff native consume failure cannot leave a paid order or lose its parcel', async () => {
  const env = await mainFixture(); env.player.container.failNextSlot = 0;
  assert.throws(() => env.hooks.customerInteract(env.player, env.customer, env.linkage));
  const restored = env.store.getRestaurant(env.restaurant.id);
  assert.equal(restored.orders[0].status, 'packed'); assert.equal(restored.stats.completed, 0);
  assert.equal(env.player.container.getItem(0).getDynamicProperty('ordertocook:proof'), env.order.proof);
  assert.equal(balance(env.player), 0);
});

test('handoff native consume failure after accepting the write restores the exact proof', async () => {
  const env = await mainFixture(); const original = env.player.container.setItem.bind(env.player.container); let once = true;
  env.player.container.setItem = (slot, item) => { original(slot, item); if (once && item === undefined) { once = false; throw Error('consume accepted then threw'); } };
  assert.throws(() => env.hooks.customerInteract(env.player, env.customer, env.linkage));
  assert.equal(env.player.container.getItem(0).getDynamicProperty('ordertocook:proof'), env.order.proof);
  assert.equal(env.store.getRestaurant(env.restaurant.id).orders[0].status, 'packed');
  assert.equal(balance(env.player), 0);
});

test('failed canonical completion save rolls back the physical parcel before retry', async () => {
  const env = await mainFixture(); env.failWrite(id => id === `ordertocook:r:${env.restaurant.id}`);
  assert.throws(() => env.hooks.customerInteract(env.player, env.customer, env.linkage));
  const restored = env.store.getRestaurant(env.restaurant.id);
  assert.equal(restored.orders[0].status, 'packed'); assert.equal(restored.pendingDishes.length, 0);
  assert.equal(itemCount(env.player, 'ordertocook:food_plate'), 1); assert.equal(balance(env.player), 0);
  env.hooks.customerInteract(env.player, env.customer, env.linkage, { rng: () => 0.9999 });
  assert.equal(restored.orders[0].status, 'completed'); assert.equal(restored.stats.completed, 1);
});

test('dirty plate claim through production hook stays independent from order payout', async () => {
  const env = await mainFixture(); env.hooks.customerInteract(env.player, env.customer, env.linkage, { rng: () => 0.9999 });
  const meal = env.restaurant.pendingDishes[0], paid = balance(env.player);
  const foodBlock = env.dimension.getBlock(meal.location);
  for (let i = 0; i < 100; i++) env.hooks.dining.tickFood(foodBlock);
  env.finishNativeReaction();
  const block = env.dimension.getBlock({ x: Math.floor(meal.location.x), y: Math.floor(meal.location.y), z: Math.floor(meal.location.z) });
  env.hooks.collectDiningPlate(env.player, block); env.hooks.collectDiningPlate(env.player, block);
  assert.equal(itemCount(env.player, 'ordertocook:dirty_plate'), 1);
  assert.equal(balance(env.player), paid); assert.equal(env.restaurant.pendingDishes.length, 0);
});

test('occupied dining anchor rejects a fresh handoff before consuming or paying anything', async () => {
  const env = await mainFixture();
  env.restaurant.pendingDishes.push({ id: 'previous-meal', dimensionId: env.dimension.id, location: { x: 2.5, y: 1.0125, z: 3.5 }, status: 'dirty' });
  env.store.saveRestaurant(env.restaurant);
  env.hooks.customerInteract(env.player, env.customer, env.linkage);
  assert.equal(env.order.status, 'packed'); assert.equal(itemCount(env.player, 'ordertocook:food_plate'), 1);
  assert.equal(balance(env.player), 0); assert.equal(env.restaurant.stats.completed, 0);
  assert.deepEqual(env.player.messages.at(-1), { translate: 'otc.order.collect_plate' });
});

test('replaced machine cannot reopen a closing restaurant or accept a late physical handoff', async () => {
  const env = await mainFixture();
  env.restaurant.removing = true; env.restaurant.menu = [{ typeId: 'minecraft:bread', nutrition: 5, label: 'Do not rewrite' }];
  env.store.saveRestaurant(env.restaurant);
  assert.equal(env.hooks.getMachine(env.player, env.machine), env.restaurant);
  assert.equal(env.restaurant.menu[0].label, 'Do not rewrite');
  env.hooks.customerInteract(env.player, env.customer, env.linkage);
  assert.equal(env.order.status, 'packed'); assert.equal(balance(env.player), 0);
  assert.equal(itemCount(env.player, 'ordertocook:food_plate'), 1);
  assert.equal(env.hooks.canUseStation(env.player, env.machine), false);
});

test('parcel placement consumes exactly one physical carrier and pickup preserves its proof', async () => {
  const env = await mainFixture(); const table = place(env, 'minecraft:stone', { x: 1, y: 0, z: 2 });
  env.player.isSneaking = true;
  env.hooks.placeParcel(env.player, table, 'Up');
  assert.equal(itemCount(env.player, 'ordertocook:food_plate'), 0);
  assert.equal(table.above().typeId, 'ordertocook:food_plate_display');
  env.hooks.pickupDisplay(env.player, table.above());
  assert.equal(itemCount(env.player, 'ordertocook:food_plate'), 1);
  assert.equal(env.player.container.getItem(0).getDynamicProperty('ordertocook:proof'), env.order.proof);
  assert.equal(table.above().typeId, 'minecraft:air');
});

test('initial display-station persistence failure removes failed placement without consuming its parcel', async () => {
  const env = await mainFixture(); const table = place(env, 'minecraft:stone', { x: 1, y: 0, z: 2 });
  env.player.isSneaking = true; env.failWrite(id => id.startsWith('ordertocook:s:'));
  assert.throws(() => env.hooks.placeParcel(env.player, table, 'Up'));
  assert.equal(table.above().typeId, 'minecraft:air');
  assert.equal(itemCount(env.player, 'ordertocook:food_plate'), 1);
  assert.equal(env.store.findStation(table.above()), undefined);
});

test('parcel-placement consume exception after writing restores one carrier and no display', async () => {
  const env = await mainFixture(); const table = place(env, 'minecraft:stone', { x: 1, y: 0, z: 2 });
  env.player.isSneaking = true; const original = env.player.container.setItem.bind(env.player.container); let once = true;
  env.player.container.setItem = (slot, item) => { original(slot, item); if (once && !item) { once = false; throw Error('accepted then threw'); } };
  assert.throws(() => env.hooks.placeParcel(env.player, table, 'Up'));
  assert.equal(itemCount(env.player, 'ordertocook:food_plate'), 1);
  assert.equal(table.above().typeId, 'minecraft:air');
  assert.equal(env.store.findStation(table.above()), undefined);
});

test('native display destruction spills the complete carrier once; registered callbacks never reconstruct it', async () => {
  const env = await mainFixture();
  const plate = env.player.container.getItem(0);
  plate.nameTag = '保留完整餐盤'; plate.setLore(['拆除後保留']); plate.setDynamicProperty('test:batch', 'native-drop');
  env.player.container.setItem(0, plate); env.player.isSneaking = true;
  env.hooks.placeParcel(env.player, env.chair, 'Up');
  const block = env.chair.above(), brokenBlockPermutation = block.permutation;
  block.setType('minecraft:air');
  const component = env.blockComponents.get('ordertocook:interact');
  component.onBreak({ block, brokenBlockPermutation });
  component.onPlayerBreak({ block, brokenBlockPermutation });
  component.onBreak({ block, brokenBlockPermutation });
  assert.deepEqual(env.dimension.drops.map(row => structuredClone(row.stack)), [structuredClone(plate)]);
  assert.equal(itemCount(env.player, 'ordertocook:food_plate'), 0);
  assert.equal(env.store.findStation(block), undefined);
});

test('a native display emptied by another inventory move cannot mint a replacement from its order link', async () => {
  const env = await mainFixture(); env.player.isSneaking = true;
  env.hooks.placeParcel(env.player, env.chair, 'Up');
  const block = env.chair.above();
  block.getComponent('minecraft:inventory').container.moveItem(0, 3, env.player.container);
  env.hooks.pickupDisplay(env.player, block);
  env.hooks.tickRestaurants();
  const brokenBlockPermutation = block.permutation;
  block.setType('minecraft:air');
  env.hooks.onBreak({ block, brokenBlockPermutation });
  assert.equal(itemCount(env.player, 'ordertocook:food_plate'), 1);
  assert.equal(env.dimension.drops.length, 0);
});

test('failed pickup record cleanup restores the exact native carrier without a duplicate drop', async () => {
  const env = await mainFixture(); env.player.isSneaking = true;
  env.parcel.nameTag = '回復原物'; env.parcel.setLore(['原備註']); env.parcel.setDynamicProperty('test:batch', 'rollback');
  env.player.container.setItem(0, env.parcel);
  env.hooks.placeParcel(env.player, env.chair, 'Up');
  const block = env.chair.above();
  env.failWrite((id, value) => id.startsWith('ordertocook:s:') && value === undefined);
  assert.throws(() => env.hooks.pickupDisplay(env.player, block), /persistence failure/);
  assert.deepEqual(structuredClone(block.getComponent('minecraft:inventory').container.getItem(0)), structuredClone(env.parcel));
  assert.equal(itemCount(env.player, 'ordertocook:food_plate'), 0);
  assert.equal(env.dimension.drops.length, 0);
  env.hooks.pickupDisplay(env.player, block);
  assert.deepEqual(structuredClone(env.player.container.getItem(0)), structuredClone(env.parcel));
});

test('a pre-native link adopts once and never rebuilds after the adopted carrier leaves its slot', async () => {
  const before = await mainFixture();
  const location = { x: 1, y: 1, z: 0 };
  const oldDisplay = before.store.getStation(place(before, 'ordertocook:food_plate_display', location));
  Object.assign(oldDisplay, { restaurantId: before.restaurant.id, orderId: before.order.id, proof: before.order.proof, ownerId: before.player.id });
  before.store.saveStation(oldDisplay);

  let block, loaded = false;
  const env = await mainFixture(before.properties, {
    beforeWorldLoad(fixture) {
      block = place(fixture, oldDisplay.typeId, location);
      const getBlock = fixture.dimension.getBlock.bind(fixture.dimension);
      fixture.dimension.getBlock = position => {
        if (!loaded && position.x === location.x && position.y === location.y && position.z === location.z) return undefined;
        return getBlock(position);
      };
    }
  });
  env.player.container.setItem(0, undefined);
  const station = env.store.getStationById(oldDisplay.id);
  assert.equal(station.nativeParcel, undefined);
  env.hooks.tickRestaurants();
  assert.equal(station.nativeParcel, undefined);
  loaded = true;
  env.hooks.tickRestaurants();
  assert.equal(station.nativeParcel, true);
  const storage = block.getComponent('minecraft:inventory').container;
  assert.equal(storage.getItem(0).getDynamicProperty('ordertocook:proof'), before.order.proof);
  storage.moveItem(0, 4, env.player.container);
  env.hooks.tickRestaurants(); env.hooks.pickupDisplay(env.player, block);
  assert.equal(storage.getItem(0), undefined);
  assert.equal(itemCount(env.player, 'ordertocook:food_plate'), 1);
  assert.equal(env.dimension.drops.length, 0);
});

test('a failed old-display ownership save never adds native cargo beside its legacy recovery path', async () => {
  const env = await mainFixture(); env.player.container.setItem(0, undefined);
  const block = place(env, 'ordertocook:food_plate_display', { x: 1, y: 1, z: 0 });
  const station = env.store.getStation(block);
  Object.assign(station, { restaurantId: env.restaurant.id, orderId: env.order.id, proof: env.order.proof, ownerId: env.player.id });
  env.store.saveStation(station);
  env.failWrite(id => id.startsWith('ordertocook:s:'));
  assert.throws(() => env.hooks.pickupDisplay(env.player, block), /persistence failure/);
  assert.equal(block.getComponent('minecraft:inventory').container.getItem(0), undefined);
  assert.equal(env.store.findStation(block).nativeParcel, undefined);
  env.hooks.pickupDisplay(env.player, block);
  assert.equal(itemCount(env.player, 'ordertocook:food_plate'), 1);
  assert.equal(env.dimension.drops.length, 0);
});

test('display use cancels native container UI and retains the existing deferred pickup action', async () => {
  const env = await mainFixture(); env.player.isSneaking = true;
  env.hooks.placeParcel(env.player, env.chair, 'Up');
  const event = { player: env.player, block: env.chair.above(), isFirstEvent: true, cancel: false };
  for (const fn of env.world.beforeEvents.playerInteractWithBlock.subscriptions) fn(event);
  assert.equal(event.cancel, true);
});

test('production handoff commits personal earnings with the canonical completed order', async () => {
  const env = await mainFixture();
  env.hooks.customerInteract(env.player, env.customer, env.linkage, { rng: () => 0.9999 });
  const state = env.hooks.progression.getState(env.player.id);
  assert.equal(state.totals.earned, env.order.paidReward);
  assert.equal(state.totals.completed, 1);
  assert.ok(state.unlocked.first_order); assert.equal(state.unlocked.root, undefined);
  assert.equal(env.restaurant.progressLedger.players[env.player.id].earned, env.order.paidReward);
  env.player.container.setItem(5, env.parcel); env.player.selectedSlotIndex = 5;
  env.hooks.customerInteract(env.player, env.customer, env.linkage);
  env.hooks.progression.reconcilePlayer(env.player.id);
  assert.deepEqual(env.hooks.progression.getState(env.player.id), state);
});

test('a delayed profile write does not fail the paid order and catches up from its saved ledger', async () => {
  const env = await mainFixture();
  env.failWrite(id => id.startsWith('ordertocook:p:'));
  env.hooks.customerInteract(env.player, env.customer, env.linkage, { rng: () => 0.9999 });
  assert.equal(env.order.status, 'completed'); assert.equal(balance(env.player), env.order.paidReward);
  assert.equal(env.hooks.progression.getState(env.player.id).totals.earned, 0);
  assert.equal(env.hooks.reconcileProgress(env.restaurant), true);
  assert.equal(env.hooks.progression.getState(env.player.id).totals.earned, env.order.paidReward);
  env.hooks.reconcileProgress(env.restaurant);
  assert.equal(env.hooks.progression.getState(env.player.id).totals.completed, 1);
});

test('failed restaurant commit rolls back the pending personal ledger with the parcel', async () => {
  const env = await mainFixture();
  env.failWrite(id => id === 'ordertocook:r:' + env.restaurant.id);
  assert.throws(() => env.hooks.customerInteract(env.player, env.customer, env.linkage, { rng: () => 0.9999 }), /persistence failure/);
  const saved = env.store.getRestaurant(env.restaurant.id);
  assert.equal(saved.progressLedger, undefined);
  assert.equal(saved.orders.find(order => order.id === env.order.id).status, 'packed');
  assert.equal(env.hooks.progression.getState(env.player.id).totals.earned, 0);
  assert.equal(itemCount(env.player, 'ordertocook:food_plate'), 1);
});

test('restaurant removal retains an unacknowledged personal ledger for a later retry', async () => {
  const env = await mainFixture();
  env.failWrite(id => id.startsWith('ordertocook:p:'));
  env.hooks.customerInteract(env.player, env.customer, env.linkage, { rng: () => 0.9999 });
  const before = env.machine.permutation; env.machine.setType('minecraft:air');
  env.failWrite(id => id.startsWith('ordertocook:p:'));
  env.hooks.onBreak({ block: env.machine, brokenBlockPermutation: before });
  const saved = env.store.getRestaurant(env.restaurant.id);
  assert.ok(saved); assert.equal(saved.removing, true);
  assert.equal(saved.progressLedger.players[env.player.id].earned, env.order.paidReward);
  assert.equal(env.hooks.reconcileProgress(saved), true);
  assert.equal(env.hooks.progression.getState(env.player.id).totals.earned, env.order.paidReward);
});

test('one HUD update preserves delivery and washing without forced equipment inspection', async () => {
  const env = await mainFixture();
  env.order.type = 'delivery'; env.order.carrier = 'bag'; env.order.destination = { dimensionId: env.player.dimension.id, x: 100, y: 0, z: 100 };
  env.store.saveRestaurant(env.restaurant);
  env.player.viewedBlock = env.machine;
  env.hooks.appliances.getInspection = () => '設備讀數';
  env.hooks.appliances.getWashingProgress = () => undefined;
  env.hooks.updateHud();
  assert.match(env.player.messages.at(-1), /^§6外送 [^\n]+$/);
  env.hooks.appliances.getWashingProgress = () => '手洗進度';
  env.hooks.updateHud();
  assert.match(env.player.messages.at(-1), /^手洗進度\n§r§6外送/);
  assert.doesNotMatch(env.player.messages.at(-1), /設備讀數/);
});

test('unloaded crosshair targets do not hide delivery hints and idle HUD clears only once', async () => {
  const env = await mainFixture();
  env.order.type = 'delivery'; env.order.carrier = 'bag'; env.order.destination = { dimensionId: env.player.dimension.id, x: 100, y: 0, z: 100 };
  env.store.saveRestaurant(env.restaurant);
  env.player.getBlockFromViewDirection = () => { throw Error('chunk unavailable'); };
  env.hooks.updateHud();
  assert.match(env.player.messages.at(-1), /外送/);
  env.player.container.setItem(0, undefined);
  env.hooks.updateHud(); assert.equal(env.player.messages.at(-1), '');
  const count = env.player.messages.length; env.hooks.updateHud();
  assert.equal(env.player.messages.length, count);
});

test('placement unlocks only the actual placer and looking at a machine does not grant root', async () => {
  const env = await mainFixture();
  assert.equal(env.hooks.progression.getState(env.player.id).unlocked.root, undefined);
  for (const fn of env.world.afterEvents.playerPlaceBlock.subscriptions) fn({ block: env.machine, player: env.player });
  assert.ok(env.hooks.progression.getState(env.player.id).unlocked.root);
});

test('golden progress excludes known removed blocks but keeps valid distant registered machines', async () => {
  const env = await mainFixture();
  for (let i = 1; i <= 3; i++) {
    const machine = place(env, 'ordertocook:order_machine', { x: i * 30, y: 0, z: 0 });
    env.hooks.getMachine(env.player, machine);
  }
  env.dimension.getBlock({ x: 90, y: 0, z: 0 }).setType('minecraft:air');
  env.hooks.updateProgressRankings();
  assert.equal(env.hooks.progression.getState(env.player.id).unlocked.golden_restaurant, undefined);
  env.dimension.getBlock({ x: 90, y: 0, z: 0 }).setType('ordertocook:order_machine');
  env.hooks.updateProgressRankings();
  assert.ok(env.hooks.progression.getState(env.player.id).unlocked.golden_restaurant);
});

test('successful Lv.8 upgrade retries its persisted progress event without another payment', async () => {
  const env = await mainFixture();
  env.restaurant.level = 7; env.restaurant.config.orderMachineUpgradeBoardHunger = Array(9).fill(0);
  env.store.saveRestaurant(env.restaurant);
  env.player.container.setItem(10, new FakeItem('ordertocook:chef_coin_10000', 1));
  env.formResponses.push(0);
  env.failWrite(id => id.startsWith('ordertocook:p:'));
  await env.hooks.upgradeForm(env.player, env.machine, env.restaurant);
  assert.equal(env.store.getRestaurant(env.restaurant.id).level, 8);
  assert.equal(balance(env.player), 9200);
  assert.equal(env.hooks.progression.getState(env.player.id).unlocked.eight_star_restaurant, undefined);
  assert.equal(env.store.getRestaurant(env.restaurant.id).progressEvents.length, 1);
  env.hooks.tickRestaurants();
  assert.ok(env.hooks.progression.getState(env.player.id).unlocked.eight_star_restaurant);
  assert.equal(env.store.getRestaurant(env.restaurant.id).progressEvents.length, 0);
  assert.equal(balance(env.player), 9200);
});

test('actual placement progress survives a temporary profile failure and automatic retry', async () => {
  const env = await mainFixture();
  const machine = place(env, 'ordertocook:order_machine', { x: 30, y: 0, z: 0 });
  env.failWrite(id => id.startsWith('ordertocook:p:'));
  for (const fn of env.world.afterEvents.playerPlaceBlock.subscriptions) fn({ block: machine, player: env.player });
  assert.equal(env.hooks.progression.getState(env.player.id).unlocked.root, undefined);
  const restaurant = env.store.getRestaurant(env.store.locationId(machine.dimension.id, machine.location));
  assert.equal(restaurant.progressEvents.length, 1);
  env.hooks.tickRestaurants();
  assert.ok(env.hooks.progression.getState(env.player.id).unlocked.root);
  assert.equal(env.store.getRestaurant(restaurant.id).progressEvents.length, 0);
});

test('dishwasher upgrade retains its operation event and blocks removal until profile acknowledgement', async () => {
  const env = await mainFixture(), block = place(env, 'ordertocook:washingtable', { x: 5, y: 0, z: 0 });
  env.hooks.onPlace(block);
  env.player.container.setItem(0, new FakeItem('ordertocook:otc_upgrade_box', 1));
  env.failWrite(id => id.startsWith('ordertocook:p:'));
  assert.equal(env.hooks.upgradeAppliance(env.player, block), true);
  assert.equal(block.typeId, 'ordertocook:dishwasher');
  assert.equal(itemCount(env.player, 'ordertocook:otc_upgrade_box'), 0);
  assert.equal(env.store.findStation(block).progressEvents.length, 1);
  const event = { block, player: env.player, cancel: false };
  for (const fn of env.world.beforeEvents.playerBreakBlock.subscriptions) fn(event);
  assert.equal(event.cancel, true);
  while (env.system.callbacks.length) env.system.callbacks.shift()();
  assert.ok(env.hooks.progression.getState(env.player.id).unlocked.dishwasher);
  assert.equal(env.store.findStation(block).progressEvents.length, 0);
  const retry = { block, player: env.player, cancel: false };
  for (const fn of env.world.beforeEvents.playerBreakBlock.subscriptions) fn(retry);
  assert.equal(retry.cancel, false);
  assert.equal(itemCount(env.player, 'ordertocook:otc_upgrade_box'), 0);
});

test('personal progress form shows eleven entries and returns from details to the same list', async () => {
  const env = await mainFixture();
  env.formResponses.push(10, 0, 11);
  await env.hooks.progressForm(env.player);
  assert.equal(env.forms.length, 3);
  assert.equal(env.forms[0][3].length, 12);
  assert.match(env.forms[1][2], /吃完才解鎖/);
  assert.deepEqual(env.forms[1][3], ['返回個人進度', '關閉']);
  assert.equal(env.forms[2][1], '下單了 · 個人進度');
});

test('failed Lv.8 restaurant save refunds the upgrade and never creates a progress event', async () => {
  const env = await mainFixture();
  env.restaurant.level = 7; env.restaurant.config.orderMachineUpgradeBoardHunger = Array(9).fill(0);
  env.store.saveRestaurant(env.restaurant);
  env.player.container.setItem(10, new FakeItem('ordertocook:chef_coin_10000', 1));
  env.formResponses.push(0);
  env.failWrite(id => id === 'ordertocook:r:' + env.restaurant.id);
  await assert.rejects(env.hooks.upgradeForm(env.player, env.machine, env.restaurant), /persistence failure/);
  const saved = env.store.getRestaurant(env.restaurant.id);
  assert.equal(saved.level, 7); assert.equal(saved.progressEvents, undefined);
  assert.equal(balance(env.player), 10000);
  assert.equal(env.hooks.progression.getState(env.player.id).unlocked.eight_star_restaurant, undefined);
});

test('the existing guide opens chapter, topic and lesson forms with reversible navigation', async () => {
  const env = await mainFixture();
  // cover -> start -> setup -> first lesson -> next -> previous -> topic
  // -> cover -> close. No host-Cookery form is involved.
  env.formResponses.push(0, 0, 0, 0, 0, 1, 3, 7);
  await env.hooks.guideForm(env.player);
  assert.equal(env.forms.length, 8);
  const book = env.forms[0];
  assert.equal(book[3].length, 8, 'six chapter buttons, credits and close');
  assert.ok(JSON.stringify(book[1]).includes('Order To Cook'));
  assert.ok(JSON.stringify(env.forms[1][1]).includes('otc.guide.chapter.start.title'));
  assert.ok(JSON.stringify(env.forms[2][1]).includes('otc.guide.group.setup.title'));
  assert.ok(JSON.stringify(env.forms[3][2]).includes('otc.guide.page.placing_station.step1'));
  assert.ok(JSON.stringify(env.forms[4][2]).includes('otc.guide.page.first_menu.step3'));
  assert.ok(JSON.stringify(env.forms[5][2]).includes('otc.guide.page.placing_station.step2'));
  assert.ok(JSON.stringify(env.forms[7][2]).includes('otc.guide.ui.choose_chapter'));
});

test('registered native block removal returns one plate without paying or inventory writes', async () => {
  const env = await mainFixture(); env.hooks.customerInteract(env.player, env.customer, env.linkage, { rng: () => 0.9999 });
  env.hooks.dining.tick(); const meal = env.restaurant.pendingDishes[0];
  const block = env.dimension.getBlock({ x: Math.floor(meal.location.x), y: Math.floor(meal.location.y), z: Math.floor(meal.location.z) });
  const brokenBlockPermutation = block.permutation, paid = balance(env.player);
  block.setType('minecraft:air');
  const component = env.blockComponents.get('ordertocook:interact');
  component.onBreak({ block, brokenBlockPermutation }); component.onBreak({ block, brokenBlockPermutation });
  assert.equal(env.dimension.drops.filter(row => row.stack.typeId === 'ordertocook:dirty_plate').length, 1);
  assert.equal(itemCount(env.player, 'ordertocook:dirty_plate'), 0); assert.equal(balance(env.player), paid);
});

test('native dining block breaking checks its recorded restaurant permission', async () => {
  const env = await mainFixture(); env.hooks.customerInteract(env.player, env.customer, env.linkage, { rng: () => 0.9999 }); env.hooks.dining.tick();
  const meal = env.restaurant.pendingDishes[0];
  const block = env.dimension.getBlock({ x: Math.floor(meal.location.x), y: Math.floor(meal.location.y), z: Math.floor(meal.location.z) });
  env.restaurant.ownerId = 'someone-else';
  const event = { player: env.player, block, cancel: false };
  for (const callback of env.world.beforeEvents.playerBreakBlock.subscriptions) callback(event);
  assert.equal(event.cancel, true); assert.equal(env.restaurant.pendingDishes.length, 1);
});
