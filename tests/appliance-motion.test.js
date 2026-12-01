// SPDX-License-Identifier: GPL-3.0-only
import test from 'node:test';
import assert from 'node:assert/strict';
import { dishwasherFrame } from '../runtime/BP/scripts/appliance_motion.js';
import { appliances, FakeItem, FakePlayer, makeEnvironment, place, advance } from './appliances.harness.js';

const state = (block, key) => block.permutation.getState(`ordertocook:${key}`);
test('dishwasher frames derive from saved phase and timer including the second wash loop', () => {
  assert.equal(dishwasherFrame({ phase: 2, remainingTicks: 30, plates: 16 }), 0);
  assert.equal(dishwasherFrame({ phase: 2, remainingTicks: 20, plates: 16 }), 5);
  assert.equal(dishwasherFrame({ phase: 3, remainingTicks: 70, plates: 16 }), 4);
  assert.equal(dishwasherFrame({ phase: 3, remainingTicks: 30, plates: 16 }), 4);
  assert.equal(dishwasherFrame({ phase: 4, remainingTicks: 12, plates: 16 }), 7);
  assert.equal(dishwasherFrame({ phase: 5, remainingTicks: 0, plates: 16 }), 15);
  assert.equal(dishwasherFrame({ phase: 1, remainingTicks: 7, plates: 0 }), 7);
  assert.equal(dishwasherFrame({ phase: 0, remainingTicks: 0, plates: 0 }), 0);
});

test('dishwasher unload and restart resume the persisted pose and generate no second batch', () => {
  const env = makeEnvironment(), player = new FakePlayer(env.dimension);
  let service = appliances.createApplianceService(env.ctx);
  const block = place(env, 'ordertocook:dishwasher'); service.onPlace(block); service.tick();
  const station = env.ctx.getStation(block);
  player.container.setItem(0, new FakeItem('ordertocook:dirty_plate', 16)); service.onInteract(player, block);
  advance(service, env, 10); assert.equal(state(block, 'frame'), 5);
  const oldGetBlock = env.dimension.getBlock;
  env.dimension.getBlock = () => undefined; advance(service, env, 200); env.dimension.getBlock = oldGetBlock;
  assert.equal(station.appliance.remainingTicks, 20);
  advance(service, env, 1); assert.equal(state(block, 'frame'), 5); advance(service, env, 20);
  assert.equal(station.appliance.phase, 3); advance(service, env, 10); assert.equal(state(block, 'frame'), 4);
  block.setPermutation(block.permutation.withState('ordertocook:frame', 0));
  service = appliances.createApplianceService(env.ctx); env.system.currentTick += 5000; service.tick();
  assert.equal(station.appliance.remainingTicks, 70); assert.equal(state(block, 'frame'), 4);
  advance(service, env, 94); assert.equal(station.appliance.phase, 5); assert.equal(state(block, 'frame'), 15);
  service.onInteract(player, block); assert.equal(state(block, 'frame'), 0); advance(service, env, 14);
  assert.equal(station.appliance.phase, 0); service.onInteract(player, block);
  assert.equal(player.container.getItem(0).typeId, 'ordertocook:clean_plate'); assert.equal(player.container.getItem(0).amount, 16);
  assert.equal(env.dimension.drops.length, 0);
});
