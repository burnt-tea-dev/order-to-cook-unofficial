// SPDX-License-Identifier: GPL-3.0-only
import test from 'node:test';
import assert from 'node:assert/strict';
import { appliances, FakeItem, makeEnvironment, place } from './appliances.harness.js';

test('stove publishes ignition on the processing tick and the renderer keeps that start between fuel changes', () => {
  const env = makeEnvironment(), service = appliances.createApplianceService(env.ctx);
  const block = place(env, 'ordertocook:stove', { x: 0, y: 0, z: 0 }, { 'minecraft:cardinal_direction': 'west' });
  service.onPlace(block);
  service.tick();
  const station = env.ctx.getStation(block);
  const inventory = service.getStorage(station);
  const [visual] = env.dimension.getEntities({ type: 'ordertocook:stove_visual' });
  const property = key => visual.getProperty(`ordertocook:${key}`);
  const legacyStates = block.permutation.getAllStates();
  assert.equal(visual.getRotation().y, 90);
  assert.equal(property('pose_age'), 20);
  inventory.setItem(0, new FakeItem('minecraft:beef', 2));
  inventory.setItem(3, new FakeItem('minecraft:stick', 2));
  env.system.currentTick = 1;
  service.tick();
  assert.equal(station.appliance.fireAnimationTicks, 20);
  assert.equal(property('pose_age'), 0);
  assert.equal(property('lit'), true);
  const revision = property('pose_revision');
  env.system.currentTick = 16;
  service.tick();
  assert.equal(property('fire_frame'), 1);
  assert.equal(property('pose_revision'), revision);
  env.system.currentTick = 21;
  service.tick();
  assert.equal(property('fire_frame'), 2);
  assert.equal(property('pose_age'), 20);
  for (const tick of [41, 61, 81, 101]) {
    env.system.currentTick = tick;
    service.tick();
  }
  assert.equal(inventory.getItem(3), undefined);
  assert.equal(station.appliance.litTime, 100);
  assert.equal(property('pose_age'), 0);
  assert.notEqual(property('pose_revision'), revision);
  assert.deepEqual(block.permutation.getAllStates(), legacyStates);
});
