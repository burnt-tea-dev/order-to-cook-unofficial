// SPDX-License-Identifier: GPL-3.0-only
// Generated-resource contracts, not a substitute for client visual inspection.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const root = new URL('../', import.meta.url);
const json = path => JSON.parse(readFileSync(new URL(path, root), 'utf8'));

test('customer actions have seven distinct original clips and no automatic completed-action replay', () => {
  const description = json('runtime/RP/entity/customer.entity.json')['minecraft:client_entity'].description;
  const states = json('runtime/RP/animation_controllers/customer.animation_controllers.json').animation_controllers['controller.animation.ordertocook.customer'].states;
  assert.equal(new Set(Array.from({ length: 7 }, (_, i) => description.animations[`action${i + 1}`])).size, 7);
  for (let action = 1; action <= 7; action++) {
    assert.deepEqual(states[`action_${action}`].animations, [`action${action}`]);
    assert.equal(JSON.stringify(states[`action_${action}`]).includes('all_animations_finished'), false);
  }
});

test('idle customers choose original standing or seated clips and roll again after a clip ends', () => {
  const controller = json('runtime/RP/animation_controllers/customer.animation_controllers.json').animation_controllers['controller.animation.ordertocook.customer'];
  for (const [name, next] of [['idle', 'idle_next'], ['idle_next', 'idle']]) {
    const state = controller.states[name];
    for (let variant = 1; variant <= 4; variant++) {
      assert.ok(state.animations.some(clip => clip[`waiting${variant}`] === `!v.idle_seated && v.idle_variant == ${variant}`));
      assert.ok(state.animations.some(clip => clip[`seated${variant}`] === `v.idle_seated && v.idle_variant == ${variant}`));
    }
    const transition = state.transitions.find(entry => next in entry)[next];
    assert.match(transition, /q\.state_time < v\.idle_length\) \? \{ return 0; \}; v\.idle_roll = math\.random\(0, 1\)/);
    assert.match(transition, /< 0\.55 \? 1 : \(v\.idle_roll < 0\.7 \? 2 : \(v\.idle_roll < 0\.85 \? 3 : 4\)\)/);
  }
});

test('stage zero uses original placed food and its maked clip rather than a plain clean plate', () => {
  const stage = json('runtime/RP/models/blocks/food_plate_display_0.geo.json')['minecraft:geometry'][0];
  const source = json('upstream/reference/common/src/main/resources/assets/ordertocook/geo/block/food_plate_placed.geo.json')['minecraft:geometry'][0];
  assert.deepEqual(stage.bones.map(bone => [bone.name, bone.parent, bone.pivot, (bone.cubes ?? []).map(cube => [cube.origin, cube.size])]),
    source.bones.map(bone => [bone.name, bone.parent, bone.pivot, (bone.cubes ?? []).map(cube => [cube.origin, cube.size])]));
  const description = json('runtime/RP/entity/dining_plate.entity.json')['minecraft:client_entity'].description;
  assert.equal(description.animations.placed, 'animation.ordertocook.food_plate_placed.maked');
  assert.deepEqual(description.scripts.animate, ['placed']);
  const placed = json('runtime/RP/animations/food_plate_placed.animation.json').animations[description.animations.placed];
  assert.equal(placed.animation_length, 0.5);
  assert.ok(placed.anim_time_update.includes('placement_age'));
  assert.deepEqual(placed.bones.group2.scale['0.1667'], [1.05, 1.05, 1.05]);
});

test('customer original bone tracks remain exact while action clocks seek and keep terminal invisibility', () => {
  const source = json('upstream/reference/common/src/main/resources/assets/ordertocook/animations/npc.transition.animation.json').animations;
  const converted = json('runtime/RP/animations/npc.transition.animation.json').animations;
  const description = json('runtime/RP/entity/customer.entity.json')['minecraft:client_entity'].description;
  const sourceClips = ['npc_sitspawn', 'npc_standspawn', 'npc_sittake', 'npc_standtake', 'npc_eat&boom', 'npc_eat&scale', 'npc_eat&scale_interrupt'];
  const unwrap = value => Array.isArray(value) ? value.map(unwrap) : value && typeof value === 'object'
    ? 'vector' in value ? unwrap(value.vector) : Object.fromEntries(Object.entries(value).map(([key, child]) => [key, unwrap(child)])) : value;
  for (const [index, clip] of sourceClips.entries()) {
    const animation = converted[description.animations[`action${index + 1}`]];
    assert.deepEqual(animation.bones, unwrap(source[clip].bones));
    assert.equal(animation.animation_length, source[clip].animation_length);
    assert.equal(animation.loop, 'hold_on_last_frame');
    assert.ok(animation.anim_time_update.includes('action_elapsed'));
  }
  const components = json('runtime/BP/entities/customer.json')['minecraft:entity'].components;
  assert.equal(components['minecraft:behavior.look_at_player'].look_distance, 8);
  assert.equal(components['minecraft:behavior.random_look_around'].priority, 9);
});
