// SPDX-License-Identifier: GPL-3.0-only
// Generated-resource contracts, not a substitute for client visual inspection.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const root = new URL('../', import.meta.url);
const json = path => JSON.parse(readFileSync(new URL(path, root), 'utf8'));
test('all dining stages use one valid entity atlas instead of block material names', () => {
  const plate = json('runtime/RP/models/entity/dining_plate.geo.json')['minecraft:geometry'];
  const atlas = readFileSync(new URL('runtime/RP/textures/ordertocook/entity/dining_plate_atlas.png', root));
  const width = atlas.readUInt32BE(16), height = atlas.readUInt32BE(20);
  assert.equal(plate.length, 41); assert.equal(width, 256); assert.equal(height, 256);
  for (const geometry of plate) {
    assert.equal(geometry.description.texture_width, width); assert.equal(geometry.description.texture_height, height);
    for (const entry of geometry.bones) for (const cube of entry.cubes) for (const face of Object.values(cube.uv)) {
      assert.equal(face.material_instance, undefined);
      for (let axis = 0; axis < 2; axis++) {
        const a = face.uv[axis], b = a + face.uv_size[axis];
        assert.ok(Math.min(a, b) >= 0 && Math.max(a, b) <= (axis ? height : width));
      }
    }
  }
  const entity = json('runtime/BP/entities/dining_plate.json')['minecraft:entity'];
  assert.equal(entity.components['minecraft:inventory'], undefined);
  assert.deepEqual(entity.components['minecraft:physics'], { has_gravity: false, has_collision: false });
  assert.deepEqual(entity.description.properties['ordertocook:stage'].range, [0, 40]);
  assert.deepEqual(json('runtime/BP/loot_tables/empty.json').pools, []);
});

test('customer actions have seven distinct original clips and no automatic completed-action replay', () => {
  const description = json('runtime/RP/entity/customer.entity.json')['minecraft:client_entity'].description;
  const states = json('runtime/RP/animation_controllers/customer.animation_controllers.json').animation_controllers['controller.animation.ordertocook.customer'].states;
  assert.equal(new Set(Array.from({ length: 7 }, (_, i) => description.animations[`action${i + 1}`])).size, 7);
  for (let action = 1; action <= 7; action++) {
    assert.deepEqual(states[`action_${action}`].animations, [`action${action}`]);
    assert.equal(JSON.stringify(states[`action_${action}`]).includes('all_animations_finished'), false);
  }
  assert.equal(JSON.stringify(states.select.on_entry).includes('animation_variant'), true);
  assert.equal(JSON.stringify(states.waiting.animations).includes('v.idle_variant'), true);
  assert.equal(JSON.stringify(states.waiting.animations).includes('q.property'), false);
  assert.equal(JSON.stringify(states.waiting_reset.on_entry).includes('math.random'), true);
  assert.ok(JSON.stringify(states.waiting_reset.on_entry).includes('0.55'));
  assert.ok(JSON.stringify(states.waiting_reset.on_entry).includes('0.7'));
  assert.ok(JSON.stringify(states.waiting_reset.on_entry).includes('0.85'));
  assert.equal(JSON.stringify(states.waiting.animations).includes('math.mod'), false);
});

test('stage zero uses original placed food and its maked clip rather than a plain clean plate', () => {
  const stage = json('runtime/RP/models/entity/dining_plate.geo.json')['minecraft:geometry'][0];
  const source = json('upstream/reference/common/src/main/resources/assets/ordertocook/geo/block/food_plate_placed.geo.json')['minecraft:geometry'][0];
  assert.deepEqual(stage.bones.map(bone => [bone.name, bone.parent, bone.pivot, bone.cubes.map(cube => [cube.origin, cube.size])]),
    source.bones.map(bone => [bone.name, bone.parent, bone.pivot, (bone.cubes ?? []).map(cube => [cube.origin, cube.size])]));
  const description = json('runtime/RP/entity/dining_plate.entity.json')['minecraft:client_entity'].description;
  assert.equal(description.animations.placed, 'animation.ordertocook.food_plate_placed.maked');
  assert.equal(description.scripts.animate[0].placed, "q.property('ordertocook:stage') == 0");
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
