// SPDX-License-Identifier: GPL-3.0-only
import test from 'node:test';
import assert from 'node:assert/strict';
import { mainFixture, itemCount } from './main.harness.js';
import { FakeItem, place } from './appliances.harness.js';

const visual = env => env.dimension.getEntities({ type: 'ordertocook:takeout_bag_visual' })[0];
const age = env => visual(env).getProperty('ordertocook:pose_age');

test('placing a signed delivery bag starts the display immediately and pickup removes it', async () => {
  const env = await mainFixture();
  env.order.type = 'delivery'; env.order.carrier = 'bag'; env.store.saveRestaurant(env.restaurant);
  const parcel = env.hooks.parcelFor(env.restaurant, env.order);
  env.player.container.setItem(0, parcel); env.player.isSneaking = true;
  const table = place(env, 'minecraft:stone', { x: 1, y: 0, z: 2 });
  env.hooks.placeParcel(env.player, table, 'Up');
  const bag = table.above(), proof = env.store.findStation(bag).proof;
  assert.equal(age(env), 0);
  assert.equal(itemCount(env.player, 'ordertocook:takeout_bag'), 0);
  assert.equal(proof, env.order.proof);
  const callbacks = env.system.callbacks.splice(0);
  env.system.currentTick += 10;
  for (const callback of callbacks) callback();
  assert.equal(age(env), 10);
  assert.equal(env.store.findStation(bag).bagMotion, undefined);
  assert.equal(env.order.status, 'packed');
  env.hooks.pickupDisplay(env.player, bag);
  assert.equal(bag.typeId, 'minecraft:air');
  assert.equal(visual(env), undefined);
  assert.equal(env.player.container.getItem(0).getDynamicProperty('ordertocook:proof'), proof);
});

test('an old in-flight bag migrates once and a chunk unload pauses its remaining motion', async () => {
  const env = await mainFixture();
  const restored = place(env, 'ordertocook:takeout_bag', { x: 4, y: 1, z: 0 }, { 'ordertocook:frame': 7 });
  env.hooks.onPlace(restored);
  assert.equal(age(env), 6);
  assert.equal(restored.permutation.getState('ordertocook:frame'), 0);
  env.system.currentTick++;
  const unloaded = visual(env);
  unloaded.remove();
  for (const callback of env.world.afterEvents.entityRemove.subscriptions) callback({ removedEntityId: unloaded.id });
  assert.deepEqual(env.store.findStation(restored).bagMotion, { age: 7 });
  env.system.currentTick += 100;
  env.hooks.tickRestaurants();
  assert.equal(age(env), 7);
  env.system.currentTick += 3;
  for (const callback of env.system.callbacks.splice(0)) callback();
  assert.equal(age(env), 10);
  assert.equal(env.store.findStation(restored).bagMotion, undefined);
});

test('countertop delivery output starts the same bag animation after the transaction commits', async () => {
  const env = await mainFixture();
  env.order.type = 'delivery'; env.order.carrier = 'bag'; env.order.status = 'accepted';
  env.order.items = [{ typeId: 'minecraft:bread', amount: 1 }];
  env.store.saveRestaurant(env.restaurant);
  env.player.container.setItem(0, new FakeItem('minecraft:bread'));
  const counter = place(env, 'ordertocook:countertop', { x: 1, y: 0, z: 2 });
  const shelf = place(env, 'ordertocook:shelf', { x: 1, y: 0, z: 3 });
  const supply = env.store.getStation(shelf); supply.supplies = 1; env.store.saveStation(supply);
  env.hooks.prepareOrderAtCountertop(env.player, counter, env.restaurant, env.order);
  const bag = counter.above();
  assert.equal(bag.typeId, 'ordertocook:takeout_bag');
  assert.equal(age(env), 0);
  assert.equal(env.order.status, 'packed');
  assert.equal(itemCount(env.player, 'minecraft:bread'), 0);
  assert.equal(supply.supplies, 0);
  assert.equal(env.store.findStation(bag).proof, env.order.proof);
  env.hooks.pickupDisplay(env.player, bag);
  assert.equal(itemCount(env.player, 'ordertocook:takeout_bag'), 1);
  assert.equal(env.player.container.getItem(0).getDynamicProperty('ordertocook:proof'), env.order.proof);
});
