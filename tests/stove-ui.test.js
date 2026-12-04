// SPDX-License-Identifier: GPL-3.0-only
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const uiDirectory = new URL('../runtime/RP/ui/', import.meta.url);
const read = path => JSON.parse(readFileSync(new URL(path, uiDirectory), 'utf8'));

test('stove panels use the seven native collection indices at their Java positions', () => {
  const ui = read('ordertocook_stove.json');
  const javaPositions = [[38, 17], [56, 17], [74, 17], [56, 53], [116, 35], [134, 35], [152, 35]];
  for (const [panel, [cropX, cropY]] of [
    [ui.otc_stove_slots, ui.otc_stove_background.uv],
    [ui.otc_stove_pocket_slots, ui.otc_stove_pocket_slots.controls[0]['background@data_driven_container.otc_stove_background'].uv],
  ]) {
    const groups = panel.controls.flatMap(Object.values).filter(control => control.type === 'stack_panel');
    assert.ok(groups.every(group => group.collection_name === 'container_items'));
    const cells = groups.flatMap(group => group.controls.flatMap(Object.values));
    assert.deepEqual(cells.map(cell => cell.collection_index), [0, 1, 2, 3, 4, 5, 6]);
    assert.ok(cells.every(cell => cell.$item_collection_name === 'container_items'));
    const itemPositions = groups.flatMap(({ offset: [x, y], controls }) =>
      controls.map((_, index) => [x + cropX + 1 + index * 18, y + cropY + 1]));
    assert.deepEqual(itemPositions, javaPositions);
  }
});

test('registers the two scoped UI patches and gates both stove panels by slot count and title', () => {
  const ui = read('ordertocook_stove.json');
  assert.deepEqual(read('_ui_defs.json').ui_defs, ['ui/ordertocook_stove.json', 'ui/ordertocook_forms.json']);
  assert.deepEqual(Object.keys(ui.screen).sort(), ['$otc_title_copy', 'modifications']);
  assert.equal(ui.screen.$otc_title_copy, '$container_title');
  const [patch] = ui.screen.modifications;
  assert.equal(patch.array_name, 'variables');
  assert.equal(patch.operation, 'insert_back');
  assert.equal(patch.value.length, 2);
  for (const branch of patch.value) {
    assert.match(branch.requires, /\$container_size = 7/);
    assert.match(branch.requires, /\$otc_title_copy = 'container\.ordertocook\.stove'/);
  }
});
