// SPDX-License-Identifier: GPL-3.0-only
// Loads the shipped main/core/store/inventory/dining source with isolated native
// doubles. This checks adapter transactions, not native GUI or actual disk IO.
import { mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { FakeItem, FakePlayer, FakePermutation, FakeMolangVariableMap, makeEnvironment, place } from './appliances.harness.js';

let sequence = 0;
const scripts = new URL('../runtime/BP/scripts/', import.meta.url);
const signal = () => ({ subscriptions: [], subscribe(fn) { this.subscriptions.push(fn); return fn; } });
const signals = () => new Proxy({}, { get(target, name) { return target[name] ||= signal(); } });

export async function mainFixture(savedProperties = [], { captureErrors = false, deliveryResolver = () => ({ status: 'unloaded' }), beforeWorldLoad } = {}) {
  const env = makeEnvironment();
  const properties = new Map(savedProperties);
  env.world.messages = [];
  env.world.sendMessage = message => env.world.messages.push(message);
  env.world.getDynamicPropertyIds = () => [...properties.keys()];
  env.world.getDynamicProperty = id => properties.get(id);
  const getEntity = env.world.getEntity.bind(env.world);
  env.world.getEntity = id => env.world.players.find(player => player.id === id) ?? getEntity(id);
  let failProperty;
  env.world.setDynamicProperty = (id, value) => {
    if (failProperty?.(id, value)) { failProperty = undefined; throw Error('simulated native persistence failure'); }
    if (value === undefined) properties.delete(id); else properties.set(id, value);
  };
  env.system.beforeEvents = signals(); env.system.afterEvents = signals();
  const scriptEvents = [], installedItems = new Set();
  env.system.sendScriptEvent = (id, message) => {
    scriptEvents.push({ id, message });
    for (const fn of env.system.afterEvents.scriptEventReceive.subscriptions) fn({ id, message, sourceType: 'Server' });
  };
  const originalGetBlock = env.dimension.getBlock.bind(env.dimension);
  env.dimension.getBlock = location => {
    const block = originalGetBlock(location);
    block.above = (amount = 1) => env.dimension.getBlock({ ...block.location, y: block.location.y + amount });
    return block;
  };
  const player = new FakePlayer(env.dimension, { x: 1.5, y: 0, z: 1.5 });
  player.getGameMode = () => 'Survival';
  env.world.players.push(player);
  const native = { world: env.world, system: env.system, ItemStack: FakeItem, MolangVariableMap: FakeMolangVariableMap,
    ItemTypes: { get: id => id.startsWith('minecraft:') || id.startsWith('ordertocook:') || installedItems.has(id) ? { id } : undefined },
    CommandPermissionLevel: { Admin: 2, Host: 3 }, CustomCommandStatus: { Success: 0, Failure: 1 },
    CustomCommandParamType: { Enum: 'Enum', Integer: 'Integer' },
    EquipmentSlot: { Feet: 'Feet', Legs: 'Legs', Chest: 'Chest', Head: 'Head', Offhand: 'Offhand' },
    BlockPermutation: FakePermutation, GameMode: { Creative: 'Creative', Survival: 'Survival' } };
  const key = `__otcMainTests${++sequence}`;
  const endings = [], interruptions = [];
  const formResponses = [], forms = [], textResponses = [], errors = [];
  let applianceContext, entityContext;
  const stubs = {
    createEntityService: context => { entityContext = context; return { init() {}, spawnCustomer() {}, cleanupOrder() {}, onBlockBreak() {}, onBlockInteract() { return false; },
      resolveDeliveryDestination: (...args) => deliveryResolver(...args),
      finishCustomer: (...args) => {
        endings.push(args);
        for (const entity of env.dimension.getEntities({ type: 'ordertocook:customer' })) {
          if (entity.getDynamicProperty('ordertocook:order_id') === args[0]) entity.setProperty('ordertocook:action', args[1].action);
        }
      }, resumeCustomerMeal() {},
      interruptCustomerMeal: (...args) => interruptions.push(args),
      getCustomerSeat: entity => entity?.qaChair || chair }; },
    createApplianceService: context => { applianceContext = context; return { init() {}, onPlace() {}, onBreak() {}, onVisualBreak() {}, onInteract() { return false; }, handlesInteraction() { return false; }, canOpenStove() { return false; }, getStorage() {}, normalizeBlock: block => block }; },
    notify: (who, text) => who.sendMessage(text),
    choose: async (...args) => { forms.push(args); const response = formResponses.shift(); return typeof response === 'function' ? response(...args) : response; },
    chooseScreen: (player, _screen, title, body, buttons) => stubs.choose(player, title, body, buttons),
    guiTexture: name => `textures/ordertocook/gui/${name}`,
    settingsInput: async (...args) => { forms.push(args); const response = formResponses.shift(); return typeof response === 'function' ? response(...args) : response; },
    textInput: async (...args) => { forms.push(args); const result = textResponses.shift(); return typeof result === 'function' ? result(...args) : result === undefined ? undefined : String(result).trim(); },
    safely: (who, fn) => {
      const result = Promise.resolve().then(fn);
      return captureErrors ? result.catch(error => { errors.push(error); who.sendMessage('Operation failed'); }) : result;
    },
  };
  const directory = await mkdtemp(join(tmpdir(), 'otc-main-test-'));
  globalThis[key] = { native, stubs };
  const loaded = new Set();
  function modulePath(name) { return join(directory, name.replace(/\.js$/, '.mjs')); }
  async function stageModule(name) {
    if (loaded.has(name)) return;
    let source = await readFile(new URL(name, scripts), 'utf8');
    const imports = [...source.matchAll(/import\s+\{([^}]+)\}\s+from\s+['"]([^'"]+)['"];?/g)];
    for (const match of imports) {
      const [, bindings, specifier] = match;
      let replacement;
      if (specifier === '@minecraft/server') replacement = `const {${bindings}} = globalThis.${key}.native;`;
      else if (['./entities.js', './appliances.js', './ui.js'].includes(specifier)) replacement = `const {${bindings}} = globalThis.${key}.stubs;`;
      else if (specifier.startsWith('./')) {
        await stageModule(specifier.slice(2));
        replacement = `import {${bindings}} from '${specifier.replace(/\.js$/, '.mjs')}';`;
      } else throw Error(`Unmocked import ${specifier}`);
      source = source.replace(match[0], replacement);
    }
    const target = modulePath(name);
    await mkdir(dirname(target), { recursive: true });
    await writeFile(target, source);
    loaded.add(name);
  }
  let main, store, core;
  try {
    // Keep one small module file per dependency instead of nesting encoded copies in every import.
    await stageModule('main.js');
    [main, store, core] = await Promise.all(
      ['main.js', 'store.js', 'core.js'].map(name => import(pathToFileURL(modulePath(name)))));
  } finally {
    delete globalThis[key];
    await rm(directory, { recursive: true, force: true });
  }
  const blockComponents = new Map(), itemComponents = new Map(), commands = new Map(), commandEnums = new Map();
  for (const fn of env.system.beforeEvents.startup.subscriptions) fn({
    blockComponentRegistry: { registerCustomComponent: (id, value) => blockComponents.set(id, value) },
    itemComponentRegistry: { registerCustomComponent: (id, value) => itemComponents.set(id, value) },
    customCommandRegistry: {
      registerCommand: (definition, run) => commands.set(definition.name, { definition, run }),
      registerEnum: (name, values) => commandEnums.set(name, values)
    }
  });
  beforeWorldLoad?.(env);
  for (const fn of env.world.afterEvents.worldLoad.subscriptions) fn();
  const hooks = main.getQaHooks();
  const fixture = { ...env, hooks, store, core, player, properties, commands, commandEnums,
    applianceContext, installedItems, scriptEvents, blockComponents, itemComponents,
    endings, interruptions, forms, formResponses, textResponses, errors, failWrite: predicate => { failProperty = predicate; } };
  if (!hooks.ready) return fixture;
  const machine = place(env, 'ordertocook:order_machine', { x: 0, y: 0, z: 0 });
  const chair = place(env, 'ordertocook:chair', { x: 2, y: 0, z: 2 }, { 'minecraft:cardinal_direction': 'south' });
  const restaurant = hooks.getMachine(player, machine);
  restaurant.menu = [{ typeId: 'minecraft:bread', label: '麵包', nutrition: 5 }];
  restaurant.config = { ...restaurant.config, deliveryRate: 0, tipNormalChance: 0, tipUrgentChance: 0 };
  const now = Date.now(), order = core.generateOrder(restaurant, now, () => 0.9999);
  core.acceptOrder(restaurant, order.id, { wall: now + 1, tick: env.system.currentTick }); core.packOrder(restaurant, order.id, { wall: now + 2, tick: env.system.currentTick });
  order.proof = 'native-like-order-proof'; order.platedVariant = 3; store.saveRestaurant(restaurant);
  const parcel = new FakeItem('ordertocook:food_plate');
  parcel.setDynamicProperty('ordertocook:restaurant', restaurant.id);
  parcel.setDynamicProperty('ordertocook:order_id', order.id);
  parcel.setDynamicProperty('ordertocook:proof', order.proof);
  player.container.setItem(0, parcel);
  const customer = env.dimension.spawnEntity('ordertocook:customer', { x: 2.5, y: 0.5625, z: 2.5 });
  const seat = env.dimension.spawnEntity('ordertocook:seat', customer.location);
  seat.getComponent('minecraft:rideable').addRider(customer);
  customer.setDynamicProperty('ordertocook:restaurant_id', restaurant.id);
  customer.setDynamicProperty('ordertocook:order_id', order.id);
  return { ...fixture, customer, chair, machine, restaurant, order, parcel,
    finishNativeReaction: (restaurantId = restaurant.id, orderId = order.id) => entityContext.onCustomerReactionFinished(restaurantId, orderId),
    linkage: { restaurantId: restaurant.id, orderId: order.id } };
}

export function itemCount(player, id) {
  let amount = 0;
  for (let slot = 0; slot < player.container.size; slot++) {
    const stack = player.container.getItem(slot);
    if (stack?.typeId === id) amount += stack.amount;
  }
  return amount;
}

export function balance(player) {
  return [1, 5, 20, 100, 10000].reduce((sum, value) => sum + itemCount(player, `ordertocook:chef_coin_${value}`) * value, 0);
}

// Exercise the registered production script-event gate, not a test-only setter.
export function configure(env, data, source = 'admin') {
  if (source === 'admin') env.player.tags.add('otc_admin');
  if (source === 'creative') env.player.getGameMode = () => 'Creative';
  for (const callback of env.system.afterEvents.scriptEventReceive.subscriptions) callback({
    id: 'ordertocook:config', message: JSON.stringify(data), sourceType: source === 'server' ? 'Server' : 'Entity',
    ...(source === 'server' ? {} : { sourceEntity: env.player })
  });
}
