// SPDX-License-Identifier: GPL-3.0-only
import test from 'node:test';
import assert from 'node:assert/strict';
import { configure, mainFixture } from './main.harness.js';
import { FakeItem } from './appliances.harness.js';

const command = (env, name) => env.commands.get(`ordertocook:${name}`);
const settings = 'ordertocook:settings';
const playerSource = env => ({ sourceEntity: env.player });
const serverSource = { sourceType: 'Server' };

test('startup registers developer commands for hosts and custommenu for operators', async () => {
  const env = await mainFixture();
  assert.deepEqual([...env.commands.values()].map(({ definition }) => [definition.name, definition.permissionLevel]).sort(), [
    ['ordertocook:custommenu', 2], ['ordertocook:newnpc', 3], ['ordertocook:neworder', 3],
    ['ordertocook:rank', 3], ['ordertocook:removenpc', 3]
  ]);
  const queued = env.system.callbacks.length;
  configure(env, { devMode: true });
  assert.equal(env.properties.has(settings), false);
  for (const name of ['rank', 'neworder', 'newnpc', 'removenpc']) {
    assert.equal(command(env, name).run(playerSource(env)).status, 1);
  }
  assert.equal(env.system.callbacks.length, queued);

  configure(env, { devMode: true }, 'server');
  assert.equal(JSON.parse(env.properties.get(settings)).devMode, true);
  assert.match(command(env, 'rank').run(serverSource).message, /餐廳統計/);
  for (const name of ['neworder', 'newnpc', 'removenpc', 'custommenu']) {
    assert.match(command(env, name).run(serverSource).message, /只能由玩家/);
  }
  assert.equal(env.system.callbacks.length, queued);

  assert.equal(command(env, 'neworder').run(playerSource(env)).status, 0);
  assert.equal(env.restaurant.orders.filter(order => order.status === 'offered').length, 0);
  env.system.callbacks.at(-1)();
  assert.ok(env.restaurant.orders.some(order => order.status === 'offered'));
  assert.equal(env.order.status, 'packed');
});

test('newnpc accepts an omitted mode or caidan and rejects unknown modes', async () => {
  const env = await mainFixture();
  const { definition, run } = command(env, 'newnpc');
  assert.deepEqual(definition.optionalParameters, [{ name: 'ordertocook:npc_mode', type: 'Enum' }]);
  assert.deepEqual(env.commandEnums.get(definition.optionalParameters[0].name), ['caidan']);
  configure(env, { devMode: true }, 'server');
  const queued = env.system.callbacks.length;
  assert.equal(run(playerSource(env), 'true').status, 1);
  assert.equal(env.system.callbacks.length, queued);
  assert.equal(run(playerSource(env)).status, 0);
  assert.equal(run(playerSource(env), 'caidan').status, 0);
  assert.equal(env.system.callbacks.length, queued + 2);

  const spawned = [];
  env.hooks.entities.spawnCustomer = (restaurant, order) => {
    spawned.push(order);
    return env.customer;
  };
  const originalRandom = Math.random;
  Math.random = () => 0.99;
  try {
    for (const run of env.system.callbacks.slice(queued)) run();
  } finally { Math.random = originalRandom; }
  assert.deepEqual(spawned.map(order => [order.walkIn, order.easterEgg]), [[true, false], [true, true]]);
});

test('custommenu validates its mode and integer before writing the existing food overrides', async () => {
  const env = await mainFixture();
  const { definition, run } = command(env, 'custommenu');
  assert.deepEqual(definition.mandatoryParameters, [
    { name: 'ordertocook:menu_mode', type: 'Enum' }, { name: 'nutrition', type: 'Integer' }
  ]);
  assert.deepEqual(env.commandEnums.get(definition.mandatoryParameters[0].name), ['hand', 'inventory']);
  const queued = env.system.callbacks.length;
  for (const args of [[], ['hand'], ['offhand', 2], ['hand', '2'], ['hand', 1.5], ['hand', 0], ['hand', 10001]]) {
    assert.equal(run(playerSource(env), ...args).status, 1);
  }
  assert.equal(env.system.callbacks.length, queued);

  env.player.container.setItem(0, new FakeItem('minecraft:stick', 2));
  env.player.container.setItem(1, new FakeItem('minecraft:stone'));
  const override = item => env.properties.get(`ordertocook:food_override:minecraft:${item}`);
  assert.equal(run(playerSource(env), 'hand', 1).status, 0);
  env.system.callbacks.at(-1)();
  assert.equal(JSON.parse(override('stick')).nutrition, 1);
  assert.equal(override('stone'), undefined);

  assert.equal(run(playerSource(env), 'inventory', 10000).status, 0);
  env.system.callbacks.at(-1)();
  assert.equal(JSON.parse(override('stick')).nutrition, 10000);
  assert.equal(JSON.parse(override('stone')).nutrition, 10000);
  assert.equal(env.player.container.getItem(0).amount, 2);
});
