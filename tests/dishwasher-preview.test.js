// SPDX-License-Identifier: GPL-3.0-only
import test from 'node:test';
import assert from 'node:assert/strict';
import { appliances, FakeItem, FakePlayer, makeEnvironment, place, advance } from './appliances.harness.js';

const visual = block => block.dimension.getEntities({ type: 'ordertocook:dishwasher_visual' })[0];
const value = (block, state) => visual(block).getProperty(`ordertocook:${state}`);

function setup() {
  const env = makeEnvironment(), service = appliances.createApplianceService(env.ctx);
  const block = place(env, 'ordertocook:dishwasher');
  service.onPlace(block);
  const station = env.ctx.getStation(block), player = new FakePlayer(env.dimension);
  player.container.setItem(0, new FakeItem('ordertocook:dirty_plate', 2));
  player.viewedBlock = block;
  player.playSound = (id, options) => player.sounds.push({ id, ...options });
  player.sounds = [];
  env.world.players.push(player);
  return { env, service, block, station, player };
}

test('looking with a dirty plate previews the original drawer without moving inventory or saving gameplay state', () => {
  const { env, service, block, station, player } = setup();
  let saves = 0; env.ctx.saveStation = () => { saves++; };
  service.tick();
  assert.equal(value(block, 'phase'), 6);
  assert.equal(value(block, 'pose_age'), 0);
  const revision = value(block, 'pose_revision');
  advance(service, env, 24);
  assert.notEqual(value(block, 'pose_revision'), revision);
  assert.equal(value(block, 'pose_age'), 24);
  assert.equal(station.appliance.phase, 0);
  assert.equal(station.appliance.plates, 0);
  assert.equal(player.container.getItem(0).amount, 2);
  assert.equal(saves, 0);
  assert.equal(player.sounds.length, 1);
  const { volume, ...preview } = player.sounds[0];
  assert.ok(Math.abs(volume - 0.9) < 1e-12);
  assert.deepEqual(preview, { id: 'ordertocook:dishwasher_out', location: { x: 0.5, y: 0.6, z: 0.5 }, pitch: 1 });
  player.viewedBlock = undefined; advance(service, env, 2);
  assert.equal(value(block, 'phase'), 0);
  assert.equal(value(block, 'pose_age'), 0);
});

test('offhand preview closes on permission loss and never opens a working dishwasher', () => {
  const { env, service, block, player } = setup();
  player.container.setItem(0, undefined);
  const getComponent = player.getComponent.bind(player);
  player.getComponent = id => id === 'minecraft:equippable'
    ? { getEquipment: () => new FakeItem('ordertocook:dirty_plate') } : getComponent(id);
  service.tick(); assert.equal(value(block, 'phase'), 6);
  env.ctx.canUseStation = () => false;
  advance(service, env, 2); assert.equal(value(block, 'phase'), 0);
  env.ctx.canUseStation = () => true;
  player.getComponent = getComponent;
  player.container.setItem(0, new FakeItem('ordertocook:dirty_plate'));
  service.onInteract(player, block);
  assert.equal(value(block, 'phase'), 2);
  assert.equal(player.sounds.length, 1);
});

test('multiple viewers keep one shared preview open and a batch immediately replaces the preview', () => {
  const { env, service, block, station, player } = setup();
  const other = new FakePlayer(env.dimension);
  other.container.setItem(0, new FakeItem('ordertocook:dirty_plate'));
  other.viewedBlock = block;
  env.world.players.push(other);
  service.tick(); advance(service, env, 10);
  player.viewedBlock = undefined; advance(service, env, 2);
  assert.equal(value(block, 'phase'), 6);
  assert.equal(value(block, 'pose_age'), 0);
  service.onInteract(player, block);
  assert.equal(station.appliance.phase, 2);
  assert.equal(station.appliance.plates, 2);
  assert.equal(value(block, 'phase'), 2);
  assert.equal(value(block, 'plates'), 2);
  assert.equal(value(block, 'pose_age'), 0);
  advance(service, env, 2); assert.equal(value(block, 'phase'), 2);
});

test('restart clears the preview and recovery removes a display after its block is silently replaced', () => {
  const { env, service, block, station, player } = setup();
  service.tick(); advance(service, env, 10);
  assert.equal(value(block, 'phase'), 6);
  env.world.players = [];
  const restarted = appliances.createApplianceService(env.ctx);
  restarted.tick();
  assert.equal(value(block, 'phase'), 0);
  assert.equal(station.appliance.phase, 0);
  assert.equal(player.container.getItem(0).amount, 2);
  block.setType('minecraft:air');
  advance(restarted, env, 100);
  assert.equal(visual(block), undefined);
});

test('no idle dishwasher skips player reads and clears the previous preview session', () => {
  const empty = makeEnvironment(), emptyService = appliances.createApplianceService(empty.ctx);
  let emptyQueries = 0;
  empty.world.getAllPlayers = () => { emptyQueries++; return []; };
  emptyService.tick(); advance(emptyService, empty, 20);
  assert.equal(emptyQueries, 0);

  const { env, service, block, station, player } = setup();
  let queries = 0;
  env.world.getAllPlayers = () => { queries++; return env.world.players; };
  service.tick(); assert.equal(queries, 1); assert.equal(player.sounds.length, 1);
  service.onInteract(player, block);
  env.system.currentTick += 2; service.tick();
  assert.equal(queries, 1, 'working appliances have no preview and need no player inventory clones');
  advance(service, env, 92);
  assert.equal(station.appliance.phase, 5);
  assert.equal(value(block, 'phase'), 5);
  assert.equal(value(block, 'plates'), 2);
  service.onInteract(player, block);
  player.container.setItem(0, new FakeItem('ordertocook:dirty_plate'));
  advance(service, env, 14);
  env.system.currentTick += 2; service.tick();
  assert.equal(queries, 2); assert.equal(player.sounds.length, 2, 'returning to idle begins a fresh preview');
});
