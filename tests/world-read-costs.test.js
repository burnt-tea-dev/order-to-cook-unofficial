// SPDX-License-Identifier: GPL-3.0-only
// Exact calls through shipped store/appliance code with native IO doubles.
// These budgets establish redundant-read removal, not native MSPT/TPS gains.
import test from 'node:test';
import assert from 'node:assert/strict';
import { mainFixture } from './main.harness.js';
import { appliances, makeEnvironment, place } from './appliances.harness.js';

async function restaurantsFixture(entries) {
  const env = await mainFixture(); env.store.deleteRestaurant(env.restaurant.id);
  const records = entries.map(([id, x, z = 0, dimensionId = env.dimension.id]) => {
    const location = { x, y: 64, z }, record = env.core.createRestaurant({ id, ownerId: id, dimensionId, location });
    env.store.saveRestaurant(record);
    if (dimensionId === env.dimension.id) place(env, 'ordertocook:order_machine', location);
    return record;
  });
  const get = env.dimension.getBlock.bind(env.dimension), modes = new Map(), reads = [];
  env.dimension.getBlock = location => {
    reads.push({ ...location }); const mode = modes.get(location.x);
    if (mode === 'unloaded') throw Error('chunk unavailable');
    if (mode === 'missing') return undefined;
    if (mode === 'removed') return { typeId: 'minecraft:air' };
    return get(location);
  };
  const query = { dimension: env.dimension, location: { x: 0, y: 64, z: 0 } };
  return { ...env, records, modes, reads, query,
    nearest() { reads.length = 0; return env.store.nearestRestaurant(query); } };
}

test('nearest restaurant stops native reads at the first valid distance-sorted candidate', async () => {
  // The larger set is a synthetic lookup fixture, not simulated players or a
  // claim that placement rules admit this density in an ordinary new world.
  const env = await restaurantsFixture(Array.from({ length: 20 }, (_, index) => [`r${index}`, 20 - index]));
  assert.equal(env.nearest(), env.records[19]); assert.equal(env.reads.length, 1);
  const ties = await restaurantsFixture([['west', -2], ['east', 2]]);
  assert.equal(ties.nearest(), ties.records[0]); assert.deepEqual(ties.reads.map(p => p.x), [-2]);
});

test('nearest lookup retries unavailable candidates and rechecks load state on every call', async () => {
  const env = await restaurantsFixture([['outside', 25], ['other-world', 0, 0, 'minecraft:nether'], ['far', 3], ['middle', 2], ['near', 1]]);
  env.modes.set(1, 'unloaded'); env.modes.set(2, 'removed');
  assert.equal(env.nearest(), env.records[2]); assert.equal(env.reads.length, 3);
  env.modes.set(3, 'missing'); assert.equal(env.nearest(), undefined); assert.equal(env.reads.length, 3);
  env.modes.delete(1); assert.equal(env.nearest(), env.records[4]);
  assert.ok(env.reads.every(p => p.x >= 1 && p.x <= 3), 'dimension/radius filtering precedes world reads');
  env.records[4].location.x = 24; place(env, 'ordertocook:order_machine', env.records[4].location);
  assert.equal(env.nearest(), env.records[4]); assert.equal(env.reads.at(-1).x, 24, 'the radius boundary remains inclusive');
});

test('nearest lookup sees canonical rollback, metadata changes and membership without a cache', async () => {
  const env = await restaurantsFixture([['near', 1], ['far', 20]]), stale = env.records[0];
  stale.location.x = 100; env.records[1].ownerId = 'new-owner';
  assert.equal(env.nearest(), env.records[1]); assert.equal(env.nearest().ownerId, 'new-owner');
  env.failWrite(key => key === 'ordertocook:r:near');
  assert.throws(() => env.store.saveRestaurant(stale), /persistence failure/);
  const canonical = env.store.getRestaurant('near'); assert.notEqual(canonical, stale);
  assert.equal(env.nearest(), canonical); assert.equal(canonical.location.x, 1);
  env.store.deleteRestaurant('near'); assert.equal(env.nearest(), env.records[1]);
});

test('main permissions still follow the nearest live owner and immediate staff changes', async () => {
  const env = await mainFixture(), shelf = place(env, 'ordertocook:shelf', { x: 3, y: 0, z: 0 });
  const station = env.store.getStation(shelf); station.ownerId = env.player.id; env.store.saveStation(station);
  const machine = place(env, 'ordertocook:order_machine', { x: 4, y: 0, z: 0 });
  const near = { ...structuredClone(env.restaurant), id: 'near', location: { ...machine.location }, ownerId: 'other-owner', staff: [], orders: [] };
  env.store.saveRestaurant(near);
  assert.equal(env.hooks.canUseStation(env.player, station), false, 'a farther owned restaurant or owned shelf cannot override the nearest owner');
  near.staff.push(env.player.id); assert.equal(env.hooks.canUseStation(env.player, station), true);
  near.staff.length = 0; assert.equal(env.hooks.canUseStation(env.player, station), false);
  machine.setType('minecraft:air'); assert.equal(env.hooks.canUseStation(env.player, station), true);
  machine.setType('ordertocook:order_machine'); assert.equal(env.hooks.canUseStation(env.player, station), false);
  near.staff.push(env.player.id); env.failWrite(key => key === 'ordertocook:r:near');
  assert.throws(() => env.store.saveRestaurant(near));
  assert.notEqual(env.store.getRestaurant('near'), near); assert.equal(env.hooks.canUseStation(env.player, station), false);
});

test('a transient visual property write retries using the live dishwasher phase', () => {
  const env = makeEnvironment(), service = appliances.createApplianceService(env.ctx);
  const block = place(env, 'ordertocook:dishwasher');
  service.onPlace(block);
  const station = env.ctx.getStation(block);
  const [actor] = env.dimension.getEntities({ type: 'ordertocook:dishwasher_visual' });
  const set = actor.setProperty.bind(actor);
  let failed = false;
  actor.setProperty = (name, value) => {
    if (!failed && name === 'ordertocook:phase') { failed = true; throw Error('temporary property write failure'); }
    set(name, value);
  };
  Object.assign(station.appliance, { phase: 2, plates: 2, remainingTicks: 30 });
  service.tick();
  assert.equal(failed, true);
  assert.equal(actor.getProperty('ordertocook:phase'), 0);
  env.system.currentTick = 1;
  service.tick();
  assert.equal(station.appliance.remainingTicks, 29);
  assert.equal(actor.getProperty('ordertocook:phase'), 2);
  assert.equal(actor.getProperty('ordertocook:pose_age'), 1);
});
